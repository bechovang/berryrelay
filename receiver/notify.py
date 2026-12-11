"""BerryRelay — PPS native notification writer for BB10.

Writes directly to /pps/services/notify/control (the same mechanism
PingBerry uses). All invocation fields (target / targetAction / payloadURI)
are fixed here, controlled by the receiver — never taken from the network.

item id scheme (dedupe):
    itemid = br_<sha1(key | title | text)[:16]>
  - duplicate event  -> same itemid -> PPS replaces in place (no new banner)
  - updated content  -> different hash -> shows as a new notification
    (we deliberately do NOT use the raw notificationKey alone, so an
    Android "update" is never silently dropped)
"""

import errno
import fcntl
import hashlib
import json
import os
import time

PPS_CONTROL = "/pps/services/notify/control"

# Fixed invocation fields — Phase 0 has no BAR app, so no deep-link target.
# Keep them constant; do not accept these from the network.
TARGET = ""
TARGET_ACTION = ""
PAYLOAD_FIELD = ""
PAYLOAD_TYPE = ""
PAYLOAD_URI = ""

MAX_TITLE = 120
MAX_SUBTITLE = 500


def _itemid(key: str, title: str, subtitle: str) -> str:
    h = hashlib.sha1(("\x1f".join((key or "", title or "", subtitle or "")))
                     .encode("utf-8", "replace")).hexdigest()[:16]
    return "br_" + h


def _clip(s, n):
    s = (s or "").strip()
    return s[:n]


def send_notification(title: str, subtitle: str, dedupe_key: str = "",
                      control_path: str = PPS_CONTROL) -> str:
    """Write one notify message to the PPS control file. Returns the itemid.

    Append-only; uses flock(LOCK_EX) to avoid interleaved writes.
    Raises OSError on failure — caller decides what is "accepted".
    """
    title = _clip(title, MAX_TITLE)
    subtitle = _clip(subtitle, MAX_SUBTITLE)
    if not title and not subtitle:
        raise ValueError("empty notification content")

    itemid = _itemid(dedupe_key, title, subtitle)
    dat = {
        "itemid": itemid,
        "title": title,
        "subtitle": subtitle,
        "target": TARGET,
        "targetAction": TARGET_ACTION,
        "payload": PAYLOAD_FIELD,
        "payloadType": PAYLOAD_TYPE,
        "payloadURI": PAYLOAD_URI,
    }
    dat_json = json.dumps(dat, separators=(",", ":"), ensure_ascii=False)
    msg = "msg::notify\ndat:json:%s\n" % dat_json

    fd = os.open(control_path, os.O_WRONLY | os.O_APPEND)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        os.write(fd, msg.encode("utf-8"))
        os.fsync(fd)
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        except OSError as e:
            if e.errno != errno.EBADF:
                pass
        os.close(fd)
    return itemid


def self_test() -> bool:
    """Read-only probe: can we open the PPS control file for writing?"""
    try:
        fd = os.open(PPS_CONTROL, os.O_WRONLY | os.O_APPEND)
        os.close(fd)
        return True
    except OSError as e:
        print("PPS open failed: %s" % e)
        return False


if __name__ == "__main__":
    import sys
    if not self_test():
        sys.exit(2)
    iid = send_notification(
        sys.argv[1] if len(sys.argv) > 1 else "BerryRelay",
        sys.argv[2] if len(sys.argv) > 2 else "Native notification test",
    )
    print("sent itemid=%s at %s" % (iid, time.strftime("%Y-%m-%d %H:%M:%S")))
