#!/usr/bin/env python3
"""BerryRelay Phase 0.2 — event watcher (metadata only).

Polls /health every 20s, logs COUNTER DELTAS to runtime/watch-events.jsonl:
accepted/duplicate/rejected/pps_errors changes + receiver uptime.
No notification content is ever fetched or logged (the /health endpoint
doesn't contain it by design).

Usage:  py scripts/watch-events.py  [--duration-min 60]
"""

import http.client
import json
import ssl
import sys
import time
import pathlib

OUT = pathlib.Path(__file__).resolve().parent.parent / "runtime/watch-events.jsonl"


def health():
    ctx = ssl.create_default_context()
    c = http.client.HTTPSConnection("berryrelay.phucnn.io.vn", 8443,
                                    timeout=10, context=ctx)
    c.request("GET", "/health")
    d = json.loads(c.getresponse().read().decode())
    c.close()
    return d


def main():
    dur = 60
    if "--duration-min" in sys.argv:
        dur = int(sys.argv[sys.argv.index("--duration-min") + 1])
    end = time.time() + dur * 60
    prev = None
    print("watching", dur, "min...", flush=True)
    while time.time() < end:
        try:
            h = health()
            c = h.get("counters", {})
            if prev is not None:
                delta = {k: c.get(k, 0) - prev.get(k, 0)
                         for k in c if c.get(k, 0) != prev.get(k, 0)}
                if delta:
                    rec = {"ts": time.strftime("%H:%M:%S"),
                           "delta": delta,
                           "uptime_s": h.get("uptime_s"),
                           "last_itemid": (h.get("last") or {}).get("itemid"),
                           "last_package": (h.get("last") or {}).get("package")}
                    with open(OUT, "a", encoding="utf-8") as f:
                        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    print(rec, flush=True)
            prev = c
        except Exception as e:
            rec = {"ts": time.strftime("%H:%M:%S"), "health_error": repr(e)[:100]}
            with open(OUT, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
            print(rec, flush=True)
        time.sleep(20)
    print("watch done", flush=True)


if __name__ == "__main__":
    main()
