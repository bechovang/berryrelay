# BerryRelay — Nghiên cứu kiến trúc (chưa build)

**Mục tiêu:** Đồng bộ notification từ Android (máy hiện đại) → BlackBerry Q20 (BB10) qua Wi-Fi LAN.
**Phạm vi báo cáo này:** nghiên cứu source thực tế của 10 repo, so sánh, đề xuất kiến trúc. Chưa build, chưa cài, chưa sửa hệ thống, không mở network service ra Internet.

---

## 1. Bảng so sánh repo Android (sender)

| Tiêu chí | cobanov/notification-relay-webhook | ItsAzni/NotificationForwarder | onrunun/notifmirror | alessandrolattao/lanotifica | eja/ntfy-relay | KDE/kdeconnect-android |
|---|---|---|---|---|---|---|
| Ngôn ngữ / UI | Kotlin, Compose, minSdk 26 | Kotlin, Compose | Kotlin, Compose, minSdk 26 | Kotlin, Compose, **minSdk 34** | Kotlin (3 file) | Kotlin |
| Transport | HTTP POST webhook (OkHttp), N webhook song song | HTTP POST webhook (URL/method/template cấu hình được) | **WebSocket wss** tới server macOS | **HTTPS bắt buộc** tới Go server | ntfy publish (POST + `X-Title`) | TCP 1716 + UDP broadcast/mDNS + TLS |
| Payload | JSON phẳng (camel + snakeCase trùng): `title, text, package, app, key, post_time…` | JSON: `deviceId, packageName, appName, title, text, postedAt, notificationKey`; hỗ trợ custom template | Wire protocol riêng tag `"t"`: `Posted(key, pkg, title, text, icons base64, actions…)` | JSON: `key, app_name, package_name, title, message, urgency, timeout_ms` | body = text, title trong header | JSON newline packet `kdeconnect.notification` (kèm icon nhị phân) |
| NotificationListenerService | `NotificationRelayService.kt` — extract title/text/subText/bigText/category/key | `AppNotificationListenerService.kt` — title/text/bigText | `MirrorListenerService.kt` — đủ nhất, cả largeIcon/picture + **actions** | `service/NotificationForwarderService.kt` — key/title/message/urgency | `NotificationListenerService.kt` — chỉ title/text | `plugins/notifications/NotificationReceiver.kt` (plumbing) + `NotificationsPlugin.kt` (build packet) |
| App filtering | Whitelist/blacklist `ForwardMode` + SharedPreferences | `FilterMode { ALL, WHITELIST, BLACKLIST }` | `BlockedApps.kt` (sync 2 chiều với Mac) | Blacklist (DataStore) | **Không có** | Per-app enable trong plugin settings |
| Queue / retry | ✅ Queue SharedPreferences + retry 3 lần exponential backoff | ✅ **Room + WorkManager**, max 10 retry, dedupe LRU 512 entries window 500ms | ✅ In-memory queue + reconnect backoff | ❌ **Drop khi offline** | ❌ Fire-and-forget | N/A (connection stateful) |
| Dedupe | ❌ (có field `key` để receiver tự dedupe) | ✅ hash (title,text,bigText) | ✅ fingerprint `title\0text` | Implicit qua `key` | ❌ | `id` stable |
| Pairing / mã hóa | Custom header tự khai (vd Bearer) | Auth NONE/BEARER/CUSTOM, plaintext | QR pairing + TLS self-signed + cert fingerprint pinning + shared secret | QR pairing + mDNS `_lanotifica._tcp` + Bearer token (constant-time compare) + TLS pinning | Không | TLS + pairing state machine + verification code SHA-256 cert |
| RemoteInput reply | ❌ | ❌ | ✅ `replyByKey()` đầy đủ nhất | ❌ (dismiss-only: DELETE /notification) | ❌ | ✅ `kdeconnect.notification.reply` + `RemoteInput.addResultsToIntent` |
| Foreground/battery/boot | ✅ FGS + battery exemption + BootReceiver | ✅ WorkManager scheduler | WifiLock/RadioKeepAlive | ✅ FGS + HealthMonitor | ❌ | N/A |
| License | **AGPL-3.0** | **MIT** | GPL-3.0 | GPL-3.0 | GPL-3.0 | **GPL-2.0+** |

## 2. Bảng so sánh repo BB10 (receiver)

