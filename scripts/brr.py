#!/usr/bin/env python3
"""BerryRelay deploy/start/stop/status over root SSH (AutoRoot kit).

Reuses the q20-toolkit SSH setup: ssh_config from the AutoRoot root-kit,
root@169.254.0.1 over USB (BindAddress 169.254.0.2).

Usage:
  py scripts/brr.py deploy     # scp receiver + runtime config to Q20
  py scripts/brr.py start      # selftest, then start receiver (nohup)
  py scripts/brr.py stop       # kill by pidfile
  py scripts/brr.py status     # health endpoint + process check
  py scripts/brr.py pps-test   # one-shot PPS smoke notification
  py scripts/brr.py push-case <name>   # run a push test case from the PC

Remote layout: /var/berryrelay/  (receiver code + runtime + config)
"""

import json
import pathlib
import subprocess
import sys
import urllib.request

KIT = pathlib.Path(r"D:/BB10/bb10-volte/private/root-kit-d4f341ba04ae")
ROOT = pathlib.Path(__file__).resolve().parent.parent
REMOTE_DIR = "/var/berryrelay"
REMOTE_URL = "http://127.0.0.1:8080"   # via SSH port-forward? no — use device-side curl
HOST_URL = None  # filled when Windows is on the same LAN as Q20


def ssh_base():
    if not (KIT / "ssh_config").exists():
        sys.exit("FATAL: ssh_config not found at %s (USB kit not mounted?)"
                 % KIT)
    return ["ssh", "-F", str(KIT / "ssh_config"),
            "-o", "BindAddress=169.254.0.2", "-o", "ConnectTimeout=8",
            "bb10-root"]


def scp_base():
    return ["scp", "-F", str(KIT / "ssh_config"),
            "-o", "BindAddress=169.254.0.2", "-q", "-O"]


def run(cmd, timeout=30):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def sh(remote_cmd, timeout=30):
    return run(ssh_base() + [remote_cmd], timeout)


def deploy():
    rc, out, err = sh("mkdir -p %s/runtime" % REMOTE_DIR)
    if rc != 0:
        sys.exit("ssh mkdir failed: %s %s" % (out, err))
    for f in ["receiver/berryrelay.py", "receiver/notify.py"]:
        local = ROOT / f
        rc, out, err = run(scp_base() + [str(local),
                                         "bb10-root:%s/%s"
                                         % (REMOTE_DIR, local.name)])
        if rc != 0:
            sys.exit("scp failed: %s %s" % (out, err))
        print("pushed", local.name)
    # config: token file stays out of git; generate if missing locally
    cfg_local = ROOT / "local/berryrelay-config.json"
    if cfg_local.exists():
        rc, out, err = run(scp_base() + [str(cfg_local),
                                         "bb10-root:%s/config.json" % REMOTE_DIR])
        print("pushed config.json" if rc == 0 else "config scp failed: " + err)
    else:
        print("NOTE: no local/berryrelay-config.json — copy "
              "receiver/config.example.json there, set token, re-deploy")
    print("deploy OK -> %s" % REMOTE_DIR)


PY = "/var/berryrelay/../berryrelay-py/python3"
# Python binary path on device; adjust after Task 2 placement (see docs)


def start():
    rc, out, err = sh("cd %s && %s berryrelay.py selftest config.json"
                      % (REMOTE_DIR, PY), timeout=20)
    print("selftest:", out or err)
    if rc != 0:
        sys.exit("selftest failed (%d)" % rc)
    rc, out, err = sh(
        "cd %s && nohup %s berryrelay.py serve config.json "
        ">> runtime/server.log 2>&1 & echo $! > runtime/pid"
        % (REMOTE_DIR, PY), timeout=10)
    print("start:", out or err)
    rc, out, err = sh("sleep 1 && kill -0 $(cat %s/runtime/pid) 2>/dev/null "
                      "&& echo alive || echo dead" % REMOTE_DIR)
    print(out)


def stop():
    rc, out, err = sh(
        "if [ -f %s/runtime/pid ]; then kill $(cat %s/runtime/pid) "
        "2>/dev/null; rm -f %s/runtime/pid; echo stopped; "
        "else echo not-running; fi" % (REMOTE_DIR, REMOTE_DIR, REMOTE_DIR))
    print(out or err)


def status():
    rc, out, err = sh("ps -ef | grep -v grep | grep berryrelay.py || "
                      "echo no-process")
    print(out)
    rc, out, err = sh(
        "wget -q -O- --header='Authorization: Bearer $(cat %s/config.json | "
        "grep -o '\"token\": \"[^\"]*' | cut -d'\"' -f4)' %s:8080/health "
        "2>/dev/null || echo health-unreachable" % (REMOTE_DIR, "127.0.0.1"))
    print(out or err)


def pps_test():
    rc, out, err = sh("cd %s && %s berryrelay.py test-pps"
                      % (REMOTE_DIR, PY), timeout=20)
    print(out or err)
    print("-> Xác minh bằng mắt trên Q20 (banner/LED/lockscreen), "
          "xem docs/phase0-pps-smoke-test.md")


def main():
    cmds = {"deploy": deploy, "start": start, "stop": stop,
            "status": status, "pps-test": pps_test}
    fn = cmds.get(sys.argv[1] if len(sys.argv) > 1 else "")
    if not fn:
        print(__doc__)
        sys.exit(1)
    fn()


if __name__ == "__main__":
    main()
