# BerryRelay — CHANGELOG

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
- `scripts/brr.py` — deploy/start/stop/status/pps-test qua root SSH USB
  (AutoRoot kit ssh_config, root@169.254.0.1).
- Docs: phase0-pps-smoke-test.md, phase0-push-test.md,
  phase0-background-test.md (ma trận A–K + phân loại nguyên nhân 1–4),
  phase0-task2-runtime.md (ping pin 61b57f4, checksum, module audit).
- Runtime: PingBerry Python 3.11 QNX bundle clone vào `ref/pingberry`
  (gitignored), pin + sha256; sqlite3 thiếu → thiết kế JSONL.
- Đã kiểm: py_compile tất cả file, logic itemid offline. Chưa chạy trên
  thiết bị (Q20 chưa nối USB).

## 0.0.0 — 2026-12-10/11

- docs/berryrelay-research.md: nghiên cứu 12 repo (Android + BB10),
  so sánh kiến trúc A–D, quyết định phase 0 theo hướng PingBerry.
