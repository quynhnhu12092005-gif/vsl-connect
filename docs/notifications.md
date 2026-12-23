# Thông báo trong VSL Connect

Áp dụng migration bổ sung trước khi phát hành backend. Kiểm tra cấu hình kết nối của Docker đang trỏ đến đúng cơ sở dữ liệu đích. Không sao chép bí mật kết nối vào nhật ký.

```powershell
Set-Location D:\VSL\vsl-connect
docker compose build backend
docker compose run --rm --no-deps backend alembic current
docker compose run --rm --no-deps backend alembic upgrade o26g_notifications
docker compose run --rm --no-deps backend alembic current
```

Phiên bản trước là `n26f_friends`. Mốc mới là `o26g_notifications (head)`. Migration tạo hai bảng mới và không tạo thông báo cho sự kiện cũ. Nếu cần hoàn tác ứng dụng, có thể giữ hai bảng để bảo toàn dữ liệu. Downgrade xóa cả cài đặt và lịch sử thông báo.

## Cách sử dụng

- Mở chuông cạnh ảnh đại diện. Số chưa đọc tính trong 50 mục mới nhất đang hiển thị. Chọn một mục để mở hoặc dùng nút đánh dấu tất cả đã đọc.
- Chọn bánh răng trong chuông hoặc mở Tài khoản → Thông báo để bật/tắt từng loại. Tắt một loại sẽ xóa các thông báo tương ứng, không xóa lời mời hoặc tin nhắn.
- Mỗi cuộc trò chuyện giữ thông báo tin nhắn gần nhất, không chứa nội dung tin nhắn. Chặn liên hệ gỡ thông báo giữa hai bên.
- Phòng công khai chỉ thông báo cho bạn bè tại thời điểm tạo. Phòng kết thúc, đã tham gia hoặc đã bị mời ra sẽ ẩn ở lần tải tiếp theo. Phòng đầy và phòng khóa không cho nhấn tham gia. Liên kết đưa tới màn hình chuẩn bị thiết bị.
- Khi tab hiển thị, chuông cập nhật sau mỗi 30 giây, mỗi 10 giây khi mở và khi quay lại tab. Không có thông báo đẩy ngoài trình duyệt.

## API

GET `/api/v1/notifications` trả về `items` cùng `settings` của tài khoản đăng nhập. POST `/api/v1/notifications/read` nhận `ids` từ 1 đến 50 phần tử. PUT `/api/v1/notifications/settings` nhận các trường boolean tùy chọn `room`, `message`, `request`, `accepted`. Hai thao tác ghi yêu cầu CSRF và chỉ áp dụng cho tài khoản hiện tại.
