# Tài khoản, quản trị, API và dữ liệu

Trong `backend/tests/test_backend.py`, fixture `client` cấp SQLite tạm, chạy Alembic tới head và tạo admin, learner, dữ liệu công khai và bản nháp. Dùng TestClient riêng khi cần so sánh hai phiên. Không chuyển thông tin đăng nhập mẫu sang hệ thống đang chạy. Tham khảo `test_account_security.py`, `test_database_config.py` và `docs/account-security.md` theo phạm vi.

## Ca kiểm thử

| ID | Thao tác trong môi trường thử | Kỳ vọng |
|---|---|---|
| AU-01 | Đăng ký qua luồng xác minh giả lập, thử mã sai, hết hạn, gửi lại và xác minh hợp lệ | Không tạo tài khoản trước khi xác minh. Kiểm tra giới hạn và thời gian chờ bằng fixture thời gian của test hiện có |
| AU-02 | Mở hai phiên của A, đổi mật khẩu, kiểm tra lại phiên cũ và đăng nhập mới | Phiên cũ bị thu hồi. Phiên mới hoạt động với mật khẩu mới |
| AU-03 | Dùng fixture Google và hàm gửi thư giả lập. Thử liên kết email đã có, hủy thay đổi và giả lập lỗi gửi thư | Liên kết hiện tại giữ nguyên cho đến khi đủ xác minh. Không lộ mã bí mật hoặc lỗi nội bộ trong phản hồi |
| AU-04 | Thay ảnh đại diện bằng ảnh thử hợp lệ, tải lại, rồi gửi tệp sai dạng hoặc vượt giới hạn | Ảnh hợp lệ thay được và tồn tại sau tải lại. Dữ liệu lỗi bị từ chối, ảnh cũ không mất. Đối chiếu quyền chủ sở hữu trong test avatar |
| AD-01 | Khách, learner và admin đọc tổng quan quản trị. Admin tạo nội dung có và thiếu CSRF | Khách nhận 401, learner bị từ chối, admin nhận 200. Thiếu CSRF trả 403 và không tạo bản ghi. Ghi hợp lệ kiểm tra lại bằng GET và nhật ký |
| AD-02 | Trên fixture, tạo khóa và bài, thử xóa khóa còn bài. Thử công bố một ký hiệu nháp | Khóa còn bài trả 409 và dữ liệu còn nguyên. Chỉ sau khi công bố mới thấy ký hiệu qua API công khai |
| AD-03 | Dùng fixture upload, kiểm tra tệp sai loại, thiếu cấu hình, lỗi dịch vụ và video hợp lệ | Chỉ chuyển tiếp tệp hợp lệ tới dịch vụ giả lập. Lỗi được hiển thị và không ghi nhận thành công giả |
| DB-01 | Trong test cô lập, so sánh khi có và thiếu cấu hình DB | `/health` vẫn trả 200. Khi thiếu cấu hình, `/health/ready` và API khóa học trả 503 |
| DB-02 | Tạo trùng vị trí bài trong khóa, thử khóa ngoại không tồn tại, rollback và đọc lại | Constraint chặn bản ghi sai. Giao dịch tiếp theo hoạt động. Khi đổi schema, thêm ca nâng từ revision trước với dữ liệu cũ cần giữ |

## Khi thêm test contract hoặc migration

- So sánh route và schema thực tế với `frontend/src/services/adminApi.ts` hoặc client module và màn hình dùng dữ liệu. Kiểm tra tên, kiểu ID, trường tùy chọn/null, enum, phân trang, lỗi và phản hồi 204 không có JSON. Với ghi dữ liệu, thử vai trò đúng, thiếu quyền và thiếu CSRF theo contract route.
- Xác nhận schema, khóa ngoại, unique, index, dữ liệu cũ và thứ tự revision trong `backend/alembic/versions/`. Tìm ví dụ `test_drop_sign_source_keeps_existing_dictionary_entry`. Dùng migration thật trên DB dùng một lần. Không downgrade cơ sở dữ liệu cần giữ.
- Tách kết quả SQLite khỏi MySQL/TiDB. Muốn kết luận về khóa hàng, ghi đồng thời hoặc collation cần DB thử đúng hệ quản trị, được cấp quyền và xác nhận tách biệt. Nếu chưa có, ghi rõ phạm vi còn thiếu.

## Tài khoản và phiên

