# Phase 0 — Task 1: PPS smoke test (chạy trên Q20)

Mục tiêu: xác minh quyền ghi `/pps/services/notify/control` từ 2 ngữ cảnh
(SSH root, Term49) và xác minh notification thật xuất hiện — **không kết
luận tất cả hoạt động chỉ vì write PPS thành công**.

Yêu cầu cài đặt: Term49 **all permissions enabled** (PingBerry README).
Không mở rộng quyền filesystem; chỉ dùng file PPS có sẵn.

## Bước 1 — kiểm tra quyền PPS (đọc/ghi access, không ghi gì)

Từ SSH root (qua USB, toolkit ssh_config) hoặc từ Term49:

```sh
# read test
head -c 200 /pps/services/notify/control && echo READ_OK

# write-access test KHÔNG ghi message (open+close only)
python3 - <<'EOF'
import os
try:
    fd = os.open("/pps/services/notify/control", os.O_WRONLY | os.O_APPEND)
    os.close(fd); print("WRITE_ACCESS_OK")
except OSError as e:
    print("DENIED:", e)
EOF
```

(Trong Term49 dùng python bundle PingBerry: `export PYTHONHOME=<bundle>; <bundle>/python3`.)

Ghi kết quả cả 2 ngữ cảnh vào bảng cuối file này.

## Bước 2 — gửi DUY NHẤT một notification thử

```sh
python3 notify.py "BerryRelay" "Native notification test"
```

(`notify.py` dùng `json.dumps(..., ensure_ascii=False)` — serialization an
toàn; append `O_APPEND` — không truncate; không sửa thuộc tính service;
không đụng file PPS khác.)

## Bước 3 — xác minh bằng mắt trên Q20, từng mục

| # | Mục tiêu | Cách kiểm | Kết quả |
|---|---|---|---|
| 1 | Notification Center | Mở Notification Center (quét từ đỉnh màn hình): có mục "BerryRelay"? | ☐ |
| 2 | Banner | Gửi lần nữa khi màn hình bật: banner hiện? | ☐ |
| 3 | LED | Có LED màu không? Màu gì? (PPS message không set sound/led — có thể không có LED) | ☐ |
| 4 | Sound/vibration | Có rung/kêu không? | ☐ |
| 5 | Lock screen | Khóa màn hình, gửi mới: banner hiện trên khóa? Có preview nội dung? | ☐ |
| 6 | Click behavior | Chạm vào notification: có mở gì không (Phase 0 không có target — kỳ vọng: chỉ dismiss/mở center)? | ☐ |
| 7 | Duplicate collapse | Gửi 2 lần cùng nội dung: notification bị thay thế (không nhân đôi)? | ☐ |

## Kết quả (điền khi chạy)

| Ngữ cảnh | READ | WRITE_ACCESS | Notification hiện |
|---|---|---|---|
| SSH root (USB) | ☐ | ☐ | ☐ |
| Term49 | ☐ | ☐ | ☐ |

Lưu ý nguyên nhân: nếu WRITE_ACCESS bị DENIED ở một ngữ cảnh mà ngữ cảnh
kia OK → ghi nhận chính xác errno/message, **không suy diễn nguyên nhân**,
không đổi quyền toàn hệ thống.
