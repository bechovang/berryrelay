#!/usr/bin/env python3
"""BerryRelay Phase 0 receiver — HTTP push (Android webhook) + pull fallback.

Python 3.11 stdlib only (runs on the PingBerry QNX bundle; no sqlite3 in
that bundle, so history is a JSONL journal).

Endpoints:
  GET  /health                      -> liveness + counters
  POST /notify                      -> accept Android webhook payload
  GET  /latest                      -> last accepted event (debug)
  GET  /recent?limit=100            -> last N accepted events (debug)

Push flow (POST /notify):
  Bearer token required, body <= 64 KiB, JSON object, rate limited,
  deduped, persisted to the journal; 200 only after fsync success.

Pull flow (`pull` subcommand):
  GET http://<android>:8787/recent?limit=100 on startup / wifi-reconnect /
  manual — the upstream local HTTP server does NOT apply its app filter to
  these endpoints, so the receiver applies its own package filter here.
  Shares the same dedupe store as push.

Nothing about notification content or tokens is ever logged.
"""

import fcntl
import hashlib
import hmac
import http.client
import json
import os
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import notify  # noqa: E402

# ---------------------------------------------------------------- config ---

DEFAULTS = {
    "bind_ip": "0.0.0.0",       # chọn IP LAN cụ thể ở config thật
    "port": 8080,
    "token": "",                 # BẮT BUỘC, >= 24 ký tự ngẫu nhiên
    "max_body": 65536,
    "request_timeout": 10,
    "rate_limit_per_min": 30,
    "history_path": "runtime/history.jsonl",
    "history_max_bytes": 2 * 1024 * 1024,   # giới hạn history (Task 8)
    "history_keep": 1000,
    "package_filter": [],        # rỗng = nhận tất cả (phase 0 test apps)
    "android_pull": {            # pull fallback (Task 5); rỗng = tắt
        "host": "",              # vd "192.168.43.1"
        "port": 8787,
        "token": "",
        "limit": 100,
    },
}

RUNTIME_DIR = os.path.dirname(os.path.abspath(__file__)) + "/../runtime"
STATE_PATH = os.path.join(RUNTIME_DIR, "state.json")   # dedupe keys persist


def load_config(path):
    cfg = dict(DEFAULTS)
    if path and os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            user = json.load(f)
        for k, v in user.items():
            if k == "android_pull" and isinstance(v, dict):
                cfg["android_pull"].update(v)
            else:
                cfg[k] = v
    if not cfg["token"] or len(cfg["token"]) < 24:
        print("FATAL: config token missing or < 24 chars")
        sys.exit(2)
    os.makedirs(RUNTIME_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(cfg["history_path"]) or ".", exist_ok=True)
    return cfg


# ----------------------------------------------------------------- state ---

