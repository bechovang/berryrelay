#!/usr/bin/env python3
"""BerryRelay Task 4 — push test cases from the PC over Wi-Fi LAN.

Usage:  py receiver/test_push.py <q20-ip> <token> [--port 8080]

Each case prints expected vs actual. On-device verification checklist:
docs/phase0-push-test.md (không kết luận pass chỉ vì HTTP 200).
"""

import http.client
import json
import sys

OK, FAIL = "PASS", "FAIL"


def post(host, port, path, body, token, expect, label):
    conn = http.client.HTTPConnection(host, port, timeout=10)
    hdrs = {"Content-Type": "application/json"}
    if token is not None:
        hdrs["Authorization"] = "Bearer " + token
    try:
        conn.request("POST", path,
                     body=body.encode("utf-8") if isinstance(body, str) else body,
                     headers=hdrs)
        resp = conn.getresponse()
        code = resp.status
        data = resp.read().decode("utf-8", "replace")
    finally:
        conn.close()
    status = OK if code == expect else FAIL
    print("[%s] %-28s http=%d (expect %d)  %s"
          % (status, label, code, expect, data[:80]))
    return status == OK


def main():
    host = sys.argv[1]
    token = sys.argv[2]
    port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8080
    url_note = "http://%s:%d/notify" % (host, port)
    print("target:", url_note)
    results = []

    # 1. English
    results.append(post(host, port, "/notify", json.dumps({
        "package": "com.test.app", "app": "TestApp",
        "title": "BerryRelay push",
        "text": "English test message", "key": "case1-en",
        "post_time": "2026-12-11T00:00:00Z"}, ensure_ascii=False),
        token, 200, "english"))

    # 2. Vietnamese (UTF-8)
    results.append(post(host, port, "/notify", json.dumps({
        "package": "com.test.app", "app": "TestApp",
        "title": "Thông báo tiếng Việt",
        "text": "Kiểm tra dấu: ơ ư ạ ế ỹ Đđ", "key": "case2-vi"},
        ensure_ascii=False), token, 200, "vietnamese-utf8"))

    # 3. duplicate (same key + same content)
    body3 = json.dumps({"package": "com.test.app", "title": "Dup test",
                        "text": "same", "key": "case3-dup"})
    results.append(post(host, port, "/notify", body3, token, 200, "dup-1st"))
    conn_ok = post(host, port, "/notify", body3, token, 200, "dup-2nd")
    results.append(conn_ok)  # 200 with {"status":"duplicate"} — check body
    # verify body said duplicate
    conn = http.client.HTTPConnection(host, port, timeout=10)
    conn.request("POST", "/notify", body=body3,
                 headers={"Authorization": "Bearer " + token})
    d = json.loads(conn.getresponse().read())
    conn.close()
    print("[%s] %-28s body=%s" % (OK if d.get("status") == "duplicate"
                                  else FAIL, "dup-body-is-duplicate", d))

    # 4. updated notification (same key, new content -> new banner)
    results.append(post(host, port, "/notify", json.dumps({
        "package": "com.test.app", "title": "Updated test",
        "text": "content v2", "key": "case4-upd"}, ensure_ascii=False),
        token, 200, "update-v1"))
    results.append(post(host, port, "/notify", json.dumps({
        "package": "com.test.app", "title": "Updated test",
        "text": "content v2 CHANGED", "key": "case4-upd"},
        ensure_ascii=False), token, 200, "update-v2-new-content"))

    # 5. malformed JSON
    results.append(post(host, port, "/notify", "{not json", token, 400,
                        "malformed-json"))

    # 6. invalid token
    results.append(post(host, port, "/notify", json.dumps({"title": "x"}),
                        "wrong-token-aaaaaaaaaaaaaaaaa", 401,
                        "invalid-token"))

    # 7. oversized payload (>64 KiB)
    results.append(post(host, port, "/notify", json.dumps({
        "title": "big", "text": "A" * 70000, "key": "case7-big"}),
        token, 413, "oversized"))

    # 8. hostile fields must be ignored (no target passthrough)
    results.append(post(host, port, "/notify", json.dumps({
        "title": "hostile", "text": "x", "key": "case8-hostile",
        "target": "/bin/sh", "targetAction": "exec",
        "payloadURI": "file:///etc/shadow"}, ensure_ascii=False),
        token, 200, "hostile-fields-ignored"))

    print("\n%d/%d HTTP-level cases passed" % (sum(results), len(results)))
    print("BƯỚC CÒN LẠI: xác minh bằng mắt trên Q20 theo "
          "docs/phase0-push-test.md — HTTP 200 không đồng nghĩa "
          "notification hiện trên màn hình khóa.")


if __name__ == "__main__":
    main()
