# Phase 0 — Task 4: Push test + cài Android sender

## A. Test từ PC (mạng LAN riêng — dữ liệu giả thôi)

1. Nối Q20 vào mạng LAN (hoặc Android hotspot). Xác định IP Q20:
   `Settings → About → Network`, hoặc từ SSH: `ifconfig`
2. Trên Q20: `py scripts/brr.py deploy` → `start` (từ PC qua USB SSH)
3. Trên PC: `py receiver/test_push.py <q20-ip> <token>`

Script bắn 8 case: English / tiếng Việt / duplicate / update / malformed
JSON / invalid token / oversized / hostile fields. HTTP-level expectations
được assert trong script.

## B. Xác minh bằng mắt trên Q20 (bắt buộc, không tin HTTP 200)

| Case | Banner hiện? | Nội dung đúng (tiếng Việt không lỗi font)? | Ghi chú |
|---|---|---|---|
| english | ☐ | ☐ | |
| vietnamese-utf8 | ☐ | ☐ | |
| dup-2nd | không hiện banner mới (collapse) | ☐ | |
| update-v2 | banner MỚI với content v2 (không bị nuốt) | ☐ | |
| hostile-fields | banner bình thường, không hành vi lạ | ☐ | |

Malformed/invalid-token/oversized: không banner, chỉ HTTP error — đúng.

## C. Cài Android sender

App: https://github.com/cobanov/notification-relay-webhook (không fork,
không sửa). Chỉ test bằng app KHÔNG nhạy cảm (vd: đồng hồ, nhắc việc,
Battery).

Webhook config trong app:

- URL: `http://<q20-ip>:8080/notify`
- Custom header: `Authorization: Bearer <token>` (token trong
  `local/berryrelay-config.json` — không commit)
- Content-Type mặc định JSON của app

Sender test plan:

1. Bật webhook, gửi 1 notification test từ app nguồn không nhạy cảm
2. Xác minh banner trên Q20 (màn bật + khóa)
3. Tắt Wi-Fi Q20 30s → bật lại → gửi → xác minh retry của sender
   (sender có queue + retry 3 lần backoff)
4. Ghi latency cảm nhận (gửi → banner) vào STATUS.md

## D. Lưu ý bảo mật Phase 0

Plain HTTP chỉ dùng dữ liệu giả trên mạng riêng. Trước khi dùng
Messenger/Zalo/ngân hàng: xem Task 8 trong STATUS.md (HTTPS + filter +
không OTP).