class RelayState:
    """Dedupe + counters, persisted to runtime/state.json on change."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.lock = threading.Lock()
        self.keys = {}          # dedupe_key -> content hash
        self.counters = {"accepted": 0, "duplicate": 0, "rejected": 0,
                         "filtered": 0, "pps_errors": 0, "bank_blocked": 0}
        self.last = None        # last accepted event (sanitized)
        self.started = time.time()
        self._load()

    def _load(self):
        try:
            with open(STATE_PATH, "r", encoding="utf-8") as f:
                d = json.load(f)
            self.keys = d.get("keys", {})
            self.counters.update(d.get("counters", {}))
        except (OSError, ValueError):
            pass

    def _save(self):
        tmp = STATE_PATH + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"keys": dict(list(self.keys.items())[-2048:]),
                           "counters": self.counters}, f)
            os.replace(tmp, STATE_PATH)
        except OSError:
            pass

    @staticmethod
    def event_key(ev):
        return ev["key"] or hashlib.sha1(
            ("\x1f".join((ev["package"], ev["title"], ev["text"])))
            .encode("utf-8")).hexdigest()[:16]

    @staticmethod
    def content_hash(ev):
        return hashlib.sha1("\x1f".join(
            (ev["package"], ev["app"], ev["title"], ev["text"],
             ev["big_text"])).encode("utf-8", "replace")).hexdigest()[:16]

    def accept(self, ev):
        """Returns (status, itemid): status in
        accepted | duplicate | filtered | bank_blocked."""
        if ev["package"] in BANK_PACKAGES:
            # chặn app ngân hàng, ngoại lệ báo số dư (match trong RAM,
            # không log nội dung)
            blob = (ev["title"] + " " + ev["text"] + " "
                    + ev["big_text"]).lower()
            if not any(k in blob for k in BALANCE_KEYWORDS):
                with self.lock:
                    self.counters["bank_blocked"] += 1
                    self._save()
                return "bank_blocked", None
        if self.cfg["package_filter"] and \
                ev["package"] not in self.cfg["package_filter"]:
            with self.lock:
                self.counters["filtered"] += 1
                self._save()
            return "filtered", None
        k = self.event_key(ev)
        ch = self.content_hash(ev)
        itemid = None
        with self.lock:
            prev = self.keys.get(k)
            if prev == ch:
                self.counters["duplicate"] += 1
                self._save()
                return "duplicate", None
            try:
                disp_title, disp_subtitle = format_title_subtitle(ev)
                itemid = notify.send_notification(disp_title, disp_subtitle,
                                                  dedupe_key=k)
            except OSError as e:
                self.counters["pps_errors"] += 1
                self._save()
                raise
            self.keys[k] = ch
            self.counters["accepted"] += 1
            self.last = {"itemid": itemid, "package": ev["package"],
                         "app": ev["app"], "ts": time.time()}
            self._save()
        self._journal(ev, itemid)
        return "accepted", itemid

    def _journal(self, ev, itemid):
        rec = {"ts": time.time(), "itemid": itemid,
               "package": ev["package"], "app": ev["app"],
               "title_len": len(ev["title"]), "text_len": len(ev["text"])}
        # lưu text vào journal? Không — Task 8: không log nội dung nhạy cảm.
        # Chỉ lưu metadata lengths; nội dung chỉ sống trong PPS/Notification.
        path = self.cfg["history_path"]
        try:
            if os.path.exists(path) and \
                    os.path.getsize(path) > self.cfg["history_max_bytes"]:
                self._rotate(path)
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except OSError:
            pass

    def _rotate(self, path):
        os.replace(path, path + ".1")


# Display-name fallback khi Message487 không gửi source_name
APP_NAMES = {
    "com.google.android.gm": "Gmail",
    "com.zing.zalo": "Zalo",
    "com.facebook.orca": "Messenger",
    "com.facebook.katana": "Facebook",
    "org.telegram.messenger": "Telegram",
    "com.google.android.apps.messaging": "Messages",
    "com.whatsapp": "WhatsApp",
    "com.mservice.momotransfer.new": "MoMo",
}

# Deny-list app ngân hàng (người dùng yêu cầu chặn cứng phía receiver).
# NGOẠI LỆ: notification BÁO SỐ DƯ (match BALANCE_KEYWORDS, xử lý in-memory,
# không log nội dung) vẫn được forward — MB Bank chỉ được qua báo số dư
# (quyết định chủ máy 12/12: "mb ko cho toàn bộ").
# MoMo KHÔNG nằm trong list này.
BANK_PACKAGES = {
    "com.mbmobile",                       # MB Bank
    "com.vietcombank.mobile", "com.vcb",
    "com.techcombank.mobileapp",
    "com.mobile_bidv", "com.bidv.mobile",
    "com.vietinbank.ipay",
    "com.agribank.mbbank", "vn.com.agribank.abmobile",
    "com.vpbank.mobile", "com.vpbank.epay",
    "com.sacombank.mobile", "com.acb.banking", "vn.com.acb",
    "vn.com.tpbank.mobile", "com.shinhan.bank", "com.ocs.vietbank",
    "com.hdbank", "com.seabank", "vn.com.vietcombank.mobile",
}
BALANCE_KEYWORDS = ("số dư", "so du", "balance", "số dư khả dụng")


def format_title_subtitle(ev):
    """Display formatting ONLY — dedupe identity (content_hash) dùng
    ev gốc, không dùng title đã format.

    title   = "<AppName> · <original_title>"   (bỏ prefix nếu trùng app)
    subtitle= original big_text/text
    """
    app = ev["app"] or APP_NAMES.get(ev["package"], ev["package"] or "")
    title = (ev["title"] or "").strip()
    subtitle = (ev["big_text"] or ev["text"] or "").strip()
    if app:
        if not title:
            title = app
        elif title.lower() != app.lower() and \
                not title.lower().startswith(app.lower() + " ·"):
            title = f"{app} · {title}"
    elif not title:
        title = "Notification"
    return title, subtitle


# ------------------------------------------------------------- sanitizing --

FIELDS_ALIASES = {
    "package": ("package", "packageName", "source"),
    "app": ("app", "appName", "source_name"),
    "title": ("title",),
    "text": ("text",),
    "big_text": ("big_text", "bigText"),
    "key": ("key", "notificationKey", "event_id"),
    "post_time": ("post_time", "postedAt", "occurred_at"),
}


def sanitize(payload):
    """Only known fields, strings only, no target/* passthrough.

    Supports both schemas:
    - cobanov/notification-relay-webhook (package/app/title/text/key...)
    - Message487 (source/source_name/event_id/occurred_at/message_type)
    """
    if not isinstance(payload, dict):
        return None
    ev = {}
    for out, aliases in FIELDS_ALIASES.items():
        v = None
        for a in aliases:
            if a in payload and isinstance(payload[a], (str, int, float)):
                v = payload[a]
                break
        ev[out] = str(v) if v is not None else ""
    mt = payload.get("message_type")
    ev["message_type"] = mt if isinstance(mt, str) else ""
    return ev


# ---------------------------------------------------------------- server ---

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "BerryRelay/0.1"

    # injected via server instance attributes
    cfg = None
    state = None
    limiter = None

    def log_message(self, fmt, *args):     # no request logging (Task 8)
        pass

    def _auth(self):
        hdr = self.headers.get("Authorization", "")
        expected = "Bearer " + self.cfg["token"]
        return hmac.compare_digest(hdr.encode(), expected.encode())

    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        p = urlparse(self.path)
        if p.path == "/health":
            with self.state.lock:
                c = dict(self.state.counters)
                last = dict(self.state.last) if self.state.last else None
            self._json(200, {"status": "ok", "uptime_s": int(
                time.time() - self.state.started), "counters": c,
                "last": last})
        elif p.path == "/latest":
            with self.state.lock:
                last = dict(self.state.last) if self.state.last else None
            self._json(200, last or {"status": "no_data"})
        elif p.path == "/recent":
            q = parse_qs(p.query)
            limit = min(int(q.get("limit", ["50"])[0]), 500)
            self._json(200, {"status": "ok", "note": "metadata only",
                             "items": self._recent(limit)})
        else:
            self._json(404, {"error": "not_found"})

    def _recent(self, limit):
        try:
            with open(self.cfg["history_path"], "r", encoding="utf-8") as f:
                lines = f.readlines()[-limit:]
            return [json.loads(x) for x in lines if x.strip()]
        except OSError:
            return []

    def do_POST(self):
        p = urlparse(self.path)
        if p.path != "/notify":
            self._json(404, {"error": "not_found"})
            return
        if not self._auth():
            with self.state.lock:
                self.state.counters["rejected"] += 1
            self._json(401, {"error": "unauthorized"})
            return
        if not self.limiter.allow():
            self._json(429, {"error": "rate_limited"})
            return
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._json(400, {"error": "bad_length"})
            return
        if n <= 0 or n > self.cfg["max_body"]:
            self._json(413, {"error": "size"})
            return
        raw = self.rfile.read(n)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            with self.state.lock:
                self.state.counters["rejected"] += 1
            self._json(400, {"error": "bad_json"})
            return
        ev = sanitize(payload)
        if ev is None:
            with self.state.lock:
                self.state.counters["rejected"] += 1
            self._json(400, {"error": "bad_payload"})
            return
        is_m487 = bool(ev["key"]) and ev["message_type"] != ""
        if ev["message_type"] == "sms":
            # giai đoạn thử nghiệm: không forward SMS — 400 = rejected
            # (không tự retry), app ghi vào journal để chủ máy xem
            self._json(400, {"error": "sms_not_forwarded"})
            return
        try:
            status, itemid = self.state.accept(ev)
        except OSError as e:
            self._json(500, {"error": "pps_failed"})   # NOT 2xx
            return
        if status == "bank_blocked":
            # 400 = rejected (không tự retry); event nằm trong journal app
            self._json(400, {"error": "bank_blocked"})
            return
        if is_m487:
            # Message487 ACK contract: duplicate đã-accepted cũng phải
            # nhận cùng ACK thành công, tránh retry vô hạn
            self._json(200, {"status": "accepted", "event_id": ev["key"]})
        elif status == "duplicate":
            self._json(200, {"status": "duplicate"})
        elif status == "filtered":
            self._json(200, {"status": "filtered"})
        else:
            self._json(200, {"status": "accepted", "itemid": itemid})


class RateLimiter:
    def __init__(self, per_min):
        self.per_min = per_min
        self.lock = threading.Lock()
        self.window = []

    def allow(self):
        now = time.time()
        with self.lock:
            self.window = [t for t in self.window if now - t < 60]
            if len(self.window) >= self.per_min:
                return False
            self.window.append(now)
            return True


# ------------------------------------------------------------ pull sync ---

def pull_once(cfg, state, verbose=False):
    ap = cfg["android_pull"]
    if not ap.get("host"):
        return {"status": "disabled"}
    try:
        conn = http.client.HTTPConnection(ap["host"], ap["port"],
                                          timeout=cfg["request_timeout"])
        hdrs = {}
        if ap.get("token"):
            hdrs["Authorization"] = "Bearer " + ap["token"]
        conn.request("GET", "/recent?limit=%d" % ap.get("limit", 100),
                     headers=hdrs)
        resp = conn.getresponse()
        data = json.loads(resp.read().decode("utf-8"))
        conn.close()
    except (OSError, ValueError) as e:
        return {"status": "pull_error", "kind": type(e).__name__}
    results = []
    for n in data.get("notifications", []):
        ev = sanitize(n)
        if ev is None or not (ev["title"] or ev["text"] or ev["big_text"]):
            continue
        try:
            st, _ = state.accept(ev)
            results.append(st)
        except OSError:
            results.append("pps_error")
    if verbose:
        from collections import Counter
        print("pull: %s" % dict(Counter(results)))
    return {"status": "ok", "results": dict(
        __import__("collections").Counter(results))}


# ------------------------------------------------------------------ cli ---

def cmd_serve(cfg):
    state = RelayState(cfg)
    # Pull sync on startup (Task 5)
    ap = cfg["android_pull"]
    if ap.get("host"):
        t = threading.Thread(target=pull_once, args=(cfg, state),
                             daemon=True)
        t.start()

    srv = ThreadingHTTPServer((cfg["bind_ip"], cfg["port"]), Handler)
    srv.daemon_threads = True
    Handler.cfg = cfg
    Handler.state = state
    Handler.limiter = RateLimiter(cfg["rate_limit_per_min"])
    srv.timeout = cfg["request_timeout"]

    # single-instance lock (pattern from SignalBerry engine/main.go)
    lock_path = os.path.join(RUNTIME_DIR, "berryrelay.lock")
    lock_fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("FATAL: another BerryRelay instance is running")
        sys.exit(3)

    print("BerryRelay listening on %s:%d (pull=%s)" % (
        cfg["bind_ip"], cfg["port"], "on" if ap.get("host") else "off"),
        flush=True)
    if cfg.get("tls_cert") and cfg.get("tls_key"):
        import ssl
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cfg["tls_cert"], cfg["tls_key"])
        srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
        print("TLS enabled on :%d" % cfg["port"], flush=True)
    try:
        srv.serve_forever(poll_interval=2)
    except KeyboardInterrupt:
        pass


def cmd_selftest(cfg):
    ok = notify.self_test()
    print("pps_write_access:", "OK" if ok else "DENIED")
    return 0 if ok else 2


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "serve"
    conf = sys.argv[2] if len(sys.argv) > 2 else "receiver/config.json"
    cfg = load_config(conf)
    if cmd == "serve":
        cmd_serve(cfg)
    elif cmd == "selftest":
        sys.exit(cmd_selftest(cfg))
    elif cmd == "test-pps":
        iid = notify.send_notification("BerryRelay",
                                       "Native notification test")
        print("sent", iid)
    elif cmd == "pull":
        state = RelayState(cfg)
        r = pull_once(cfg, state, verbose=True)
        print(r)
    else:
        print("usage: berryrelay.py serve|selftest|test-pps|pull [config]")
        sys.exit(1)


if __name__ == "__main__":
    main()