| Tiêu chí | localsend-bb10 | bbxshare | Zalo10 | bbport | Cascades-Samples |
|---|---|---|---|---|---|
| Stack | Cascades C++03, Qt 4.8.5 | Cascades C++ | Cascades C++/QML lớn | Cascades, Qt 4.8, mbedTLS vendored | Cascades mẫu chính thức |
| Networking | `InboundTcpServer : QTcpServer` + HTTP router + TLS vendored (posix-tls); UDP multicast 53317 | **Raw POSIX socket + pthread**: TCP server port động, mDNS UDP 5353 | QNAM + WebSocket (client) | TLSNetworkAccessManager (mbedTLS dưới Qt API) | Không có sample TCP server |
| Notification | ❌ (chỉ trong UI) | ❌ | ✅ UDS Hub API + `NotificationDialog` trên lock screen | ✅ `bb::platform::Notification` + Instant Preview + invoke-target | ✅ QML `Notification`, `bb::device::Led` |
| Hub integration | ❌ | ❌ | ✅ **UDS C API** (`-lunifieddatasourcec`) — inbox item thật, mark read/delete | ❌ (chỉ Hub entry qua Notification) | ❌ |
| Headless | ❌ | ❌ | 2 entry point trong bar-descriptor nhưng **source headless không có trong repo** | ✅ **Hoạt động thực nghiệm trên máy thật**: `bb.action.system.TIMER_FIRED` + `_sys_run_headless` | `headlesservice/` + `headlesserviceui/` — nhưng dùng `_sys_headless_nostop` mà bbport chứng minh **không chạy được** (cần BlackBerry duyệt tay — chương trình đã chết) |
| Chạy khi khóa màn hình | Không (foreground-only) | Không | Có (CallAlertDialog re-notify 8.5s) | Có (headless → notification) | — |
| BAR prebuilt | ✅ v0.2.0-build4 | ✅ v0.4.3.14 | ✅ 1.7.1.0 | ✅ 1.0.2.1 | ❌ |
| License | **MIT** | GPLv3 | GPLv3 (non-commercial, takedown) | GPLv3 | **Apache-2.0** |

---

## 3. Code / functions đáng tái sử dụng

### Android
| Nguồn | File | Nội dung |
|---|---|---|
| notification-relay-webhook | `NotificationRelayService.kt`, `NotificationPayloadBuilder`, `WebhookManager.postData()`, `BatteryOptimization.kt`, `BootReceiver.kt`, queue trong prefs | Toàn bộ sender pipeline — dùng nguyên vẹn, không fork |
| NotificationForwarder | `worker/QueueWorker.kt`, `data/QueueDao.kt` | Pattern queue Room + WorkManager nếu cần nâng cấp sender |
| notifmirror | `MirrorListenerService.replyByKey()` | Reference duy nhất cần nếu làm tính năng **reply từ BB10** |
| kdeconnect-android | `NetworkPacket.kt`, `PairingHandler.kt`, `SslHelper` | Chỉ tham khảo nếu sau này muốn protocol 2 chiều chuẩn |
| lanotifica | `CryptoUtils.createPinnedOkHttpClient`, `server/internal/handler/auth.go` (constant-time compare) | Pattern bảo mật phía receiver BB10 nên bắt chước |

### BB10
| Nguồn | File | Nội dung |
|---|---|---|
| localsend-bb10 | `src/receive/HttpServer.h/.cpp` (`InboundTcpServer`), `src/receive/ReceiveServer.cpp` (route + stream body), `HttpConnection.cpp` (parser) | Khung HTTP server BB10 — **MIT, ghép tự do** |
| bbport | `BBportHeadless/src/headless_main.cpp`, `applicationheadless.cpp`, `src/matrix/notificationmanager.cpp`, bar-descriptor (2 entry point + TIMER_FIRED + `post_notification` + invoke-target notification) | Recipe headless + notification đã được chứng minh chạy thật |
| Zalo10 | `src/core/HubIntegration.hpp/.cpp` (UDS), `src/core/voice/CallAlertDialog.cpp` (banner trên lock screen) | Nếu muốn Hub inbox thật / dialog trên khóa màn hình |
| Cascades-Samples | `headlesservice/src/applicationheadless.cpp`, `notifications/assets/main.qml` | Tham khảo QML Notification + giao tiếp UI↔headless (QSettings + QFileSystemWatcher) |

---

## 4. So sánh transport: push / pull / WebSocket

