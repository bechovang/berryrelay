# BerryRelay — Test results (thực tế trên thiết bị)

Cập nhật: 2026-12-11 đêm. Baseline commit `8266cc6`, phase 0.1.

## Phase 0 (11/12/2026, đã commit 8266cc6)

| Test | Kết quả | Bằng chứng |
|---|---|---|
| HTTP push cases | **10/10 PASS** | test_push.py: EN, VI, dup collapse, update-new-banner, 400/401/413, hostile-fields |
| Visual Notification Center | **6/6 đúng** | chủ máy xác nhận; VI font PASS (FONT-A/B chẩn đoán riêng) |
| Lock-screen banner | **PASS** | chủ máy xác nhận khi khóa |
| Dedupe persistence | PASS | case1-en duplicate sau restart probe (state.json) |
| Latency | ~191ms HTTP RTT | LAN Wi-Fi |
| Receiver uptime lúc đó | 487–563s | /health |

## Phase 0.1 — endurance + network recovery (đang chạy)

Q20 **khóa màn hình**, Term49 **minimized** suốt test (cấu hình khó nhất):
| Probe | HTTP | Latency | pps_errors | Ghi chú |
|---|---|---|---|---|
| 1min (21:18) | 200 accepted | (script v1 crash sau khi gửi — delivery vẫn OK, counters +1) | 0 | probe này chứng minh state sau minimize+lock |
| 5min (21:24) | 200 accepted | 253ms | 0 | receiver uptime 867s |
| 15min (21:34) | (đang chờ) | | | |
| 30min (21:49) | (đang chờ) | | | |
| 60min (22:19) | (đang chờ) | | | |

Visual verification (đếm 5 banner "Endurance ...") sẽ do chủ máy thực hiện
một lần sau probe cuối — HTTP delivery KHÔNG đồng nghĩa visual PASS.

## Task 6 — SSL runtime (đã xác minh)

| Mục | Kết quả | Cách đo |
|---|---|---|
| OpenSSL | **3.3.2** | strings trong `_ssl.cpython-311.so` (pull về PC, không exec trên máy) |
| TLS | **1.2 + 1.3** | cùng cách |
| HTTPS server phía receiver | khả thi | python stdlib `ssl` wrap `ThreadingHTTPServer` — cần cài cert; chưa test |
| Certificate validation phía receiver | certifi CA bundle có sẵn trong PingBerry site-packages | |
| Android sender + self-signed cert | **KHÔNG cần fork** | `network_security_config.xml` tin `system` **+ `user`** certificates → cài CA tự ký vào Android user credentials là đủ |
| Sender-side redaction | **KHÔNG có** trong upstream v1.0.0 (payload builder cố định, gửi đủ text) | đọc source — nếu cần redact → mới đánh giá fork (theo đúng điều kiện đề ra) |

→ Blocker TLS 1.0 cũ (§8.1 báo cáo nghiên cứu) **đã giải quyết** ở mức design:
Python bundle có TLS hiện đại; ngày cần HTTPS chỉ cần cert + wrap.
Chưa bật HTTPS vì đang dùng dữ liệu giả (đúng Task 8 phase 0).

## Chưa test (hàng chờ)

- Pull fallback thực địa với Android local server (`GET /recent` + whitelist + dedupe chung)
- Android hotspot topology (K)
- Resource usage A/B (Task 5)
- Independent daemon khỏi interactive shell (Task 7 — sau endurance)
- Visual endurance count (sau probe 60')
