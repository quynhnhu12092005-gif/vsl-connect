# Học, từ điển và ôn tập

Xem `backend/tests/test_backend.py` (tìm `public_content`, `account_owned_saves`), `backend/app/learning.py`, `frontend/src/features/learning/Progress.tsx` và `frontend/src/features/review/`. Dùng khách và hai tài khoản thử A, B trong các phiên riêng. Với dữ liệu thử, chọn một khóa đã xuất bản, một bản nháp và bài thuộc từng loại.

| ID | Thao tác | Kỳ vọng quan sát được |
|---|---|---|
| LE-01 | Khách mở `/lo-trinh-hoc-tap`, chọn khóa rồi mở bài. Đọc cả slug nháp qua API công khai | Khách học được nội dung công khai. Danh sách loại bản nháp, API lấy khóa nháp và bài của khóa nháp trả 404 |
| LE-02 | Tìm “lỗi” trong `/tu-dien-ky-hieu`, lọc vùng, đổi trang rồi xóa lọc. Với fixture mặc định, thử riêng `q=lỗi` và `region=Bắc` | Có “Xin lỗi” ở truy vấn đầu, “Xin chào” ở truy vấn sau. Không lẫn ký hiệu chưa duyệt. API signs trả 422 khi limit 101 hoặc offset âm |
| LE-03 | Khách đánh dấu hoàn thành, sau đó A thử thiếu CSRF, thử bài nháp và gửi hai lần cùng bài hợp lệ | API ghi lần lượt trả 401, 403, 404 và hai lần 204. Đọc lại tiến độ chỉ có một ID. B không thấy tiến độ A |
| RV-01 | Lọc chủ đề trên bộ có nhãn trùng khác hoa thường, Unicode NFC/NFD, thiếu video, nhãn trắng và dữ liệu ở trang sau | Chỉ nhãn hợp lệ, khác nhau được dùng. Đáp án đúng xuất hiện một lần. UI báo thiếu dữ liệu khi bộ hợp lệ không đủ cho chế độ đã chọn |
| RV-02 | Trong Khối hộp, thử vượt biên, ô đã chiếm, hoàn tất hàng và cột giao nhau, hết nước đi | Nước sai giữ nguyên bàn. Hàng và cột xóa đồng thời. Hết nước khi mọi khối còn lại đều không đặt được |
| RV-03 | Ghép thẻ đúng rồi sai. Trong Blast thử video lỗi, chuyển tab giữa lượt, tiếp tục và để hết giờ ở chế độ có giới hạn | Không có điểm âm. Video lỗi không mở đáp án. Tạm dừng không trừ thời gian. Hết giờ chỉ tính một lần cho câu hiện tại |
| RV-04 | Khách hoàn tất lượt, chọn đăng nhập để lưu. Đăng nhập A, xác nhận lưu, tải lại lịch sử rồi đổi sang B | Kiểm tra lượt chờ trong luồng `ReviewResultSave.tsx`. Chỉ báo đã lưu khi API thành công. Lịch sử B không có kết quả A |
| RV-05 | Với A, PUT cùng UUID lượt hai lần với hai điểm hợp lệ khác nhau, rồi gửi điểm âm với UUID mới | Hai lần đầu trả 204 và chỉ giữ kết quả đầu. Điểm âm trả 422. Khi có hơn 10 lượt, GET trả tối đa 10 lượt mới nhất |

Đối chiếu `docs/review-games.md` với source. Phần nói kết quả chỉ ở trong phiên đã cũ so với API `/api/v1/learning/review-results`. Bộ Node chỉ kiểm tra logic trò chơi. Cần thử trình duyệt riêng để xác nhận điều khiển, video, chuyển tab và bước lưu sau đăng nhập.

## Lộ trình và tiến độ

| ID | Thao tác | Kỳ vọng |
|---|---|---|
| LE-04 | Lọc khóa theo tên có dấu rồi xóa chuỗi | Khôi phục các khóa của trang hiện tại |
| LE-05 | Kết hợp mức độ có sẵn với tên khóa không phù hợp | Hiện trạng thái không tìm thấy, vẫn đổi bộ lọc được |
| LE-06 | Từ lộ trình mở khóa public bằng bàn phím | URL đúng slug và hiện bài đã xuất bản |
| LE-07 | Mở khóa đã xuất bản chưa có bài | Trang báo trống, liên kết về lộ trình hoạt động |
| LE-08 | Từ bài học nhấn đăng nhập để lưu, đăng nhập thành công | Quay lại đúng khóa và bài đã chọn |
| LE-09 | Đánh dấu hoàn thành rồi tải lại khóa | Trạng thái đã hoàn thành vẫn còn và tổng tiến độ tăng một lần |
| LE-10 | Giả lập lỗi ghi trong môi trường thử rồi thử lại | Có thông báo lỗi, lần thử thành công mới đổi trạng thái |
| LE-11 | Ẩn khóa chứa bài đã hoàn thành trong DB thử | API tiến độ chỉ tính bài đang công khai |
| LE-12 | Tạo nhiều bài có vị trí khác nhau và phân trang | Các bài theo thứ tự vị trí, không lặp giữa hai trang liên tiếp |

## Từ điển

| ID | Thao tác | Kỳ vọng |
|---|---|---|
| DI-01 | Mở từ điển với fixture chuẩn | Thấy Xin chào và Xin lỗi, không có Chưa duyệt |
| DI-02 | Nhập lỗi rồi nhấn Enter | Chỉ còn Xin lỗi trên dữ liệu mẫu |
| DI-03 | Tìm cụm từ không có, sau đó xóa tìm kiếm | Hiện trạng thái trống rồi khôi phục đủ hai kết quả |
| DI-04 | Nhập khoảng trắng trước và sau từ khóa | Kết quả giống truy vấn đã cắt khoảng trắng |
| DI-05 | Gọi API với q dài 200 rồi 201 ký tự | Lần đầu trả 200, lần sau trả 422 |
| DI-06 | Gọi API với dấu phần trăm hoặc gạch dưới trên fixture | Không khớp toàn bộ danh sách khi không có nhãn chứa ký tự đó |
| DI-07 | Tải trang có ký hiệu thiếu đường dẫn video | Nhãn vẫn hiển thị, không tạo video rỗng |
| DI-08 | Dùng API kết hợp q=Xin và region=Nam với fixture | Chỉ trả ký hiệu Xin lỗi |

## Ôn tập

| ID | Thao tác | Kỳ vọng |
|---|---|---|
| RV-06 | Chọn chế độ với kho chỉ có hai nhãn khác nhau có video | Kiểm tra Ghép thẻ hoạt động và chế độ cần bốn nhãn báo thiếu |
| RV-07 | Tạo lựa chọn nhiều lần từ cùng một bộ thẻ | Không sửa thứ tự hay nội dung bộ gốc |
| RV-08 | Đặt khối hợp lệ bằng bàn phím rồi chọn lại ô đã chiếm | Không ghi điểm lần hai cho vị trí đã chiếm |
| RV-09 | Tạm dừng khi video đang phát và tiếp tục | Video và đồng hồ dừng trong lúc tạm nghỉ |
| RV-10 | Chuyển tab giữa một câu Blast rồi trở lại | Lượt tạm dừng, người chơi kiểm soát việc tiếp tục |
| RV-11 | Gửi lượt với mode ngoài danh sách hợp lệ | API trả 422, lịch sử không thay đổi |
| RV-12 | Hai tài khoản lưu cùng mã lượt với điểm khác nhau | Mỗi tài khoản đọc lại đúng điểm riêng |
