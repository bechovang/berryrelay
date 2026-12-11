# BerryRelay — STATUS

Cập nhật: 2026-12-11. Phase 0 (Python notification bridge).

## Mục tiêu hiện tại

Một notification từ Android xuất hiện trên Q20 đang khóa màn hình,
không cần PC làm trung gian.

## Quyết định đã chốt

- Android sender: cobanov/notification-relay-webhook (nguyên bản, không fork)
- Python QNX runtime: PingBerry bundle (MIT, pin `61b57f4`)
- Notification: ghi PPS `/pps/services/notify/control`
- Kiến trúc: HTTP push + pull fallback; không MQTT/cloud/PC trung gian
- Python có thể là backend production nếu Task 6 chứng minh đủ ổn định

## Trạng thái Task

| Task | Trạng thái | Ghi chú |
|---|---|---|
| 0 Git safety | ✅ | repo mới trong `my bb q20`, nền `382b4b4`; .gitignore; chưa có remote — commit local |
| 1 PPS smoke test | ⏳ chờ thiết bị | script `receiver/notify.py` + checklist `docs/phase0-pps-smoke-test.md`; **Q20 chưa nối USB** (ping 169.254.0.1 fail) |
| 2 Python runtime | ✅ chuẩn bị | bundle đã clone + checksum + module audit; **sqlite3 thiếu** → dùng JSONL; chưa SCP lên máy |
| 3 Minimal receiver | ✅ code | `receiver/berryrelay.py` + `notify.py`; đã py_compile + logic test offline; chưa chạy trên QNX |
| 4 Push test | ⏳ chờ thiết bị | `receiver/test_push.py` (8 case) + checklist `docs/phase0-push-test.md` |
| 5 Pull fallback | ✅ code | `berryrelay.py pull`; upstream `/recent` **không áp dụng app filter** → receiver tự lọc |
| 6 Background test | ⏳ chờ thiết bị | ma trận A–K + quy tắc phân biệt nguyên nhân `docs/phase0-background-test.md` |
| 7 Independent daemon | ⏳ chưa bắt đầu | sau khi Term49 PoC chạy |
| 8 Security | 📝 ghi nhận | plain HTTP chỉ dữ liệu giả; gate trước dữ liệu thật: HTTPS, filter sender, không OTP, history giới hạn 2MB (đã implement), không public port |
| 9 Deployment | ✅ code | `scripts/brr.py` (deploy/start/stop/status/pps-test) qua root SSH USB kit |
| 10 Output | ✅ | files này |

## Blockers / cần thiết bị

1. **Q20 chưa nối USB** — mọi test device-side (Task 1, 4–6) chờ kết nối.
2. `scripts/brr.py` có biến `PY` (đường dẫn python trên máy) là placeholder —
   cập nhật sau khi SCP runtime vào `/var/berryrelay-py` (Task 2 deploy).
3. Token tạo khi setup: `python -c "import secrets;print(secrets.token_urlsafe(32))"`
   → lưu `local/berryrelay-config.json` (gitignored).

## Bước tiếp theo

1. Nối Q20 USB → `py scripts/brr.py deploy` (runtime + receiver)
2. Task 1: `pps-test` từ SSH root + lặp trong Term49, điền checklist
3. Task 4: `test_push.py` từ PC, xác minh bằng mắt trên khóa màn hình
4. Task 6: chạy ma trận A–K, điền kết quả vào đây

## Kết quả đo (điền khi chạy)

- Task 1 (PPS): chưa chạy
- Task 4 (push): chưa chạy
- Task 6 (background): chưa chạy
- Latency push → banner: chưa đo
