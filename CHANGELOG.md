# BerryRelay — CHANGELOG

## 0.2.5-sd-music — 2026-12-13 (đêm)

- microSD 60GB format FAT32 Q20SD (guiformat ridgecrop; Windows format từ
  chối FAT32 >32GB) + copy 336 files / 19.18 GB nhạc (AyuGram + Windows
  Music, gộp chung music/), MD5 5/5 MATCH, safe eject.
- Cài 3 app: Notepad Plus, Berry Explorer (store link chính chủ
  myblackberry.ru), NoteVault (APK manual).
- NoteVault không gõ được tiếng Việt (Android runtime không dùng IMF) →
  mở issue #1 + PR #2 upstream (VietnameseTelex engine, 14/14 codepoint
  tests: đ/â/ă/ê/ô/ơ/ư + 5 tone, j-nặng trên p/t/c/ch, âm chính placement).
- BBTunnel/Tailscale research: khả thi 100% cho "notification ngoài LAN",
  kế hoạch chi tiết tại q20-toolkit docs/tunnel-plan.md — chưa kích hoạt.

## 0.2.4-env — 2026-12-13

- Môi trường Q20: +9 app (InstallNet), SUD-python channel gãy trong SSH
  context, debloat đóng (0/6, legacy ~49MB chờ quyết định flash của chủ
  máy). BerryRelay /health OK xuyên suốt các thao tác cài/gỡ.
- Nhạc 17GB AyuGram: chủ máy chọn bỏ qua (không đủ dung lượng).

## 0.2.3-final — 2026-12-12

- Chốt rule MB Bank (chủ máy): chỉ báo số dư qua ("mb ko cho toàn bộ") —
  revert 0.2.3b. BANK_PACKAGES đầy đủ + balance exception, offline
  MB_BALANCE_ONLY_OK, đã deploy. Restart Term49 còn chờ chủ máy xác nhận.
- Ghi nhận outbox là cơ chế đúng cho Redmi rời LAN (không public port).
- Bài học: rule trừu tượng dạng lời nói nên bảng hóa trước khi deploy.

## 0.2.3-bank-denylist — 2026-12-12

- Phát hiện sự cố "ra ngoài không nhận": Redmi rời LAN nhà → domain trỏ IP
  nội bộ, outbox giữ event đến khi về nhà (đúng thiết kế, không lỗi).
  Q20 receiver sống 24.5h không restart (uptime 88102s).
- Phát hiện bảo mật: notification MB Bank (com.mbmobile) đã đi qua receiver
  (Message487 forward app ngân hàng như notification thường).
- Thêm BANK_PACKAGES deny-list cứng phía receiver (MB/VCB/TCB/BIDV/Vietin/
  Agribank/VPBank/Sacombank/ACB/TPB/Shinhan/HDB/SeABank...): trả
  400 {"error":"bank_blocked"} — không tự retry, nằm trong journal app.
  NGOẠI LỆ theo yêu cầu chủ máy: notification chứa "số dư"/"so du"/
  "balance" được forward (match trong RAM, không log nội dung). MoMo không
  thuộc deny-list.
- Counter mới: bank_blocked. Offline test 5/5; live-on-device test PASS
  (biến động 400 / số dư accepted, counters xác nhận).
- Khuyến nghị chủ máy: gỡ app ngân hàng khỏi allowlist Message487 phía
  Redmi (phòng thủ 2 lớp).

## 0.2.2-e2e-gmail — 2026-12-12

- Gmail E2E PASS: root cause phía sender (Message487 listener reconnect);
  phía Q20 loại trừ bằng counters bất biến.
- Port 8443 đụng web service nội bộ QNX (BLACKBERRY-A79A) → receiver chuyển
  8444; URL mới https://berryrelay.phucnn.io.vn:8444/notify.
- Outbox Message487 + retry thực địa PASS: pending events deliver qua port
  mới, dedupe event_id không sinh banner trùng.
- Kill receiver đáng tin: pidin arg -> kill <pid> (pid file không đáng tin).
- STATUS/test-results cập nhật chi tiết.

## 0.2.1-formatting — 2026-12-11 (đêm, sau d79d8f4)

- Gmail E2E hoạt động sau khi Reconnect Notification Listener của Message487
  (nguyên nhân gốc phía sender — receiver counters không đổi, đã loại trừ).
- Notification formatting (feedback: banner chỉ hiện "tôi: sssss" thiếu tên app):
  - title hiển thị = "<AppName> · <title gốc>", fallback mapping
    (Gmail/Zalo/Messenger/Telegram/Messages/Facebook/WhatsApp) khi thiếu source_name
  - không lặp prefix nếu title đã chứa tên app; title/text rỗng có fallback an toàn
  - **dedupe identity giữ nguyên ev gốc** (event_id + content_hash) — title
    format không tham gia dedupe
  - Unicode/emoji: test offline 6/6 (FORMAT_OK)
- PPS icon theo app nguồn: nghiên cứu — chưa có tài liệu công khai xác nhận
  /pps/services/notify/control hỗ trợ icon riêng → không làm (hàng chờ:
  thử nghiệm thêm attribute icon, PPS thường bỏ qua attribute lạ).
- scripts/renew-cert.py: renewal threshold 30 ngày, backup 1 generation trên
  máy, rollback, --check/--force; cert hiện còn 89 ngày.
- docs/daemon-research.md: 3 cơ chế nền BB10, bằng chứng measured
  (Term49 minimized sống ≥67'), recipe headless (bbport/SignalBerry),
  unknown cần test (đóng Term49 hoàn toàn, reboot).

## 0.2.0-phase0.1 — 2026-12-11 (đêm)

**Upstream Android → Message487 v1.2.1 + HTTPS thật end-to-end (banner lock screen PASS).**

- Quyết định chủ máy: bỏ cobanov/notification-relay-webhook (Play Protect
  hard-block, không Install anyway) → Message487 v1.2.1 (MIT, F-Droid,
  life.andre.message487). Source pin `ref/AndroidMessage487` @ eab80f37.
- Audit source: payload schema (event_id/source/source_name/message_type...),
  ACK contract HTTP 200 + {"status":"accepted","event_id":...}, retry
  408/425/429/5xx, outbox persistent, release APK chỉ tin system CA.
- receiver/berryrelay.py: sanitize() hỗ trợ 2 schema (M487 + legacy webhook),
  ACK đúng contract (duplicate vẫn ACK accepted), SMS → 400 sms_not_forwarded
  phía receiver, TLS opt-in (tls_cert/tls_key).
- HTTPS: berryrelay.phucnn.io.vn → A 192.168.1.165 (DNS-only) qua Cloudflare
  CLI chính thức `cf` v0.15 (đã xác minh publisher/repo trước khi cài;
  dry-run trước khi create record); cert Let's Encrypt DNS-01 bằng lego
  v5.10 + CLOUDFLARE_DNS_API_TOKEN; hạn 11/03/2027; không mở port Internet.
- Port 8443 (uid app không bind được port <1024 — EPERM đã chẩn đoán).
- Token rotate (cũ lộ trong hội thoại); config trong local/ (gitignored).
- Endurance 60' (khóa máy + Term49 minimized): 5/5 probe PASS, latency
  219–253ms, pps_errors 0, receiver uptime 4167s không reset.
- E2E: Message487 test event từ Redmi Note 13 Pro → Q20 trực tiếp qua HTTPS;
  ACK 4/4 synthetic; visual banner + lock screen PASS (chủ máy xác nhận).
- Infra phụ: Cloudflare CLI `cf` cài global; lego v5.10 trong runtime/lego-bin
  (gitignored qua runtime/).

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