| Phương án | Ưu | Nhược | Đánh giá cho BB10 |
|---|---|---|---|
| **HTTP push** (Android POST → BB10 HTTP server) | Đơn giản nhất, 1 chiều, ít state, dễ debug curl | BB10 phải chạy server liên tục; cần retry phía sender (có sẵn) | ✅ **Chọn cho PoC** |
| Pull (BB10 poll GET) | BB10 kiểm soát vòng đời | Độ trễ polling, tốn pin, headless BB10 chỉ chạy trigger-based → poll kém tự nhiên | ❌ |
| WebSocket push | Realtime, 2 chiều (mở đường cho reply) | TLS + heartbeat + reconnect phía BB10 = đáng kể hơn; Qt 4.8 không có WS sẵn | Về sau nếu cần reply |
| ntfy qua server trung gian | Sender dùng được ntfy-relay nguyên bản | Cần ntfy server (PC hoặc self-host), thêm hop | ❌ trái mục tiêu "không cần PC" |

## 5. Pairing & mã hóa — các mức

1. **PoC (LAN thuần):** HTTP plain + bearer token trong custom header của webhook app. Chấp nhận trên hotspot riêng.
2. **Token + kiểm tra:** `Authorization: Bearer <random 32B>`, so sánh constant-time (pattern `auth.go` của lanotifica), bind theo IP đã pair.
3. **TLS self-signed + pinning:** chuẩn lanotifica/notifmirror — trên BB10 dùng `QSslSocket` (Qt 4.8 hạn chế: system OpenSSL BB10 chỉ TLS 1.0 — bbport phải vendored mbedTLS vì lý do này). Đây là blocker thực tế về TLS hiện đại trên BB10 (chi tiết §8).
4. **Application-layer crypto (khuyến nghị dài hạn):** mã hóa payload AES-256-GCM với key trao đổi qua QR pairing một lần, phía BB10 dùng OpenSSL vendored — **không phụ thuộc TLS stack hệ thống**. Đây là đường tránh blocker TLS 1.0.

## 6. RemoteInput reply (v2 — optional)

- Android side: copy pattern `MirrorListenerService.replyByKey` (notifmirror) — tìm action có `remoteInputs.allowFreeFormInput`, `RemoteInput.addResultsToIntent` + `actionIntent.send()`.
- BB10 side: cần kênh 2 chiều (WebSocket hoặc HTTP POST ngược BB10→Android) → kéo transport ra khỏi mức "HTTP push đơn giản".
- **Khuyến nghị: hoãn sang phase 2.** PoC chỉ forward một chiều.

---

## 7. Kiến trúc đề xuất

```
┌──────────────── Android ────────────────┐      ┌──────────────── Q20 / BB10 ───────────────┐
│ notification-relay-webhook (không sửa)  │      │  BerryRelay.bar (Cascades C++)             │
│                                         │      │                                            │
│ NotificationRelayService                │      │  ┌─ UI entry point (Cascades)              │
│  └ WebhookManager ──HTTP POST JSON──────┼──────┼─▶│  InboundTcpServer (QTcpServer)          │
│     http://<q20-ip>:8080/               │ LAN  │  │  ├ HTTP router: POST /notify            │
│     + header Authorization: Bearer …    │      │  │  ├ parse JSON → dedupe theo "key"       │
│  Offline queue + retry 3x (có sẵn)      │      │  │  └ bb::platform::Notification::notify() │
└─────────────────────────────────────────┘      │  └─ Headless entry (TIMER_FIRED ~6 phút,   │
                                                 │     recipe bbport) — giữ server alive +    │
   Android hotspot (Q20 hoặc máy khác join)      │     retry notification khi UI bị kill      │
                                                 └────────────────────────────────────────────┘
```

**Nguyên tắc: tận dụng sender có sẵn, tự viết 100% phía BB10.**

- Android app **không fork, không sửa**: notification-relay-webhook đã có filtering UI, payload JSON, queue offline, retry, boot receiver, battery exemption. Miễn phí sửa cấu hình (webhook URL = Q20).
- BB10 receiver = ghép `InboundTcpServer/HttpConnection` (localsend-bb10, MIT) + notification/headless recipe (bbport, GPLv3 — chỉ tham khảo kỹ thuật; nếu copy code thì phần đó thành GPLv3. Có thể viết lại theo recipe để giữ nguyên license riêng).

## 8. Blocker kỹ thuật

