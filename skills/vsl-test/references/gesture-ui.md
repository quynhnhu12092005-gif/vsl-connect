# Nhận diện ký hiệu và giao diện

Xem `backend/app/gesture.py`, `backend/app/ml/model.py`, `backend/tests/test_gesture.py`, `frontend/src/hooks/useGestureDetection.ts` và `frontend/src/features/rooms/RoomCaptionSources.tsx`.

| ID | Thao tác với dữ liệu thử | Kỳ vọng |
|---|---|---|
| AI-01 | Dùng `make_sequence()` theo `classifier.seq_len` và `classifier.input_size`. POST `/api/v1/gesture/predict` | 200, có label_id, label_name, confidence và header X-Gesture-Inference-Ms không âm. Chuỗi số 0 chỉ kiểm tra contract |
| AI-02 | Giảm một frame, sai chiều đặc trưng hoặc dùng mẫu NaN như test hiện có | 422, không hiển thị dự đoán mới cho đầu vào bị từ chối |
| AI-03 | Dùng video tổng hợp, tệp sai đuôi và ca vượt MAX_VIDEO_BYTES trên môi trường thử | Trường multipart là `video_file`. Sai đuôi trả 415, quá lớn trả 413. Đối chiếu cả route `/api/v1/gesture/video/predict` và alias `/api/v1/gesture/predict/video` mà hook gọi |
| AI-04 | Thử không có tay, từ chối camera, API phản hồi chậm rồi chuyển trang | UI giải thích trạng thái hoặc cho thử lại. Không hiển thị nhãn cũ như kết quả mới, không còn track hoặc yêu cầu lặp sau khi rời. Kiểm tra khả năng tiếp tục học |
| AI-05 | Ở nguồn phụ đề ký hiệu của phòng, dùng prediction thử với nhãn -1, confidence 0.64 và 0.65, track tắt và track đang phát | Bỏ qua nhãn -1, dưới 0.65 hoặc track không hoạt động. Với nhãn hợp lệ tại 0.65, track live và enabled, kiểm tra tạo phụ đề. Đây là ngưỡng UI của phòng |

Nếu được yêu cầu đo độ chính xác, dùng bộ đánh giá có nhãn đã xác minh, được phép sử dụng, tách khỏi dữ liệu huấn luyện. Báo cỡ mẫu, số dự đoán đúng, số lần từ chối và nhãn hay nhầm. Khi chỉ có đầu vào tổng hợp, giới hạn kết luận ở contract và xử lý trạng thái. Confidence từng lần không đo độ chính xác toàn bộ mô hình.

<a id="trinh-duyet"></a>
## Trình duyệt

Dùng `frontend/src/App.tsx` để xác định trang và hostname, đặc biệt với admin. Vite mặc định dùng cổng 5173 và proxy API tới 127.0.0.1 cổng 8000. Xác nhận máy chủ thử và DB đích trước khi thao tác ghi. Xem `.rules/ui-ux.md` khi kiểm tra giao diện.

| ID | Thao tác | Kỳ vọng |
|---|---|---|
| UI-01 | Kiểm tra màn hình hẹp và rộng, ví dụ 375×812 và 1366×768, xoay ngang khi có video | Tiếng Việt có dấu, nút và thông báo không bị cắt. Video giữ phần tay và mặt trong khung, điều khiển không che cử chỉ |
| UI-02 | Dùng Tab, Shift+Tab, Enter, Space và Escape theo loại điều khiển, thử hộp thoại nếu có | Thứ tự focus hợp lý, thấy focus, điều khiển có nhãn, đóng hộp thoại trả focus đúng vị trí |
| UI-03 | Thử tải chậm, danh sách rỗng, lỗi rồi thử lại, chuyển trang khi đang chờ | Phân biệt trạng thái chờ, rỗng, lỗi. Không gửi trùng thao tác ghi, không để phản hồi cũ thay dữ liệu mới |
| UI-04 | Đổi theme được hỗ trợ, kiểm tra giảm chuyển động, phóng to chữ và tắt âm | Chữ và biểu tượng dễ đọc, phản hồi chính có dấu hiệu trực quan, không phụ thuộc riêng vào âm thanh. Ghi rõ theme và thiết bị thực sự đã thử |

## Đánh giá mô hình

| ID | Thao tác | Kỳ vọng |
|---|---|---|
| AI-06 | Dùng tập độc lập có nhãn chuẩn với nhiều người thực hiện | Báo số mẫu, số nhãn, accuracy, macro F1 và các lần từ chối |
| AI-07 | Tách kết quả theo từng nhãn có mẫu thực | Có precision, recall, F1 và số mẫu cho từng nhãn |
| AI-08 | Xem các ô ngoài đường chéo ma trận nhầm lẫn | Liệt kê cặp nhãn dễ nhầm kèm số lần và tổng mẫu |
| AI-09 | So sánh cùng cử chỉ ở điều kiện sáng tốt và thiếu sáng | Báo tỷ lệ đúng và từ chối của từng nhóm cùng cỡ mẫu |
| AI-10 | So sánh nền đơn sắc và nền nhiều chi tiết | Báo chênh lệch trên các cặp mẫu tương ứng, không suy rộng nếu ít mẫu |
| AI-11 | Thử cùng nhãn với người chưa có trong tập huấn luyện | Ghi kết quả theo nhóm ẩn danh và xác minh không trùng người với tập học |
| AI-12 | Đánh giá riêng mẫu không có bàn tay và ngoài bộ từ | Ghi tỷ lệ từ chối và tỷ lệ nhận nhầm riêng, không tính như mẫu có nhãn trong bộ từ |
| AI-13 | So sánh khoảng cách gần và xa với cùng người và nhãn | Ghi tỷ lệ tay ra khỏi khung và thành công theo khoảng cách |
| AI-14 | So sánh ảnh gốc và phản chiếu từ nguồn được phép | Ghi độ ổn định dự đoán cho ký hiệu được xác nhận có cùng nghĩa khi phản chiếu |
| AI-15 | Kiểm tra tập đánh giá có nhãn ngoài bản đồ hoặc sai số chiều | Trình đánh giá báo dòng lỗi, không xuất điểm từ tập lỗi |

## Khả năng tiếp cận và nghiệm thu

| ID | Thao tác | Kỳ vọng |
|---|---|---|
| UI-05 | Dùng Enter tìm từ rồi xóa lọc ở chiều rộng 375 px | Tìm được bằng bàn phím, không tràn trang theo chiều ngang |
| UI-06 | Thực hiện lại tìm kiếm ở 1366 px | Hành vi tìm kiếm và xóa lọc giống màn hình hẹp |
| UI-07 | Kiểm tra tên truy cập của ô tìm từ, email, nút lưu tiến độ | Công cụ hỗ trợ đọc được tên và công dụng |
| UI-08 | Thử buổi học không phát âm thanh | Nắm được yêu cầu, trạng thái và kết quả bằng tín hiệu trực quan |
| UI-09 | Mời người học đồng ý tham gia tự tìm ký hiệu và hoàn thành bài | Ghi tỷ lệ hoàn tất không trợ giúp, thời gian và bước bị vướng, không định danh |
| UI-10 | Mời người dùng mục tiêu thử phụ đề trong phòng thử | Ghi nhận mức dễ đọc, che khuất tay hoặc mặt và phản hồi cải tiến, không thu video |
