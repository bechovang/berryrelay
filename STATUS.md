# BerryRelay — STATUS

Cập nhật: 2026-12-18. Phase 0 — **KPI chính ĐẠT: notification hiện trên Q20 khóa màn hình.**

## Pin Q20 — đo thực tế 17–18/12 (máy chủ xác nhận số % pin)

- Đo 10:12→13:28 (3h16, màn tắt, không mở máy): **mất 5% ≈ 1,5%/giờ ≈ ~36%/ngày**.
- Receiver sống nguyên khung đo (`uptime_s 12885`, counters bất động,
  `pps_errors 0`) → **BerryRelay loại trừ khỏi nghi phạm pin** (idle tuyệt đối).
- Ngữ cảnh: máy tự tắt 17/12 09:33 do **hết pin (2 ngày không sạc)**, không phải crash.
- Đối chiếu cộng đồng (Reddit/CrackBerry, đã đọc nguyên văn Clean R2 + các
  thread battery): Q20 khỏe radio-tắt ~2,5–3 ngày standby; 1,5%/giờ với WiFi
  bật liên tục nằm trong dải bình thường → **không có bằng chứng pin hỏng**.
- Lưu ý QNX: `pidin time` không tồn tại trên build này; `pidin -p <pid> -F`
  không có field CPU — đo CPU process phải qua `top` trong Term49.
- lockScreenTimeout đã về 300 (chủ máy tự chỉnh; trước đó 3600).

## Kế hoạch firmware Clean R2 (PLAN ONLY)

- `q20-toolkit/docs/firmware-clean-flash-plan.md` — nghiên cứu đầy đủ Clean
  R2 autoloader (Reddit 1m91l7d, đã đọc thread gốc gồm list package removed),
  backup gates, xung đột với root AutoRoot v4 (Clean R2 remove `sys.appworld`
  = mất root) — **chưa thực hiện, chờ chủ máy duyệt + điều tra §4/§5**.

## Mục tiêu hiện tại

Một notification từ Android xuất hiện trên Q20 đang khóa màn hình, không cần PC làm trung gian.
→ PC → HTTP :8080 → Q20 (receiver Python trong Term49) → PPS → banner lock screen: **XÁC MINH THỰC TẾ**.

## Quyết định đã chốt

- Android sender: cobanov/notification-relay-webhook (nguyên bản)
- Python QNX runtime: PingBerry bundle (MIT, pin `61b57f4`) — **chạy trong Term49 sandbox** (xem Blocker E1)
- Notification: ghi PPS `/pps/services/notify/control`
- HTTP push + pull fallback; không MQTT/cloud/PC trung gian
- Python có thể là production backend nếu Task 6 chứng minh ổn định

## Kết quả test thực tế (11/12/2026)

### Task 1 — PPS smoke
| Ngữ cảnh | Write | Notification hiển thị |
|---|---|---|
| SSH root (shell echo, 2 writes) | OK (không lỗi) | ❌ **KHÔNG hiện** — message viết bằng 2 lần append bị bỏ qua; bằng chứng: write success ≠ notification hiển thị |
| Term49 (python, 1 write qua notify.py) | OK | ✅ (toàn bộ 8 notification test hiện) |

### Task 4 — HTTP push (từ PC → 192.168.1.165:8080)
- **10/10 cases PASS**: english, vietnamese-utf8, dup-1st/2nd (collapse `{"status":"duplicate"}`), update-v1/v2 (update → banner MỚI, không bị nuốt), malformed-json 400, invalid-token 401, oversized 413, hostile-fields (target/targetAction/payloadURI bị bỏ qua)
- Counters khớp: accepted 6, duplicate 3, rejected 2, **pps_errors 0**
- Latency HTTP round-trip: ~191ms (LAN Wi-Fi)

### Xác minh bằng mắt (chủ máy, Notification Center)
- 6/6 mục hiện đúng; **tiếng Việt font OK** (FONT-A: `ạ ả ấ ầ ẩ ẫ ậ`; FONT-B: `ơ ư ă â đ Đ ê ô` — cả hai hiển thị chuẩn)
- Dedupe: "Dup test" chỉ 1 mục; update "content v2 CHANGED" hiện banner mới cạnh "content v2"
- **Lock screen banner: CÓ** ✅