1. **TLS hiện đại trên BB10** — system OpenSSL của BB10 dừng ở TLS 1.0; muốn TLS ≥1.2 phải vendored mbedTLS/OpenSSL (bbport làm vậy). Giải pháp thay thế: application-layer encryption (§5.4) hoặc chấp nhận plain HTTP trên hotspot riêng cho PoC.
2. **Headless resident không khả dụng** — `_sys_headless_nostop` cần BlackBerry duyệt tay (chương trình đã chết). Chỉ còn `_sys_run_headless` trigger-based; TIMER_FIRED min 6 phút (floor của `InvokeRecurrenceRule`) → server TCP không chạy liên tục khi UI đóng. **Workaround PoC: mở app UI trước (hoặc khóa màn hình với app foreground) — app foreground chạy QTcpServer liên tục.** Câu hỏi mở cần thử nghiệm: QTcpServer trong UI app có bị suspend khi khóa màn hình không → quyết định xem có cần headless ngay không.
3. **Notification trên lock screen khi không có Hub account** — phải bật `NotificationDefaultApplicationSettings::setPreview(Allow)` (recipe bbport); Q20 này phải test thực tế.
4. **Khả năng giữ Wi-Fi hoạt động khi Q20 khóa màn hình** — chưa tìm thấy bằng chứng trong các repo; cần PoC đo thực tế (đây là rủi ro lớn nhất của mục tiêu "chạy khi khóa").
5. **Build toolchain** — Momentics IDE + NDK 10.3.x, không còn signing authority → BAR phải chạy ở Development Mode (đúng như các repo trên vẫn làm).
6. **Qt 4.8 JSON** — không có QJsonDocument đầy đủ; cần parser nhẹ (localsend-bb10 đã có pattern parse nội bộ, hoặc vendored json.cpp).

## 9. Android hotspot không cần PC/router — khả thi ✅

- Android bật hotspot, Q20 join → Q20 có IP trong subnet Android (thường 192.168.43.x).
- Sender POST thẳng tới IP Q20; không cần mDNS/discovery — hardcode IP trong cấu hình BerryRelay.
- Lợi ích bảo mật: mạng chỉ 2 thiết bị, không ai khác trên LAN → plain HTTP + bearer token đủ cho PoC.
- Điểm cần kiểm chứng: một số Android giới hạn hotspot client / suspend network khi khóa — Android giữ màn hình bật pin nóng hoặc disable battery optimization cho app relay.

## 10. Proof of concept tối giản

| Bước | Nội dung | Tiêu chí xong |
|---|---|---|
| PoC-0 | Q20 join Android hotspot, kiểm tra IP, ping từ Android | Kết nối được |
| PoC-1 | Cascades "hello bar": build + cài BAR qua Development Mode (điền theo localsend-bb10/bbport toolchain) | App chạy trên Q20 |
| PoC-2 | Nhét `InboundTcpServer` + minimal HTTP route vào app; test `curl POST /notify` từ Android | Nhận được JSON |
| PoC-3 | Parse title/text/package + dedupe theo `key` → `bb::platform::Notification::notify()` với Instant Preview Allow | Banner + LED trên Q20 |
| PoC-4 | Cấu hình webhook trong notification-relay-webhook trỏ tới Q20; nhận notification thử từ WhatsApp/ngân hàng | End-to-end |
| PoC-5 (rủi ro) | Khóa màn hình Q20, app foreground → đo server còn nhận không; nếu không → đánh giá headless TIMER_FIRED | Quyết định phase 2 |

Không làm trong PoC: RemoteInput reply, Hub UDS, TLS, mDNS.

## 11. Bảo mật thông báo ngân hàng

- Đường truyền: hotspot 2-thiết-bi + bearer token (ngẫu nhiên ≥128 bit, quay định kỳ) — đủ cho PoC; long-term: AES-256-GCM app-layer với key trao đổi qua QR một lần (khớp pattern pairing lanotifica/notifmirror).
- Trên BB10: cho phép chế độ **redact** — receiver chỉ hiện "🔔 Ngân hàng: giao dịch mới", không render `text` trong banner; nội dung đầy đủ nằm trong app/Hub. Người dùng toggle per-app.
- Không log payload ra file trên shared filesystem BB10.
- Token check constant-time; rate-limit route `/notify` (VD 30 req/phút) chống flood banner.

## 12. License compatibility

