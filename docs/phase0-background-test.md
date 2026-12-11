# Phase 0 — Task 6: Background test matrix

Trạng thái cần test (A–K), đo mỗi lần: **latency** (PC gửi → banner, đo
bằng người nhìn + log timestamp `GET /health` counter `accepted` sau đó),
**process uptime** (`runtime/pid` alive), **missing/duplicate** (so số
accepted counter với số case đã bắn), **RAM/CPU** (`ps -o %M,%C -p <pid>`
hoặc `pidin info`), **battery** (nếu có phép đo tin cậy: `%` trước/sau).

## Ma trận

| # | Trạng thái | Quá trình | Cách đưa vào trạng thái | Kỳ vọng / ghi |
|---|---|---|---|---|
| A | Term49 foreground | chạy | mở Term49 | baseline |
| B | Term49 minimized | ? | back ra home, KHÔNG khóa | PiP/close? |
| C | Q20 khóa 1 phút | ? | khóa, chờ, bắn 1 case | |
| D | Q20 khóa 15 phút | ? | khóa, chờ, bắn | Wi-Fi có ngủ? |
| E | Q20 khóa 60 phút | ? | khóa, chờ, bắn | risk chính |
| F | SSH disconnected | chạy | đóng SSH session, bắn từ PC | nohup phải giữ process |
| G | USB unplugged | chạy | rút cáp, bắn qua Wi-Fi | |
| H | Android locked | chạy | khóa Android, bắn | Android Doze? |
| I | Cả hai khóa | ? | khóa cả 2, bắn từ... (cần app sender đẩy khi khóa — sender chạy background) | risk kép |
| J | Wi-Fi reconnect | chạy | tắt/bật Wi-Fi Q20, chạy `pull` thủ công + đợi push | pull fallback |
| K | Android hotspot | chạy | Q20 join hotspot Android, bắn push từ PC khác hoặc để sender trên máy hotspot | topology mục tiêu |

## Phân biệt nguyên nhân (QUAN TRỌNG — không suy diễn)

Khi một case fail, xếp loại theo evidence, theo thứ tự:

1. **Process chết** — `kill -0 $(cat runtime/pid)` fail hoặc `ps` không
   thấy → nguyên nhân: Term49/HĐH kill. Evidence: pid biến mất.
2. **Wi-Fi mất** — `ifconfig` không có IP hoặc ping Q20 fail từ PC →
   nguyên nhân: Wi-Fi sleep khi khóa. Evidence: network down nhưng
   process alive.
3. **HTTP listener lỗi** — process alive, Wi-Fi OK, nhưng TCP connect
   `:8080` refuse/timeout → nguyên nhân: server thread chết/đóng.
   Evidence: `netstat -an | grep 8080` (nếu có) hoặc curl fail cục bộ
   TRÊN Q20 (`wget -O- http://127.0.0.1:8080/health` qua SSH).
4. **PPS notification bị từ chối** — `/health` counter `pps_errors`
   tăng, hoặc accepted tăng nhưng không banner → nguyên nhân: hệ thống
   từ chối/drop notification. Evidence: counter.

Với mỗi fail: ghi 1 dòng "case, loại nguyên nhân (1–4), evidence". **Không
liên hệ sự cố SSH/USB trước đây** (pktmon) nếu không có evidence tương ứng.

## Lệnh đo nhanh (qua SSH)

```sh
kill -0 $(cat /var/berryrelay/runtime/pid) && echo PROC_ALIVE
ps -o pid,stat,%M,%C -p $(cat /var/berryrelay/runtime/pid)
wget -q -O- http://127.0.0.1:8080/health     # local listener + counters
ifconfig bcm0 | grep -E 'inet|status'         # Wi-Fi state (tên iface có thể khác)
```

Kết quả từng case điền vào STATUS.md §Task 6.