### Task 2 — runtime
- PingBerry python 3.11 + stdlib đã nằm ở `~/berryrelay/` trong Term49 sandbox
  (`/accounts/1000/appdata/com.example.Term49.gYABgFEqMSpja5S6kL.DWpWmq50/data/berryrelay`)
- Module audit: đủ 9/10 module cần (sqlite3 thiếu — dùng JSONL)

## Khám phá kiến trúc quan trọng (Blocker E1 — exec policy)

1. **SSH root không exec được binary từ `/tmp`, `/var`, `/apps`** — `Operation not permitted` (EPERM), kể cả `/bin/echo` copy ra `/tmp`. Chỉ binary hệ thống (`/bin`, `/base/usr/bin`) chạy được.
2. `/base/usr/bin/python3.2` (system python) là **hardened build**: `-c` bị tắt cho euid 0 và **không mở được script** dưới root → không dùng được cho receiver.
3. **Chỉ Term49 sandbox context exec được binary từ `$HOME` của app** — đúng thiết kế PingBerry → runtime + receiver phải nằm trong `/accounts/1000/appdata/<Term49>/data/berryrelay` và khởi động từ Term49.
4. **Quan sát an ninh thiết bị (nguyên nhân CHƯA được chứng minh):** 2 lần kết nối SSH chết/dev-mode out xảy ra ngay sau chuỗi thử exec-EPERM từ SSH. Không chạy thử exec từ SSH nữa. Mọi thao tác qua SSH giới hạn ở đọc/ghi file + chạy binary hệ thống.
5. QNX userland thiếu: `nohup`, `wget`, `head`, `printf` (journal cũ: cả printf) → start.sh dùng `&` thuần; health-check qua HTTP từ PC (không phải từ máy).

## Trạng thái Task

| Task | Trạng thái | Bằng chứng |
|---|---|---|
| 0 Git safety | ✅ | commits chọn lọc, token/config trong `local/` (gitignored) |
| 1 PPS smoke | ✅ | SSH root: write OK nhưng KHÔNG hiện (2-write message drop) — lesson learned; Term49: hiện đủ |
| 2 Python runtime | ✅ | Term49 sandbox; 9/10 modules; checksum pin |
| 3 Minimal receiver | ✅ | chạy thật, log `BerryRelay listening on 0.0.0.0:8080` |
| 4 Push test | ✅ HTTP-level | 10/10; visual: 6/6 mục đúng, VI font OK |
| 5 Pull fallback | ✅ code | `pull` command; upstream `/recent` không lọc app → receiver tự lọc. **Chưa test với Android sender thật** |
| 6 Background | 🔶 A xong | A (Term49 foreground) = trạng thái hiện tại, hoạt động. B–K chưa chạy |
| 7 Independent daemon | ⏳ | sau Task 6 |
| 8 Security | 🔶 | plain HTTP dữ liệu giả trên LAN nhà; gate trước dữ liệu thật còn HTTPS+filter+no-OTP |
| 9 Deployment | ✅ đã fix | deploy qua tar-over-SSH vào sandbox; start.sh tự sửa env; brr.py cập nhật path |
| 10 Output | ✅ | file này |

## Cần chủ máy làm tiếp (khi rảnh)

1. **Task 6 B–K**: giảm dần "sự hỗ trợ" — minimize Term49 (B), khóa 1 phút (C), 15 phút (D), 60 phút (E); mỗi lần nói tôi bắn test. Sau đó test Wi-Fi reconnect (J), Android hotspot (K).
2. Cấu hình Android sender (Task 4C): webhook `http://192.168.1.165:8080/notify` + header `Authorization: Bearer <token>` (token trong `local/berryrelay-token.txt`).

## Blockers mở