| Thành phần | License | Hệ quả |
|---|---|---|
| notification-relay-webhook (dùng nguyên, không fork) | AGPL-3.0 | Chỉ *sử dụng* app — không ràng buộc BerryRelay |
| localsend-bb10 (copy HTTP server code) | MIT | Tự do, giữ attribution |
| bbport (tham khảo recipe; copy → GPLv3) | GPLv3 | Nên **viết lại theo ý tưởng** (headless/notification recipe là kỹ thuật, không phải code) để giữ license BerryRelay tự chọn |
| Zalo10 (UDS/Hub, nếu dùng) | GPLv3 non-commercial | Chỉ tham khảo; UDS là API hệ thống BlackBerry nên tự viết được |
| Cascades-Samples | Apache-2.0 | Tự do, giữ NOTICE |

→ Kết hợp khả thi: BerryRelay (BB10) có thể chọn license riêng nếu chỉ viết lại theo recipe + copy phần MIT.

## 13. Ước lượng độ phức tạp tương đối

| Phần | Độ phức tạp | Ghi chú |
|---|---|---|
| Cấu hình Android sender | ★ | Chỉ nhập URL + header |
| BB10 HTTP server | ★★ | Copy + tinh chỉnh từ localsend-bb10 (MIT) |
| Notification + LED | ★★ | Recipe bbport đã chứng minh |
| Dedupe + rate-limit | ★ | Nhẹ |
| Build BAR + cài Development Mode | ★★ | Toolchain cũ, một lần |
| Hotspot + IP config UI | ★★ | |
| Headless service | ★★★★ | Rủi ro behavior khi khóa màn hình; PoC-5 quyết định |
| AES-GCM app-layer + QR pairing | ★★★ | Chỉ khi cần ngoài hotspot riêng |
| Hub UDS inbox | ★★★★ | Optional, theo Zalo10 |
| RemoteInput reply | ★★★★★ | Cần kênh 2 chiều; phase 2 |

## 14. Bổ sung (11/12/2026): SignalBerry & PingBerry

Nghiên cứu thêm 2 repo theo yêu cầu. Phần 1–13 phía trên giữ nguyên; kiến trúc hiện tại chưa đổi — chờ kết quả so sánh ở §14.4.

### 14.1 SignalBerry (Czeslaw102/SignalBerry, beta 0.4.38.43, release 07/12/2026)

Client Signal cho BB10: **daemon Go** (`signalberryd`, `engine/`) + **UI Cascades** (`app/`). License **AGPL-3.0**. Điểm đáng chú ý: Signal protocol nằm trong Go qua `go.mau.fi/mautrix-signal` + `libsignal_ffi.a` static (ARMv7 softfp) — không có gì trong phần đó tái sử dụng được cho BerryRelay. Nhưng **hạ tầng quanh nó là một bản demo hoàn chỉnh của "non-Qt daemon trên BB10"**:

| Thành phần | File | Nội dung tái sử dụng được |
|---|---|---|
| **HubNotify.c** | `app/src/HubNotify.c` → binary `signalberry-hub` | **Giá trị nhất.** CLI C thuần (qcc, `-lunifieddatasourcec`) tạo Hub item thật từ process không-Cascades: `uds_register_client/account/inbox_item`, notification state, context action MarkRead, remove idempotent. Chỉ cần đổi `HUB_ACCOUNT_ID` (0x53425259), MIME, target, icons. Không dính Signal. |
| Go-on-QNX toolchain | `scripts/build-engine.sh` | `GOOS=qnx GOARCH=arm GOARM=7 CGO_ENABLED=1 CC=bb10-clang`, Go fork hỗ trợ target `qnx/arm`, workspace replace `golang.org/x/sys` → `XIAZY/go-sys-qnx`, check `dist list -broken`, validate ELF `readelf -l \| grep ldqnx` |
| Docker toolchain | `build-ui.sh`, `package.sh` | Image `yamsergey/bb10-ndk:0.6`, `docker run --rm --network none`, NDK 10.3.1.995, `blackberry-nativepackager -configuration Device-Release`, tự bundle `libstdc++.so.6`/`libgcc_s.so.1` nếu thiếu |
| ELF validation | `scripts/check-bb10-elf.py` | Deep check NEEDED deps + transitive closure + symbol resolution qua `nm -D` — generic, dùng nguyên cho app khác |
| IPC pattern | `engine/main.go` (`net.Listen("unix")`), `app/src/Bridge.cpp` | UDS `<home>/signalberry/ipc` + newline-delimited JSON (giới hạn 128 KiB, timeout per-op); phía Cascades: `QLocalSocket` + `bb::data::JsonDataAccess`, 1 conn/request |
| Single-instance lock | `engine/main.go` `run()` | `fcntl F_SETLK + F_WRLCK` trên `<data>/engine.lock` — vài dòng, đáng copy |
| Headless manifest | `app/bar-descriptor.xml` | Entry point `Qnx/Elf` (= daemon Go thuần, không Cascades!) với `_sys_run_headless`, `_sys_headless_nostop`, `_sys_headless_xlarge` (system="true"), invoke-target `application.headless` filters: `bb.action.system.TIMER_FIRED` + custom `org.signalberry.client.START` |
| Start-on-boot | `app/src/AppSettings.cpp` `setStartAtBoot()` | `InvokeRecurrenceRule(Minutely).setInterval(6)` + `m_invoker.registerTimer()` — timer 6 phút invoke headless service (recipe HyperBerry GPL-3.0) |
| UI↔daemon lifecycle | `app/src/Bridge.cpp` | UI invoke target service (`org.signalberry.client.START`) → fallback `QProcess` spawn `-foreground`; restart daemon khi `status` fail; đọc file `startup-error` |
| BPS invocation loop | `engine/navigator_qnx.go` | cgo BPS event loop `LockOSThread`, xử lý `NAVIGATOR_INVOKE_TARGET` (hub markread/delete) |

