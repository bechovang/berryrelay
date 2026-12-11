# Phase 0 — Task 2: Python runtime (PingBerry bundle)

## Nguồn & pin

- Repo: https://github.com/andreytakhtamirov/pingberry — **MIT**
  (Copyright (c) 2025 Andrey Takhtamirov)
- Pinned commit: `61b57f47c9087fe9028c04bfe1138a6246584370`
  (2026-10-06, "Add iOS (APNs) support and device-ownership verification")
- Clone cục bộ: `ref/pingberry` (gitignored — clone lại khi cần)
- Path dùng trên Q20: `client/tools/python3/python3` (interpreter) +
  `client/lib/` (libpython3.11.a + `python3.11/` stdlib + site-packages)

## Checksum (đã ghi nhận lúc pin)

```
230b0fe33ef5ef61f676803acd0bf0a75d8378138bdd0e952749788b1356f37a  tools/python3/python3
49aedb1b1e5128495ad16832c2e021100073de2365892bdfa8677c6086554e97  lib/libpython3.11.a
```

Trước khi chạy trên Q20: `sha256sum` lại sau khi SCP — phải khớp.

## KHÔNG chạy install.sh của PingBerry

`install.sh` sửa `~/.profile` và đăng ký MQTT của server họ — không cần
và bị cấm trong Task 2. Deploy tay: SCP `tools/python3` + `client/lib`
vào `/var/berryrelay-py/`, set env khi chạy:

```sh
export PYTHONHOME=/var/berryrelay-py
export LD_LIBRARY_PATH=/var/berryrelay-py/lib
SSL_CERT_FILE chỉ cần khi outbound HTTPS (pull tới Android qua HTTP thuần
không cần cert).
```

## Audit modules (đã kiểm trong bundle pin)

| Module | Trạng thái |
|---|---|
| json, socket (_socket), http.server, threading, ssl (_ssl), fcntl, hashlib (_hashlib), hmac (hmac.py), urllib.request | ✅ có |
| sqlite3 | ❌ **không có** trong bundle → Phase 0 dùng JSONL journal (đã chọn thiết kế này) |

## Path trust / quyền tối thiểu

- Chạy binary từ `/var/berryrelay-py/python3` — đường dẫn cố định, không
  từ `/tmp` hay shared mount.
- Selftest với quyền tối thiểu trước khi bật listener:
  `python3 berryrelay.py selftest` (chỉ probe open PPS, không ghi).
- Nếu device policy chặn exec → ghi nhận lỗi chính xác (errno + message),
  KHÔNG disable pathtrust toàn hệ thống.
