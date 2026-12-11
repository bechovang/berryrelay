#!/usr/bin/env python3
"""BerryRelay Phase 0.1 — automated endurance test (Task 2 + Task 3).

Sends a uniquely-identified notification at 1, 5, 15, 30, 60 minutes.
The owner only has to: minimize Term49 once, lock the Q20, use both
devices normally. No unlock needed between probes, no screen timeout
changes.

HTTP delivery vs visual notification are SEPARATE things:
  - HTTP 200 + accepted = delivered to receiver (network path OK)
  - visual banner       = owner checks Notification Center at the end;
    this script CANNOT verify that.

Results appended to runtime/endurance-results.jsonl (PC side), and
receiver-side counters snapshot each probe. Missing = no HTTP response
within timeout (classify: connect / read / timeout). Duplicate detection
= comparing response status (duplicate means content hash repeated —
should never happen with unique IDs).

Usage:  py scripts/endurance-test.py <q20-ip> <token> [--schedule 1,5,15,30,60]
"""

import http.client
import json
import pathlib
import socket
import sys
import time

SCHEDULE = [1, 5, 15, 30, 60]
OUT = pathlib.Path(__file__).resolve().parent.parent / "runtime"
OUT.mkdir(exist_ok=True)


def probe(host, port, token, tag, deadline_ts):
    body = json.dumps({
        "package": "com.endurance.probe",
        "app": "EnduranceProbe",
        "title": "Endurance %s" % tag,
        "text": "sent_at=%s" % time.strftime("%H:%M:%S"),
        "key": "endurance-%s" % tag,
    }, ensure_ascii=False)
    t0 = time.time()
    kind = "http_error"
    detail = ""
    status = None
    resp = ""
    try:
        conn = http.client.HTTPConnection(host, port, timeout=15)
        conn.request("POST", "/notify", body=body.encode("utf-8"),
                     headers={"Authorization": "Bearer " + token})
        r = conn.getresponse()
        status = r.status
        resp = r.read().decode("utf-8", "replace")
        kind = "ok"
        conn.close()
    except socket.timeout:
        kind, detail = "timeout", "no response in 15s"
    except ConnectionError as e:
        kind, detail = "connect", str(e)
    except OSError as e:
        kind, detail = "connect", repr(e)
    return {
        "tag": tag, "expected_before_ts": deadline_ts,
        "http_status": status, "response": resp,
        "kind": kind, "detail": detail,
        "latency_ms": int((time.time() - t0) * 1000),
        "sent_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def health(host, port):
    try:
        conn = http.client.HTTPConnection(host, port, timeout=15)
        conn.request("GET", "/health")
        d = json.loads(conn.getresponse().read().decode())
        conn.close()
        return d
    except Exception as e:
        return {"health_error": repr(e)}


def main():
    host = sys.argv[1]
    token = sys.argv[2]
    sched = SCHEDULE
    if "--schedule" in sys.argv:
        sched = [int(x) for x in
                 sys.argv[sys.argv.index("--schedule") + 1].split(",")]
    results_path = OUT / "endurance-results.jsonl"
    start = time.time()
    print("endurance start %s -> %s schedule=%smin" % (
        time.strftime("%H:%M:%S"), host, sched), flush=True)
    for minutes in sched:
        deadline = start + minutes * 60
        wait = deadline - time.time()
        if wait > 0:
            time.sleep(wait)
        tag = "%dmin-%s" % (minutes, time.strftime("%H%M%S"))
        r = probe(host, 8080, token, tag, deadline)
        r["receiver_health"] = health(host, 8080)
        with open(results_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print("[%s] %s -> http=%s kind=%s latency=%sms" % (
            time.strftime("%H:%M:%S"), tag, r["http_status"],
            r["kind"], r["latency_ms"]), flush=True)
    print("END. Kết quả: runtime/endurance-results.jsonl", flush=True)


if __name__ == "__main__":
    main()
