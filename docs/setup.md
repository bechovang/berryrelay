# BerryRelay — Setup thực tế (đã xác minh trên Q20, 2026-12-11)

## Kiến trúc Phase 0/0.1

```
Android [Notification Relay Webhook v1.0.0]
   │  POST http://<q20-ip>:8080/notify  + Authorization: Bearer <token>
   ▼
Q20 Term49 sandbox: ~/berryrelay/berryrelay.py (Python 3.11 PingBerry bundle)
   │  JSON → dedupe → PPS single-write
   ▼
/pps/services/notify/control  →  Notification Center / banner lock screen
```

## Trên Q20

Runtime đã deploy tại:
`/accounts/1000/appdata/com.example.Term49.gYABgFEqMSpja5S6kL.DWpWmq50/data/berryrelay/`
(thư mục `$HOME` của Term49 — **bắt buộc**: exec chỉ được phép trong sandbox app, xem STATUS.md §Blocker E1)

Khởi động (Term49, 2 dòng):
```
cd ~/berryrelay
./start.sh
```
- `PPS selftest` chạy trước; receiver nền, log tại `runtime/server.log`
- Dừng: `kill $(cat ~/berryrelay/runtime/pid)`

Deploy lại code từ PC: `py scripts/brr.py deploy`

## Trên Android

1. Cài APK chính chủ: `github.com/cobanov/notification-relay-webhook/releases` (v1.0.0)
2. Notification access: Settings → Special app access → Notification access → bật cho app
3. Battery: chấp nhận "ignore battery optimizations"
4. Webhook:
   - URL `http://<q20-ip>:8080/notify`
   - Header `Authorization: Bearer <token>` (token: `local/berryrelay-token.txt`, KHÔNG commit)
5. App filter: **Allowlist**, chỉ app thử nghiệm ở giai đoạn plain HTTP
6. (Pull fallback) Bật Local HTTP server trong app — port 8787

## IP

Q20 Wi-Fi: xem qua SSH `ifconfig bcm0` (LAN nhà DHCP; hiện 192.168.1.165).
IP thay đổi sau router restart → cập nhật webhook URL trên Android.

## Bảo mật hiện tại (đừng quên)

- Plain HTTP + bearer token — **chỉ dữ liệu giả** trên LAN nhà
- Token ≥24 ký tự random, so sánh constant-time, rate limit 30/phút
- Hostile fields (target/targetAction/payloadURI) bị receiver bỏ qua — invocation fields cố định trong `notify.py`
- Gate trước dữ liệu thật: HTTPS (xem docs/test-results.md §TLS) + sender redaction + không OTP
