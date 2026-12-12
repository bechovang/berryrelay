# AGENTS.md — Hướng dẫn cho AI agent làm việc với repo BerryRelay

> Mục tiêu repo: đồng bộ notification Android → BlackBerry Q20 (BB10) qua
> LAN bằng Python receiver chạy trong Term49 sandbox. **Đang hoạt động thật**
> (production-lite) — đọc kỹ các ràng buộc trước khi chạy lệnh.

## Vòng đời nhanh

- Trạng thái hiện tại + blockers: `STATUS.md` (luôn đọc trước khi làm gì)
- Kết quả test thực tế: `docs/test-results.md`
- Lịch sử quyết định: `CHANGELOG.md`, `docs/` (mỗi file là một journal)
- Nghiên cứu kiến trúc ban đầu: `docs/berryrelay-research.md`

## Kiến trúc đang chạy (đừng phá nếu không có lỗi có bằng chứng)

```
Android [Message487 v1.2.1, MIT, F-Droid]
  → POST https://berryrelay.phucnn.io.vn:8444/notify   (Let's Encrypt cert)
    Header: Authorization: Bearer <token>               (token trong local/, gitignored)
Q20 Term49 sandbox: ~/berryrelay/berryrelay.py :8444 TLS
  → dedupe theo event_id + content_hash → ghi PPS /pps/services/notify/control
  → Notification Center / banner lock screen (không cần app BAR)
```

- Sender upstream: https://github.com/andre487/AndroidMessage487 (pin
  `ref/AndroidMessage487` @ eab80f37). Giao thức ACK: HTTP 200 +
  `{"status":"accepted","event_id":"<cùng id>"}` — duplicate đã-accepted
  cũng phải ACK accepted (không sẽ retry vô hạn).
- Receiver hỗ trợ cả schema Message487 lẫn schema webhook cũ (cobanov).
- SMS (`message_type=="sms"`) bị receiver trả **400** — hard-block có chủ ý.
- App ngân hàng (`BANK_PACKAGES` trong berryrelay.py) cũng trả **400
  `bank_blocked`**, NGOẠI LỆ notification chứa "số dư"/"balance" được
  forward (match in-RAM, không log). Sửa danh sách = edit BANK_PACKAGES +
  deploy + restart.

## Q20 / BB10 — ràng buộc vật lý đã xác minh (KHÔNG đi thử lại)

| Ràng buộc | Chi tiết |
|---|---|
| **Exec policy** | SSH root KHÔNG exec được binary từ `/tmp`, `/var`, `/apps` (EPERM). `/base/usr/bin/python3.2` là hardened build từ chối `-c` và đọc script dưới root. Chỉ binary hệ thống (`/bin`, `/base/usr/bin`) chạy được từ SSH |
| **Runtime location** | Receiver bắt buộc nằm trong Term49 sandbox: `/accounts/1000/appdata/com.example.Term49.gYABgFEqMSpja5S6kL.DWpWmq50/data/berryrelay` — chỉ context Term49 exec được binary từ `$HOME` app |
| **Port** | <1024 không bind được cho uid app; **8443 bị service nội bộ QNX chiếm** (BLACKBERRY-A79A web server) → dùng **8444** (kiểm `netstat -an` trước khi đổi) |
| **Userland thiếu** | `nohup`, `wget`, `head`, `printf`, `grep -a/-w/-B/-o`, `sqlite3` — thay bằng: `tail`, curl từ PC, JSONL thay SQLite |
| **Python bundle** | PingBerry Python 3.11 (MIT), pin commit `61b57f4` của pingberry. Env: `PYTHONHOME=$BASE`, `PYTHONPATH=$BASE/python3.11:$BASE/python3.11/lib-dynload` |
| **Kill process** | `runtime/pid` không đáng tin (start.sh lỗi ghi đè). Tìm PID thật: `pidin arg | grep berryrelay.py` rồi `kill <pid>` (shell builtin, chạy được cả từ SSH) |
| **PPS** | Message phải **single-write** (2 lần append = message bị drop dù write OK). `flock` trước khi ghi |
| **USB SSH** | `ssh -F <kit>/ssh_config -o BindAddress=169.254.0.2 bb10-root` (root@169.254.0.1, kit tại `D:/BB10/bb10-volte/private/root-kit-d4f341ba04ae`). USB NIC hay rớt — kiểm `ipconfig` trước. Wi-Fi IP Q20 xem qua `ifconfig bcm0` |
| **Crash correlation** | 2 lần dev-mode/connection chết ngay sau chuỗi exec-EPERM từ SSH (nguyên nhân chưa chứng minh). **Quy tắc: không exec binary lạ qua SSH** |