**Lưu ý quan trọng:** SignalBerry xin `_sys_headless_nostop` trong manifest, nhưng cơ chế sống còn thực tế vẫn là **timer 6 phút** (giống bbport) — chưa có bằng chứng trong repo rằng nostop được cấp và hoạt động. Daemon spawn qua QProcess với `-foreground` **exit khi UI đóng**. Không phát hiện gì phủ nhận kết luận của bbport rằng resident headless không hoạt động.

Không dùng được: toàn bộ phần Signal (`account.go`, `libsignal_ffi`, `scripts/ports/*` Rust/BoringSSL patches), UI QML.

### 14.2 PingBerry (andreytakhtamirov/pingberry) — push qua Term49

Push-notifications cho BB10 qua MQTT. Python client chạy trong **Term49** (terminal), server FastAPI + MQTT broker bên ngoài. License **MIT**.

**Phát hiện then chốt — cách tạo native notification từ shell, xác định chính xác:**

KHÔNG dùng binary ngoài, KHÔNG ctypes, KHÔNG invoke framework. PingBerry **mở file PPS `/pps/services/notify/control` và ghi message PPS trực tiếp** — `safe_send_notification()` trong `client/app/subscriber.py`:

```python
msg = {"msg": "notify", "dat": {
    "itemid": itemid, "title": title, "subtitle": subtitle,
    "target": target, "targetAction": target_action,
    "payload": payload_field, "payloadType": payload_type, "payloadURI": payload_uri}}
dat_json = json.dumps(msg["dat"], separators=(",", ":"), ensure_ascii=False)
with open("/pps/services/notify/control", "a", encoding="utf-8") as f:
    fcntl.flock(f, fcntl.LOCK_EX)   # exclusive lock chống write đè
    f.write(f"msg::notify\ndat:json:{dat_json}\n")
    f.flush(); os.fsync(f.fileno())
```

Đây là giao thức PPS nội bộ của Notification Center BB10. Điều kiện duy nhất: process phải có quyền PPS (Term49 "all permissions enabled" cấp cho process con). **Không cần bar-descriptor, invoke-target, hay cài app nào.** `itemid` trùng ⇒ notification bị thay thế (collapse tự nhiên — dedupe miễn phí). Không có LED/sound/vibration set trong code; hiện trên lock screen theo cấu hình hệ thống. Device PIN đọc từ `/pps/services/private/deviceproperties`.

