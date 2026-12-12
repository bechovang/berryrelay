# BerryRelay — Daemon/background research (Phase 0.2 Task 4)

Câu hỏi: receiver Python hiện chạy như process-con của Term49. Nó sống được
bao lâu, và có đường nào độc lập hơn không? Tất cả dựa trên source đã đọc
(phase nghiên cứu) + đo thực tế trên máy — **phân biệt rõ bằng chứng vs
suy đoán**.

## 1. Ba cơ chế chạy nền trên BB10

| Cơ chế | Là gì | Bằng chứng |
|---|---|---|
| **Minimized app / Active Frame** | app GUI bị minimize nhưng process vẫn sống; BB10 có thể cấp Active Frame (mini preview) | ✅ **ĐO THẬT (11/12): Term49 minimized, receiver (process con) sống ổn định ≥67 phút, endurance 5/5 probe, uptime 4167s không reset** |
| **Headless entry point** (native) | bar-descriptor khai entry `Qnx/Elf` thứ 2 chạy không UI, kích bởi invocation (TIMER_FIRED, action custom) | ✅ bbport chứng minh hoạt động thật (TIMER_FIRED, min 6 phút/lần); SignalBerry dùng cùng pattern |
| **Independent process** (spawn từ app, không headless) | process con thoát khỏi vòng đời UI? | ❓ **chưa test trên Q20 này** — PingBerry chạy `&` trong Term49 shell, hành vi khi Term49 bị đóng hoàn toàn chưa có bằng chứng |

## 2. Kết quả nghiên cứu source 4 repo

### PingBerry (Term49)
- Process Python chạy `&` trong shell Term49; auto-start qua `~/.profile`
  khi shell interactive non-SSH. **Không daemonize, không headless entry**.
- Chết cùng Term49 nếu Term49 bị kill — thiết kế chấp nhận điều đó.

### SignalBerry (Go daemon + Cascades)
- `signalberryd` là **entry point `Qnx/Elf` riêng** trong cùng BAR — process
  độc lập với UI, invoked qua invocation framework.
- Manifest xin `_sys_run_headless` + `_sys_headless_nostop` + `_sys_headless_xlarge`
  (system="true") — nhưng **cơ chế sống còn thực tế vẫn là timer 6 phút**
  (`InvokeRecurrenceRule(Minutely).setInterval(6)` + registerTimer) — không
  có bằng chứng nostop được cấp hiệu lực.
- UI spawn daemon: invoke target service → fallback `QProcess` với
  `-foreground` (exit khi UI đóng).
- **Single-instance**: fcntl F_SETLK trên `<data>/engine.lock` — đã copy vào
  receiver của mình.

### bbport (Matrix client)
- Headless entry + `bb.action.system.TIMER_FIRED` + `_sys_run_headless`
  **hoạt động trên máy thật hiện nay** (không cần signature BlackBerry).
- `_sys_headless_nostop` **không bao giờ chạy** trên thiết bị thật (cần
  duyệt tay BlackBerry — chương trình đã chết). Cascades-Samples
  `headlesservice/` dùng đúng permission chết này → KHÔNG làm mẫu.

### Zalo10
- 2 entry point trong bar-descriptor (UI + headless) nhưng source headless
  không có trong repo → chỉ tham khảo manifest.

## 3. Áp dụng cho BerryRelay — trạng thái & kế hoạch

**Hiện tại:** receiver = process con của Term49. Bằng chứng: minimized +
khóa máy sống ≥67 phút (endurance); **đóng app hoàn toàn = chết ngay
(đã đo 12/12)**. Ổn định khi chủ máy tuân thủ "minimize, không đóng".

**Kịch bản rủi ro chưa có bằng chứng (test khi chủ máy rảnh, không sửa hệ
thống):**
1. **Đóng Term49 hoàn toàn** — ✅ **ĐÃ ĐO (23:53 ngày 12/12): receiver CHẾT.**
   Bằng chứng: ping Q20 OK (Wi-Fi sống) + curl :8444 connection refused
   (process chết). Phân loại nguyên nhân #1 (process chết) theo
   phase0-background-test.md. ⇒ Term49 minimized sống, closed chết —
   quy tắc vận hành: minimize, không đóng app. Watchdog trong Term49 vô ích
   (chết cùng nhau). Độc lập hoàn toàn = headless BAR (phase sau).
2. **Reboot Q20**: receiver không tự chạy (chưa có autostart — cố ý, đúng
   ràng buộc). Autostart sau reboot khả năng duy nhất không đụng boot
   scripts: headless entry BAR (cần build — ngoài phase này) hoặc
   `~/.profile` của Term49 (bị cấm bởi ràng buộc "không sửa ~/.profile").

**Đường dài hạn (không làm trong 0.2):** viết headless entry point theo
recipe bbport/SignalBerry (timer 6 phút + watchdog restart + fcntl lock) —
cần build BAR, tức phase tiếp theo sau 0.2.

**Watchdog (giữa 2 lần):** có thể add vào start.sh một vòng lặp giám sát
nhẹ (chạy trong Term49) — CHƯA làm, đợi kết quả test đóng-Term49 để biết
watchdog có ý nghĩa gì không (nếu Term49 chết mang theo watchdog thì vô ích).