| ID | Thao tác | Kỳ vọng |
|---|---|---|
| AU-05 | Gửi biểu mẫu đăng ký khi mật khẩu xác nhận khác | Giữ biểu mẫu và báo lỗi, chưa lập tài khoản |
| AU-06 | Đăng nhập bằng learner của fixture | Nhận đúng vai trò và đọc được hồ sơ qua auth/me |
| AU-07 | Đăng nhập sai mật khẩu một lần trên tài khoản thử | Không tạo phiên người dùng |
| AU-08 | Đăng xuất rồi tải lại trang yêu cầu đăng nhập | Không hiển thị dữ liệu tài khoản cũ |
| AU-09 | Cập nhật tên hợp lệ rồi tải lại hồ sơ | Tên mới được lưu và giữ đúng dấu tiếng Việt |
| AU-10 | Cập nhật tên chỉ chứa khoảng trắng | Trả lỗi validation, tên cũ giữ nguyên |
| AU-11 | Xác minh Google với một trong hai mã còn thiếu | Liên kết tài khoản chưa thay đổi |
| AU-12 | Hủy yêu cầu xác minh đang chờ | Yêu cầu cũ không thể dùng để hoàn tất thay đổi |
| AU-13 | Mô phỏng dịch vụ gửi thư thất bại rồi thử lại trên fixture | Thông tin cũ được giữ, giao diện không báo đã hoàn tất |
| AU-14 | Với tài khoản chỉ đăng nhập Google, thử bỏ liên kết trước khi đặt mật khẩu | Không để người dùng mất phương thức đăng nhập cuối cùng |
| AU-15 | Đặt mật khẩu hợp lệ cho tài khoản chỉ có Google rồi bỏ liên kết | Đăng nhập nội bộ được bằng mật khẩu mới |

## Quản trị nội dung

| ID | Thao tác | Kỳ vọng |
|---|---|---|
| AD-04 | Đối chiếu tổng quan trên dữ liệu mẫu với số bản ghi DB | Đếm cả nội dung nháp trong tổng quan quản trị |
| AD-05 | Tạo khóa học có slug riêng và tải lại | Trả 201 và truy xuất được khóa bằng ID |
| AD-06 | Cập nhật tên khóa, so sánh ID và danh sách bài | Tên mới giữ nguyên liên kết bài học |
| AD-07 | Tạo hai bài cùng vị trí trong một khóa thử | Không có hai bản ghi trùng vị trí |
| AD-08 | Tạo bài nháp rồi xuất bản trong khóa công khai | Chỉ sau xuất bản mới thấy bài trên trang học |
| AD-09 | Gỡ bài cuối của khóa rồi xóa khóa thử | Hai thao tác thành công và đọc lại không còn khóa |
| AD-10 | Cập nhật nhãn và vùng của ký hiệu đã công bố | Kết quả lọc phản ánh dữ liệu mới |
| AD-11 | Ẩn ký hiệu đã xuất bản | Không xuất hiện trong danh sách và trang chi tiết công khai |
| AD-12 | Tạo learner từ quản trị rồi đọc lại | Đúng vai trò, không trả mật khẩu hoặc giá trị băm |
| AD-13 | Sửa tên người dùng, bỏ trống mật khẩu tùy chọn | Mật khẩu cũ vẫn dùng được |
| AD-14 | Đổi giao diện mùa đông bằng tài khoản admin trên fixture | Trạng thái chung và revision phản ánh thay đổi |
| AD-15 | Thực hiện tạo, sửa, xóa nội dung thử | Nhật ký có đúng người thực hiện, hành động và đối tượng |

## Cơ sở dữ liệu

| ID | Thao tác | Kỳ vọng |
|---|---|---|
| DB-03 | Cấp đồng thời DATABASE_URL và cấu hình TiDB thử | URL tường minh được ưu tiên |
| DB-04 | Mô phỏng cấu hình TiDB thiếu trường bắt buộc | Báo lỗi cấu hình, không âm thầm dùng DB khác |
| DB-05 | Kiểm tra tạo kết nối với thông tin mẫu có ký tự đặc biệt | Các trường kết nối giữ đúng giá trị, không in thông tin đăng nhập |
| DB-06 | Chạy migration trên SQLite tạm chứa ký hiệu cũ | Sau bỏ cột source, bản ghi từ điển vẫn giữ nguyên |
| DB-07 | Nâng từ revision trước trên MySQL hoặc TiDB dùng một lần | Bảng, index, khóa ngoại và dữ liệu mẫu đúng với model ở head |
| DB-08 | Ghi đồng thời cùng một lượt học trên DB thử đúng hệ quản trị | Chỉ tồn tại một bản ghi cho mỗi cặp người dùng và lượt |
