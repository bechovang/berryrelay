# BerryRelay — CHANGELOG

## 0.1.1-phase0 — 2026-12-11 (đêm)

**KPI Phase 0 ĐẠT: notification hiện trên Q20 khóa màn hình (PC giả lập sender).**

- Task 0–5 hoàn thành với thiết bị thật:
  - SSH root qua USB OK; phát hiện exec-policy BB10: SSH root không exec
    được từ /tmp,/var,/apps; python3.2 system hardened (từ chối -c và đọc
    script dưới root) → runtime phải chạy trong Term49 sandbox (Blocker E1).
  - 2 lần kết nối chết/dev-mode out sau chuỗi exec-EPERM (nguyên nhân chưa
    chứng minh — đã dừng thử exec từ SSH; ghi log để theo dõi).
  - PPS smoke: shell 2-write message bị drop (write OK nhưng không hiện);
    single-write qua notify.py trong Term49 hiện đủ — lesson: PPS phải
    single-write.
  - Receiver chạy thật trong Term49 (`listening on 0.0.0.0:8080`).
  - Task 4: 10/10 HTTP cases PASS; counters accepted 6 / duplicate 3 /
    rejected 2 / pps_errors 0; latency ~191ms.
  - Visual: 6/6 notification đúng; VI font PASS (FONT-A/FONT-B); dedupe
    collapse đúng; update hiện banner mới; lock-screen banner CÓ.
- Fix giữa chừng: start.sh (PYTHONPATH sai → fcntl missing; mkdir denied
  cho uid app → chmod a+rwX; nohup không tồn tại trên QNX → `&` thuần);
  test_push.py encode utf-8 body.
- QNX userland thiếu nohup/wget/head/printf — đã ghi vào STATUS.
- scripts/brr.py cập nhật theo layout Term49 sandbox.

## 0.1.0-phase0 — 2026-12-11

Phase 0: Python notification bridge (HTTP push + pull fallback, PPS).

- Git: init repo riêng trong `my bb q20` (tránh repo home-dir sai remote);
  .gitignore local/runtime/logs/db/credentials/artifacts.
- `receiver/notify.py` — PPS writer: append + flock, itemid =
  `br_<sha1(key|title|subtitle)[:16]>` (dedupe trùng, update hiện banner
  mới, không nuốt update), invocation fields cố định, không nhận
  target/targetAction/payloadURI từ network.
- `receiver/berryrelay.py` — HTTP server stdlib-only: POST /notify (bearer
  bắt buộc ≥24 ký tự, body ≤64KiB, timeout, rate limit 30/min, JSON
  validation, UTF-8, dedupe persist, JSONL history 2MB không lưu nội dung),
  GET /health /latest /recent (metadata only); pull sync `/recent` từ
  Android local server (tự lọc package vì upstream không lọc); fcntl
  single-instance lock; CLI serve/selftest/test-pps/pull.
- `receiver/config.example.json`, `receiver/test_push.py` (8 case từ PC).
- `scripts/brr.py` — deploy/start/stop/status/pps-test qua root SSH USB.
- Docs: phase0-pps-smoke-test.md, phase0-push-test.md,
  phase0-background-test.md, phase0-task2-runtime.md.
- Runtime: PingBerry Python 3.11 QNX bundle, pin 61b57f4 + sha256;
  sqlite3 thiếu → thiết kế JSONL.

## 0.0.0 — 2026-12-10/11

- docs/berryrelay-research.md: nghiên cứu 12 repo (Android + BB10),
  so sánh kiến trúc A–D, quyết định phase 0 theo hướng PingBerry.
