# BerryRelay — Test results (thực tế trên thiết bị)

Cập nhật: 2026-12-11 ~22:45. Phase 0.1 — upstream Android đổi sang Message487.

## Phase 0 (commit 8266cc6)

| Test | Kết quả | Bằng chứng |
|---|---|---|
| HTTP push cases | **10/10 PASS** | test_push.py |
| Visual Notification Center | **6/6 đúng**, VI font PASS | chủ máy xác nhận |
| Lock-screen banner | **PASS** | chủ máy xác nhận |
| Dedupe persistence | PASS | state.json sống qua restart |

## Phase 0.1 — endurance (Q20 khóa + Term49 minimized suốt 60')

| Probe | HTTP | Latency | pps_errors |
|---|---|---|---|
| 1' | 200 accepted | (v1 crash đọc response, delivery OK) | 0 |
| 5' | 200 accepted | 253ms | 0 |
| 15' | 200 accepted | 219ms | 0 |
| 30' | 200 accepted | 228ms | 0 |
| 60' | 200 accepted | 221ms, uptime 4167s | 0 |

**Python process sống ổn định 60'+ trong trạng thái khó nhất** — tín hiệu tốt cho
Python-as-production; visual count 5 banner do chủ máy xác nhận (đang chờ).

## Phase 0.1 — Message487 end-to-end

### Upstream đổi (quyết định chủ máy)
- cobanov/notification-relay-webhook bị Google Play Protect hard-block (không
  có "Install anyway") → thay bằng **Message487 v1.2.1** (MIT, F-Droid,
  `life.andre.message487`, release APK + SHA256SUMS + VIRUSTOTAL công khai)
- Pin source: `ref/AndroidMessage487` commit `eab80f37` (tag v1.2.1)

### Audit (source thực tế)
- Payload: object `schema_version/event_id/device_id/device_code/message_type/
  occurred_at/source/source_name/title(nullable)/sender/channel_id`
- ACK contract: HTTP 200 + `{"status":"accepted","event_id":"<cùng id>"}`;
  duplicate đã-accepted phải trả cùng ACK (tránh retry vô hạn)
- Retry: 408/425/429/5xx + network lỗi tự retry; outbox persistent; journal
- TLS: release APK **chỉ tin system CA** (`base-config cleartextTrafficPermitted=false`,
  không user anchors, không self-signed option); debug build chỉ cho HTTP tới
  10.0.2.2/localhost → **HTTPS với cert hệ thống là đường duy nhất**

### Receiver thay đổi (không viết lại)
- `sanitize()` nhận cả 2 schema (source→package, source_name→app,
  event_id→key dedupe, occurred_at→post_time)
- ACK đúng contract Message487; SMS bị **400 `sms_not_forwarded`** phía receiver
- TLS opt-in qua config (`tls_cert`/`tls_key`), vẫn giữ HTTP cho test nội bộ

### HTTPS infra
- Domain: `berryrelay.phucnn.io.vn` → A `192.168.1.165` (DNS-only, Cloudflare API
  qua CLI chính thức `cf` v0.15; dry-run trước khi create; không đụng records khác)
- Cert: Let's Encrypt DNS-01 (lego v5.10 + `CLOUDFLARE_DNS_API_TOKEN`), CN đúng,
  hạn tới 11/03/2027; **không mở port, không public Q20** (A record chỉ có ý nghĩa LAN)
- Port 8443 (port <1024 bị chặn bind cho uid app trong sandbox — EPERM đã chẩn đoán)

### Kết quả
| Test | Kết quả |
|---|---|
| HTTPS cert verify (curl không -k) | PASS |
| Synthetic ACK: notif / dup / test(null title) / sms-400 | **4/4 PASS** |
| Message487 test event từ Redmi → Q20 | **PASS** — `package: life.andre.message487` trong /health |
| Visual banner | **PASS** |
| **Lock screen banner (HTTPS era)** | **PASS** |
| Token rotation | ✅ (cũ lộ trong hội thoại) — config trong `local/`, không commit |

## SSL runtime (Task 6 cũ)

| Mục | Kết quả |
|---|---|
| Python bundle OpenSSL | 3.3.2, TLS 1.2 + 1.3 |
| HTTPS server | ĐANG CHẠY THẬT trên :8443 (LE cert) |
| Android app + cert tự ký | không cần nữa — dùng LE cert thật |

## Chưa test / hàng chờ

- Message487 retry/outbox thực địa: tắt Wi-Fi Android giữa chừng → event vào outbox → khôi phục
- Gia hạn cert tự động (90 ngày): lego renew trên PC + scp + restart Term49 (script hóa sau)
- Task 5: đo resource A/B
- Visual endurance count 5 banner (chủ máy)
- Task 7: daemon độc lập khỏi interactive shell
- Hotspot topology (K)

## Phase 0.2 — real-world validation (12/12/2026)

| Test | Kết quả | Bằng chứng |
|---|---|---|
| Gmail E2E thật | PASS (sau 3 lớp fix: Message487 listener reconnect → port 8443 bị service QNX chiếm → chuyển 8444) | counters +1, last package=com.google.android.gm, app=Gmail |
| Outbox + recovery | PASS | pending events tự retry qua port mới; accepted chỉ +1 (dedupe event_id, không banner trùng) |
| Formatting "App · title" | PASS (Gmail xác nhận; Zalo/Messenger chờ tin thật) | offline FORMAT_OK 6/6 + banner chủ máy xác nhận Gmail |
| PPS icon theo app nguồn | KHÔNG LÀM | không có tài liệu công khai xác nhận support — xem test-results trước |
| Cert renew script | script OK (--check: còn 89 ngày) | deploy path sẽ chứng minh ở lần renew đầu |

### Sự cố & nguyên nhân (đúng quy trình không suy diễn)
1. Gmail không tới receiver → Message487 Notification Listener chưa kết nối; Reconnect listener giải quyết. Receiver counters bất biến chứng minh phía Q20 trong sạch.
2. Không start được receiver mới → stale PID + old-instance giữ fcntl lock + port 8443 đụng service QNX. Fix: kill PID thật qua pidin, chuyển port 8444.
3. USB NIC rớt nhiều lần khi cắm 2 điện thoại — dùng Wi-Fi URL cho test trên Redmi, USB chỉ deploy.

## Phase 0.2.3 — bank deny-list (12/12/2026)

| Test | Kết quả |
|---|---|
| Offline logic (5 case: MB block/balance VN/balance EN/MoMo/VCB) | 5/5 PASS |
| Live: MB "biến động" qua HTTPS thật | **400 bank_blocked** ✅ |
| Live: MB "Số dư" qua HTTPS thật | **accepted** ✅ (banner chờ chủ máy xác nhận) |
| Receiver uptime trước update | 88102s (~24.5h) không restart |

Phạm vi outbox: khi Redmi rời LAN nhà, event pending trong Message487 đến khi
quay lại Wi-Fi nhà — đúng thiết kế (không public port).

### Rule MB Bank — kết luận cuối (12/12, sau 2 lần chốt lại)

| Event MB Bank | Kết quả |
|---|---|
| Chứa "số dư"/"so du"/"balance" | ✅ accepted → banner |
| Còn lại (GD, trừ tiền, quảng cáo...) | ❌ 400 `bank_blocked` |

Offline test MB_BALANCE_ONLY_OK. Live verify lần 0.2.3 đầu: biến động 400 /
số dư accepted — đã chạy trên thiết bị. Bản 0.2.3c (balance-only) cần
restart Term49 để active — chủ máy chưa xác nhận đã start lại khi check.