Các chi tiết còn lại:
- **Python tự chứa**: Python 3.11 build riêng cho QNX (`tools/python3/python3` + `libpython3.11.a` + `lib-dynload` có `_ssl`, `_ctypes`), deps bundle sẵn (paho-mqtt 2.1.0, rsa, requests). KHÔNG dùng Python của Term49 → **chạy được từ SSH/shell bất kỳ**, Term49 chỉ là chỗ neo process (`~/.profile` auto-start với `[ -t 0 ] && [ -z "$SSH_CONNECTION" ]`).
- **MQTT**: paho v2, **wss:443** (transport websockets, MQTTv5), clean_start=False + session expiry 30 ngày, keepalive 30s, QoS 1, LWT signed RSA-SHA256. Pin ~2.4%/18h theo README.
- **Background**: không daemonize — process con của Term49; HĐH kill Term49 ⇒ Python chết. Sống khi khóa màn hình chỉ nhờ Term49 giữ resident.
- **Encryption**: TLS wss; payload RSA-2048 **PKCS#1 v1.5** (không OAEP), client decrypt pure-Python.
- **Bỏ MQTT trung gian**: khả thi ✅. Giữ nguyên: PPS notify, Python bundle, RSA encrypt/decrypt, itemid-collapse. Thay: broker → Android POST thẳng tới HTTP server nhỏ chạy trong cùng Python bundle trên BB10 (repo không có HTTP listener phía client — phải tự viết, nhưng là một thread trong `subscriber.py`). Mất: cơ chế LWT biết device offline (không cần với HTTP direct).

### 14.3 Điểm mới thay đổi bài toán

1. **PPS notify (PingBerry)** hạ độ phức tạp phần "hiển thị" của BerryRelay xuống gần bằng 0: có thể làm **PoC không cần build BAR nào** — Android POST → Python HTTP listener trong Term49 → ghi PPS → notification hệ thống trên lock screen. Nhược: phụ thuộc Term49 giữ resident + full-permission terminal.
2. **SignalBerry** chứng minh daemon non-Qt (Go, ELF QNX thuần) chạy được làm headless entry point, và đưa ra recipe hoàn chỉnh: Docker toolchain, single-instance lock, start-on-boot 6 phút, Hub item từ C thuần — chính xác những mảnh mà §8 trước đó gọi là "cần tự xây".

### 14.4 So sánh 4 phương án kiến trúc

| Tiêu chí | A. Qt/C++ HTTP receiver (kiến trúc hiện tại, §7) | B. Go daemon + Cascades UI (SignalBerry pattern) | C. Python daemon trong Term49 (PingBerry pattern) | D. MQTT theo PingBerry |
|---|---|---|---|---|
| **Background reliability** | ★★☆ UI foreground chạy liên tục; headless TIMER_FIRED 6 phút phải tự xây | ★★★ daemon ELF độc lập + timer 6' + single-instance lock + restart từ UI — recipe đã chạy thật | ★★☆ phụ thuộc Term49 không bị kill; không có cơ chế OS-level nào giữ process | ★★☆ như C, cộng thêm phụ thuộc broker + reconnect wss |
| **RAM/CPU** | Thấp (C++, không runtime) | Go GC + mautrix nặng, nhưng SignalBerry set mem limit 20 MiB → daemon relay-only sẽ nhẹ hơn nhiều | Python 3.11 bundle ~vài chục MB RAM; CPU idle thấp | Như C + TLS keepalive 30s |
| **Battery** | Tốt nhất về lý thuyết (foreground khi cần) | Tốt; timer 6' chỉ wake ngắn | Tốt khi idle; Term49 resident có thể bị hệ thống quản lý pin đánh | Sẽ tốn hơn: keepalive 30s qua wss |
| **Build complexity** | Trung bình: Momentics/NDK + ghép localsend-bb10 code | **Cao nhất**: Go fork qnx/arm + x/sys fork + bb10-clang wrapper + CGO + Docker + ELF validation — toolchain nhiều mảnh ngoài repo | **Thấp nhất**: không build gì nếu dùng PoC Term49; muốn BAR thì vẫn phải build | Như C + server FastAPI/broker |
| **TLS compatibility** | TLS 1.0 system; cần vendored mbedTLS hoặc app-layer crypto (§5.4, §8.1) | Nhờ CGO có thể bundle OpenSSL/mbedTLS hiện đại vào binary Go — giải quyết gọn blocker TLS | Python bundle có `_ssl` hiện đại (TLS mới hoàn chỉnh) ✅ | wss:443 với certifi CA — hoạt động |
| **Native notification & Hub** | bb::platform::Notification (recipe bbport); Hub cần UDS tự viết | Cả hai đều có sẵn recipe: PPS không cần; HubNotify.c cho Hub thật | PPS `/pps/services/notify/control` (banner + lock screen, collapse theo itemid); Hub chưa có trong PingBerry | Như C |
| **Không cần PC/server trung gian** | ✅ | ✅ | ✅ (PoC không cần PC) | ❌ bắt buộc broker |
| **Reuse source** | localsend-bb10 (MIT) HTTP server | build scripts, check-bb10-elf.py, HubNotify.c, lock/boot/lifecycle patterns — nhưng **AGPL-3.0**: copy ⇒ AGPL; viết lại theo recipe thì thoát | subscriber.py, PPS notify, Python bundle QNX — **MIT**, reuse tự do | Chỉ nên bỏ |
| **License** | Tự chọn | AGPL-3.0 (nếu copy) | MIT | MIT |

