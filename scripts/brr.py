#!/usr/bin/env python3
"""BerryRelay deploy/status over root SSH (AutoRoot kit) — Phase 0 layout.

Runtime lives INSIDE the Term49 sandbox:
  /accounts/1000/appdata/com.example.Term49.gYABgFEqMSpja5S6kL.DWpWmq50/data/berryrelay

BB10 exec policy (verified 2026-12-11):
  - SSH root CANNOT exec binaries from /tmp, /var, /apps (EPERM), and the
    system python3.2 is a hardened build that refuses -c and script files
    for euid 0. Therefore START happens inside Term49 (owner runs
    `cd ~/berryrelay && ./start.sh`); this script only deploys files and
    reads status via file reads + tar/scp. Do NOT attempt exec from SSH.

QNX userland has no nohup/wget/head/printf — do not use them here.

Usage:
  py scripts/brr.py deploy      # push receiver + config + start.sh
  py scripts/brr.py status      # server.log tail + pid + health counters*
  py scripts/brr.py log         # full server.log
  py scripts/brr.py stop-hint   # print the Term49 stop command
*health counters are read from runtime/state.json (no wget on device).
"""

import pathlib
import subprocess
import sys
import json

KIT = pathlib.Path(r"D:/BB10/bb10-volte/private/root-kit-d4f341ba04ae")
ROOT = pathlib.Path(__file__).resolve().parent.parent
T49 = ("/accounts/1000/appdata/com.example.Term49.gYABgFEqMSpja5S6kL."
       "DWpWmq50/data/berryrelay")


def ssh_base():
    if not (KIT / "ssh_config").exists():
        sys.exit("FATAL: ssh_config not found at %s" % KIT)
    return ["ssh", "-F", str(KIT / "ssh_config"),
            "-o", "BindAddress=169.254.0.2", "-o", "ConnectTimeout=8",
            "bb10-root"]


def run(cmd, timeout=60):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def sh(remote_cmd, timeout=60):
    return run(ssh_base() + [remote_cmd], timeout)


def scp_one(local, remote):
    rc, out, err = run(["scp", "-q", "-O", "-F", str(KIT / "ssh_config"),
                        "-o", "BindAddress=169.254.0.2", str(local),
                        "bb10-root:" + remote])
    if rc != 0:
        sys.exit("scp failed: %s %s" % (out, err))


def deploy():
    rc, out, err = sh("mkdir -p %s/runtime" % T49)
    if rc != 0:
        sys.exit("ssh mkdir failed: %s %s" % (out, err))
    for f in ["receiver/berryrelay.py", "receiver/notify.py"]:
        scp_one(ROOT / f, "%s/%s" % (T49, pathlib.Path(f).name))
        print("pushed", pathlib.Path(f).name)
    cfg = ROOT / "local/berryrelay-config.json"
    if cfg.exists():
        scp_one(cfg, "%s/config.json" % T49)
        print("pushed config.json")
    else:
        print("NOTE: no local/berryrelay-config.json — create from "
              "receiver/config.example.json, set token, re-deploy")
    start = ROOT / "local/berryrelay-start.sh"
    if start.exists():
        scp_one(start, "%s/start.sh" % T49)
        rc, out, err = sh("chmod 755 %s/start.sh %s/python3 && "
                          "chmod -R a+rwX %s" % (T49, T49, T49))
        print("pushed start.sh; perms:", out or err or "ok")
    print("DONE. Trên Q20 mở Term49:  cd ~/berryrelay && ./start.sh")


def status():
    rc, out, err = sh("cat %s/runtime/server.log 2>/dev/null | tail -5; "
                      "echo ---STATE---; "
                      "cat %s/runtime/state.json 2>/dev/null" % (T49, T49))
    print(out or err)
    try:
        st = json.loads(out.split("---STATE---")[1])
        print("counters:", st.get("counters"))
    except (IndexError, ValueError):
        print("no state.json (receiver chưa chạy hoặc chưa nhận event)")
    print("(không có ps/wget trên QNX — process check qua log + counters)")


def log():
    rc, out, err = sh("cat %s/runtime/server.log 2>/dev/null" % T49)
    print(out or err or "(empty log)")


def stop_hint():
    print("Trong Term49:  kill $(cat ~/berryrelay/runtime/pid)")
    print("(không có script stop phía SSH vì không exec được từ SSH)")


def main():
    cmds = {"deploy": deploy, "status": status, "log": log,
            "stop-hint": stop_hint}
    fn = cmds.get(sys.argv[1] if len(sys.argv) > 1 else "")
    if not fn:
        print(__doc__)
        sys.exit(1)
    fn()


if __name__ == "__main__":
    main()
