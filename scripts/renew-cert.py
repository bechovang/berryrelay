#!/usr/bin/env python3
"""BerryRelay Phase 0.2 — TLS certificate renewal + deploy (Task 5).

Flow:
  1. lego renew (no-op unless within --days of expiry; Let's Encrypt cert
     is renewable from day 60 of 90 by default, we use --days 30 so a
     monthly scheduled run keeps it fresh without re-issuing constantly).
  2. Rebuild fullchain (leaf + issuer).
  3. Backup current cert ON DEVICE (certs/backup-prev/) — one generation,
     for rollback.
  4. scp deploy + chmod.
  5. Print the Term49 restart command (SSH cannot exec — known EPERM).

Credentials: reads CLOUDFLARE_DNS_API_TOKEN / CLOUDFLARE_API_TOKEN from
the environment. Never prints or logs them or the private key.
No port forwarding, no public exposure — DNS-01 only.

Usage:
  py scripts/renew-cert.py            # renew if needed, deploy, show hint
  py scripts/renew-cert.py --check    # expiry/threshold check only (no ACME)
  py scripts/renew-cert.py --force    # renew even if not near expiry (avoid!)
  py scripts/renew-cert.py --rollback # restore previous cert on device
"""

import datetime
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CERTS = ROOT / "runtime/lego-bin/.lego/certificates"
DOMAIN = "berryrelay.phucnn.io.vn"
EMAIL = "Phuchcm2006@gmail.com"
KIT = pathlib.Path(r"D:/BB10/bb10-volte/private/root-kit-d4f341ba04ae")
T49 = ("/accounts/1000/appdata/com.example.Term49.gYABgFEqMSpja5S6kL."
       "DWpWmq50/data/berryrelay")
THRESHOLD_DAYS = 30

LEGO = ROOT / "runtime/lego-bin/lego.exe"


def run(cmd, **kw):
    return subprocess.run([str(c) for c in cmd], capture_output=True,
                          text=True, **kw)


def ssh(cmd, timeout=60):
    return run(["ssh", "-F", KIT / "ssh_config",
                "-o", "BindAddress=169.254.0.2", "-o", "ConnectTimeout=8",
                "bb10-root", cmd], timeout=timeout)


def scp(local, remote):
    return run(["scp", "-q", "-O", "-F", KIT / "ssh_config",
                "-o", "BindAddress=169.254.0.2", str(local),
                "bb10-root:" + remote])


def cert_expiry():
    if not (CERTS / f"{DOMAIN}.crt").exists():
        return None
    r = run(["openssl", "x509", "-in", CERTS / f"{DOMAIN}.crt", "-noout",
             "-enddate"])
    # openssl prints: notAfter=Mar 11 14:16:54 2027 GMT
    val = r.stdout.strip().split("=")[1]
    return datetime.datetime.strptime(val, "%b %d %H:%M:%S %Y %Z")


def check():
    exp = cert_expiry()
    if exp is None:
        print("NO CERT locally at", CERTS)
        return 2
    days = (exp - datetime.datetime.utcnow()).days
    print(f"cert expires: {exp.date()}  ({days} days left)")
    print("threshold   :", THRESHOLD_DAYS, "days")
    print("renew needed:", days <= THRESHOLD_DAYS)
    return 0


def renew(force=False):
    exp = cert_expiry()
    days = (exp - datetime.datetime.utcnow()).days if exp else -1
    if not force and days > THRESHOLD_DAYS:
        print(f"skip renew: {days} days left > {THRESHOLD_DAYS} threshold")
        return 1
    print("renewing via lego DNS-01 (Cloudflare)...")
    r = run([LEGO, "renew", "--email", EMAIL, "--dns", "cloudflare",
             "-d", DOMAIN, "--days", str(THRESHOLD_DAYS), "--pem"],
            timeout=600)
    out = r.stdout + r.stderr
    for line in out.splitlines():
        if "key" in line.lower() and "private" in line.lower():
            continue  # never echo private key paths beyond this
        print(line[:200])
    if r.returncode != 0:
        sys.exit("renew FAILED — giữ cert cũ trên Q20, thử lại sau")
    return 0


def deploy():
    # fullchain = leaf + issuer
    leaf = (CERTS / f"{DOMAIN}.crt").read_bytes()
    issuer = (CERTS / f"{DOMAIN}.issuer.crt").read_bytes()
    (CERTS / "fullchain.pem").write_bytes(leaf + issuer)
    key = CERTS / f"{DOMAIN}.key"
    key.chmod(0o600)

    rc, out, err = ssh(f"mkdir -p {T49}/certs/backup-prev && "
                       f"cp -f {T49}/certs/fullchain.pem {T49}/certs/backup-prev/ 2>/dev/null; "
                       f"cp -f {T49}/certs/privkey.pem {T49}/certs/backup-prev/ 2>/dev/null; "
                       f"echo backup_done")
    print(err or out)
    for f in ["fullchain.pem", "privkey.pem"]:
        r = scp(CERTS / f, f"{T49}/certs/{f}")
        if r.returncode != 0:
            sys.exit("scp failed: " + r.stderr)
        print("deployed", f)
    rc, out, err = ssh(f"chmod -R a+rwX {T49}/certs && ls -l {T49}/certs")
    print(out)
    print("\nRESTART MANUALLY trong Term49 (SSH không exec được):")
    print("  kill $(cat ~/berryrelay/runtime/pid)")
    print("  ./start.sh")
    print("\n(nếu cert mới lỗi → rollback: copy certs/backup-prev/* về certs/ rồi restart)")


def rollback():
    r = ssh(f"cp -f {T49}/certs/backup-prev/fullchain.pem {T49}/certs/ && "
            f"cp -f {T49}/certs/backup-prev/privkey.pem {T49}/certs/ && "
            f"chmod -R a+rwX {T49}/certs && echo ROLLED_BACK")
    print(r.stderr or r.stdout)
    print("restart receiver trong Term49 như trên")


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else "--check"
    if arg == "--check":
        sys.exit(check())
    if arg == "--rollback":
        rollback()
        return
    # token required from env; never logged
    import os
    if not (os.environ.get("CLOUDFLARE_DNS_API_TOKEN")
            or os.environ.get("CLOUDFLARE_API_TOKEN")):
        sys.exit("CLOUDFLARE_DNS_API_TOKEN/CLOUDFLARE_API_TOKEN missing in env")
    if arg == "--force":
        renew(force=True)
    else:
        if renew(force=False) == 1:
            sys.exit(0)
    deploy()


if __name__ == "__main__":
    main()