- **B1 (Task 6)**: ~~receiver sống sót khi Term49 minimize/khóa máy~~ **ĐÃ ĐO: 60' PASS, 5/5 probe, pps_errors 0** (21:18–22:19). Visual 5-banner còn chờ chủ máy đếm.
- **B2**: `ps` trên QNX không grep được args → xác nhận process dùng `runtime/pid` + log. **Lưu ý mới: pid file có thể chứa PID của process đã chết (start.sh ghi đè mỗi lần) — kill theo pid file không đáng tin khi có nhiều lần start lỗi.**
- **B3**: 2-write PPS message từ shell bị drop — mọi PPS write phải single-write (notify.py đã đúng).
- **B4**: port <1024 không bind được cho uid app trong sandbox (EPERM); port 8443 đụng web service nội bộ của QNX (BLACKBERRY-A79A, xác minh bằng response 404 + netstat) → HTTPS chạy trên **8444**. Bài học: kiểm `netstat -an` trước khi chọn port.
- **B6**: restart receiver — pid file có thể chứa PID chết; kill đáng tin nhất qua `pidin arg | grep berryrelay.py` tìm PID thật rồi `kill <pid>` (từ Term49 cùng uid hoặc SSH shell builtin kill).
- **B5 (đã giải quyết)**: upstream Android đổi từ notification-relay-webhook sang **Message487 v1.2.1** (Play Protect hard-block app cũ). Receiver đã hỗ trợ cả 2 schema + ACK contract; HTTPS thật đã chạy: `https://berryrelay.phucnn.io.vn:8443` (LE cert DNS-01 qua Cloudflare CLI `cf` + lego). Xem docs/test-results.md.

## Phase 0.2.3 (12/12/2026) — bank deny-list + clarifications

- **Outbox giải thích "ra ngoài không nhận"**: Redmi rời LAN nhà → domain trỏ
  IP nội bộ → event pending trong Message487 đến khi về Wi-Fi nhà. Đúng thiết
  kế (không public port). Receiver Q20 sống 24.5h không restart.
- **MB Bank — 3 lần đổi rule trong ngày, kết luận cuối (chủ máy xác nhận):
  MB Bank (com.mbmobile) chỉ được qua notification CHỨA "số dư"/"so du"/
  "balance"; mọi notification khác → 400 bank_blocked.** MoMo cho qua hoàn
  toàn. Các ngân hàng khác: chặn như MB.
- **LIVE-VERIFIED trên thiết bị (23:35): MB thường → 400 bank_blocked
  (bank_blocked: 2), MB số dư → accepted (accepted: 50).** Receiver đã
  restart với rule cuối. Banner số dư chờ chủ máy liếc xác nhận (không
  block phase này).
- Bài học: chỉ định rule bằng lời ngắn dễ mơ hồ ("mb cho mà" vs "mb ko cho
  toàn bộ") — rule ngân hàng nên liệt kê dạng bảng trước khi deploy.

- **Đóng-Term49 test (23:53): receiver CHẾT khi Term49 đóng hoàn toàn**
  (ping OK + connection refused = nguyên nhân #1 process chết). Kết hợp
  endurance: minimized sống ≥67'. Quy tắc vận hành: **Term49 chỉ minimize,
  không đóng**. Độc lập hoàn toàn = headless BAR (phase sau, recipe
  bbport/SignalBerry). Watchdog trong Term49 vô ích.
- Chờ chủ máy: ./start.sh lại + minimize (không đóng).

## Môi trường Q20 (13/12/2026)

- Đã cài 9 app mới qua InstallNet (Libris, BerryAmp, Clipboard10, HomeB10,
  HID Forwarder, Screener, Translator, BbXBrowser, Organic Maps) — BerryRelay
  /health OK sau mỗi lần. Chi tiết: q20-toolkit config/apps.yaml.
- Kênh SUD-python install gãy trong context SSH (python3.2 từ chối mở
  script — khác 12/09, chưa rõ nguyên nhân); InstallNet là kênh chính.
- Debloat 12/12: 0/6 gỡ được (permanent + android-app unsupported) — legacy,
  chờ quyết định firmware rebuild của chủ máy (~49 MB).
- OctoBBTools: research-only, không cài (system patch elements).

## SD card + nhạc + app curation (13/12/2026 đêm)

- microSD 60GB format FAT32 (Windows format >32GB từ chối → guiformat
  ridgecrop chính chủ), label Q20SD, 58.2GB usable.
- Nhạc: copy 336 files / 19.18 GB (AyuGram Desktop + Windows Music, gộp
  chung music/), MD5 mẫu 5/5 MATCH, flush + safe eject. Đã lắp vào Q20.
- Cài thêm: Notepad Plus 2.3.5, Berry Explorer 0.2.0-b91 (link chính chủ
  myblackberry.ru store), NoteVault 3.1.5 (APK manual).
- NoteVault gõ tiếng Việt: Android app không dùng IMF → mở issue #1 + PR #2
  upstream (VietnameseTelex engine 14/14 tests) — chờ dev merge.
- BBTunnel/Tailscale: research xong, kế hoạch chi tiết tại
  q20-toolkit docs/tunnel-plan.md — CHƯA kích hoạt.