**Kết luận so sánh (không thiên vị Go/MQTT chỉ vì mới):**
- **D (MQTT) loại** ngay — bắt buộc server trung gian, trái mục tiêu đề bài.
- **B (Go)** đẹp về kỹ thuật nhưng toolchain Go-on-QNX là chuỗi fork bên ngoài repo (go fork + x/sys fork + clang wrapper) — rủi ro bảo trì cao cho một receiver một chiều; đáng giá chỉ khi sau này cần logic phẳng phiu (queue stateful, crypto protocol) mà viết C++ đau. Cần đánh giá lại nếu toolchain fork có vấn đề.
- **C (Python/Term49)** là đường **PoC nhanh nhất** (không build BAR, MIT, notification hoạt động ngay) nhưng **không phải đích cuối**: phụ thuộc Term49 resident là nền mong manh nhất về background reliability trong 4 phương án.
- **A (Qt/C++)** vẫn là đích production tốt nhất về reliability/battery/license; bây giờ có thêm dữ liệu SignalBerry cho thấy các phần "khó" (Hub, headless manifest, boot timer) đều có recipe cụ thể để viết lại.

**Đề xuất lộ trình điều chỉnh (đề xuất, chưa chốt — giữ kiến trúc §7 làm đích):**
- **Phase 0 (mới, ~1 ngày):** PoC Term49 theo PingBerry — Android app webhook POST → Python HTTP listener (tự viết, vài chục dòng) → `safe_send_notification()` PPS. Kiểm chứng end-to-end và đo: notification có hiện khi khóa màn hình? process sống bao lâu khi Term49 background?
- **Phase 1:** kiến trúc A như kế hoạch cũ (PoC-1..5 §10), thêm 2 mảnh mới từ SignalBerry: single-instance fcntl lock, `check-bb10-elf.py` vào build; nếu cần Hub → viết lại theo recipe HubNotify.c (tránh AGPL).
- **Phase 2 (headless):** nếu PoC-5 thất bại, so sánh recipe bbport (Qt headless entry) với SignalBerry bar-descriptor (headless ELF entry + TIMER_FIRED) — hai đường, chọn khi có thiết bị test.

### 14.5 Cập nhật blockers (sửa đổi §8)

- §8.3 (notification khi khóa không có Hub account): PPS notify của PingBerry là bằng chứng đường thứ hai không cần NotificationDefaultApplicationSettings — notification từ `/pps/services/notify/control` là notification hệ thống thật.
- §8.4 (Wi-Fi khi khóa màn hình): PoC Phase 0 của PingBerry cũng đo được sớm rủi ro này mà không cần build gì.
- Blocker mới: **Term49 full-permission là yêu cầu bảo mật** — mọi process con của nó có quyền PPS; không dùng thiết bị đó cho mục đích khác khi Phase 0 đang chạy.

### 14.6 License bổ sung (cập nhật §12)

| Nguồn | License | Hệ quả |
|---|---|---|
| SignalBerry | AGPL-3.0 | Copy (HubNotify.c, build scripts) ⇒ BerryRelay phải AGPL; **viết lại theo recipe** giữ license tự chọn. Riêng `AppSettings.cpp` boot timer là adapted từ HyperBerry GPL-3.0 |
| PingBerry | **MIT** | `safe_send_notification()`, Python bundle QNX, itemid-collapse — reuse tự do, giữ attribution. Lý tưởng cho Phase 0 |

## 15. Câu hỏi mở để thảo luận trước khi code

1. Có chấp nhận **app UI phải mở (hoặc foreground) để nhận notification** ở phase 1, và chỉ giải quyết headless ở phase 2 nếu PoC-5 thất bại?
2. Mức bảo mật PoC: plain HTTP + token trên hotspot riêng đã đủ, hay cần AES-GCM ngay từ đầu?
3. Có cần Hub inbox (UDS) hay banner + LED là đủ cho nhu cầu đọc notification ngân hàng?
4. Reply từ BB10 (RemoteInput) có nằm trong mục tiêu ngắn hạn không — nó quyết định transport WebSocket ngay từ thiết kế?