## Lệnh chuẩn

```bash
# Deploy receiver + config + start.sh từ PC
py scripts/brr.py deploy
# hoặc tay (tar vì scp -r không chạy với QNX):
tar cf - python3.11 | ssh -F $KIT/ssh_config -o BindAddress=169.254.0.2 bb10-root "tar xf - -C /accounts/.../berryrelay"

# Restart receiver: chủ máy chạy trong Term49 (SSH không exec được):
#   kill $(pidin arg | grep berryrelay.py | awk '{print $1}')   ← nếu shell có awk; không thì tìm tay
#   ./start.sh

# Health (từ PC, qua domain thật — cert verify luôn bật, KHÔNG dùng -k/-k trong test)
curl -s https://berryrelay.phucnn.io.vn:8444/health

# Cert: hết hạn 11/03/2027, threshold 30 ngày
py scripts/renew-cert.py --check | --force | --rollback

# Endurance test (PC): py scripts/endurance-test.py <q20-ip> <token> --schedule 1,5,15,30,60
# Watch events (PC): py scripts/watch-events.py --duration-min 60
```

## Security — ràng buộc bất di bất dịch

- **Không commit**: token, cert, `local/`, `runtime/`, `logs/` (gitignore sẵn).
  Scan trước mỗi push: `git ls-files | xargs grep -l <token-prefix>`.
- **Không disable TLS verification** bất cứ đâu (kể cả curl `-k` trừ khi
  diagnostic-only và không ghi nhận là PASS).
- **Không public port ra Internet** — cert dùng DNS-01, không mở router.
- **Không forward SMS/OTP/ngân hàng**: receiver trả 400 cho `message_type=sms`.
- **Không log nội dung notification** — history chỉ metadata (lengths).
- Thử nghiệm nội dung thật: chỉ app do chủ máy allowlist trong Message487.

## Quy ước làm việc

1. **Bằng chứng trước khi sửa**: chẩn đoán bằng counters (`/health`),
   `server.log`, `pidin` — không suy diễn nguyên nhân, không quy lỗi lịch sử
   (vd sự cố SSH/USB cũ).
2. **Không đánh dấu PASS nếu chưa kiểm chứng** — HTTP 200 ≠ banner hiện.
   Visual verification luôn do chủ máy xác nhận và được ghi là vậy.
3. **Không viết lại thành phần đang hoạt động** nếu chưa có lỗi có bằng chứng.
4. Commit **chọn lọc** (`git add <file>`, không `git add .`), không force-push.
5. Repo này public → mọi nội dung docs phải sạch credentials/PII.
6. Thay đổi kiến trúc lớn → ghi vào CHANGELOG + cập nhật STATUS trước khi code.

## Chuẩn payload (tham khảo nhanh)

Message487: `{"schema_version":1,"event_id":"<uuid>","device_id":...,
"device_code":"redmi-note-13-pro","message_type":"notification|test|sms",
"occurred_at":"ISO8601","source":"<packageName>","source_name":"<AppName>",
"title":null|str,"text":"...","sender":null,"channel_id":...}`

Legacy webhook: `{"package","packageName","app","appName","title","text",
"big_text","key","notificationKey","post_time","postedAt",...}` (field trùng
camel/snake).

Display format (không tham gia dedupe): title = `"<App> · <title gốc>"`,
fallback mapping trong `APP_NAMES` (receiver/berryrelay.py).
