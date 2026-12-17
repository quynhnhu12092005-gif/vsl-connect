# Bảo mật và hiệu năng

Các ca là tiêu chí kiểm tra có chọn lọc. Chỉ thao tác trên fixture, dữ liệu tổng hợp hoặc môi trường thử đã được phép. Không dùng tài khoản thật. Không sao chép nội dung cookie, mã xác minh, thông tin nhận diện, tọa độ bàn tay, dữ liệu cuộc gọi hoặc cấu hình kết nối vào báo cáo. Ghi phát hiện dưới dạng quyền, thao tác, trạng thái và tác động.

## Bảo mật

`security` chạy các tệp pytest liên quan, gồm cả test nghiệp vụ trong các tệp đó. Đọc `.rules/security.md`, `backend/tests/test_account_security.py`, `test_regression.py` và test module tương ứng. Phân biệt kiểm thử hành vi với việc rà soát mã, cấu hình và quy trình. Không suy ra kết luận chứng nhận an toàn từ số ca đạt.

| ID | Thao tác | Kỳ vọng |
|---|---|---|
| SE-01 | Mở API quản trị bằng phiên khách, learner rồi admin của fixture | Trả lần lượt 401, 403, 200 khi xem tổng quan |
| SE-02 | Dùng hai phiên hợp lệ của cùng learner, gửi yêu cầu lưu bằng CSRF của phiên còn lại | Trả 403, không có bản ghi mới. Phiên với CSRF tương ứng lưu thành công |
| SE-03 | Bật cấu hình cookie bảo mật trong test HTTPS, đăng nhập rồi đăng xuất | Cookie phiên có Secure, HttpOnly, SameSite=Lax. Sau đăng xuất trình duyệt thử không còn phiên |
| SE-04 | Hai phiên đăng nhập, đổi mật khẩu từ một phiên | Phiên cũ không đọc được tài nguyên yêu cầu đăng nhập |
| SE-05 | Kiểm tra phản hồi đăng nhập và hồ sơ theo schema hiện tại | Không có giá trị băm mật khẩu hoặc trường bí mật nội bộ |
| SE-06 | Kiểm tra header phản hồi tiến độ và lịch sử ôn tập | Cả hai đều có private và no-store |
| SE-07 | A và B sử dụng cùng mã lượt ôn tập trong hai tài khoản | Kết quả riêng từng chủ sở hữu, không ghi đè chéo |
| SE-08 | Dùng test xác minh tài khoản với mã hết hạn và mã đã hủy | Từ chối thao tác, dữ liệu cũ giữ nguyên |
| SE-09 | Kiểm tra fixture giới hạn gửi lại mã và thời gian chờ | Có phản hồi chờ, khôi phục đúng sau khoảng thời gian thử |
| SE-10 | Dùng test Google sẵn có cho state, nonce và email đã xác minh | Chỉ hoàn tất phiên khi đủ điều kiện |
| SE-11 | Giả lập mất cấu hình gửi thư hoặc lỗi SMTP | Không hoàn tất liên kết, lỗi công khai không lộ thông tin dịch vụ |
| SE-12 | Kiểm tra cho phép upload theo vai trò và CSRF trên fixture | Khách và người không có quyền bị từ chối trước khi chuyển tệp ra dịch vụ |
| SE-13 | Kiểm tra cả hai route nhận diện video với file tổng hợp nhỏ | Sai đuôi trả 415, vượt ngưỡng dung lượng thử trả 413 |
| SE-14 | Thử xem ảnh riêng bằng hai tài khoản thử | Chỉ chủ sở hữu truy cập được tài nguyên riêng theo contract |
| SE-15 | Kiểm tra quyền đồng bộ phòng khi người tham gia còn chờ | Chưa nhận tín hiệu phòng trước khi duyệt |
| SE-16 | Theo dõi kết quả cấp cấu hình ICE bằng mock nhà cung cấp | Chỉ trả thông tin tạm cần cho client, bí mật nhà cung cấp ở server |
| SE-17 | Kiểm tra quyền đọc và ghi hội thoại sau chặn và bỏ chặn | Cả hai vẫn phải có quan hệ bạn bè hợp lệ để truy cập |
| SE-18 | Rà soát đường đi từ ô tìm từ tới SQLAlchemy. Thử ký tự đại diện như văn bản thông thường | Dữ liệu được truyền dưới dạng tham số, áp dụng đúng bộ lọc, không lộ bản nháp |
| SE-19 | Rà soát hiển thị chuỗi văn bản có dấu, dấu ngoặc nhọn và ký hiệu toán học trong tin nhắn thử | React hiển thị nguyên văn, không diễn giải dữ liệu người dùng thành HTML |
| SE-20 | Đối chiếu manifest, lockfile và kết quả rà soát dependency được phê duyệt nếu có | Ghi phiên bản, cảnh báo, phạm vi ảnh hưởng và hướng xử lý. Thiếu dữ liệu rà soát thì ghi chưa xác minh |

## Hiệu năng

Đọc `.rules/performance.md`. Trình chạy `performance` chỉ đo PF-01 đến PF-04 bằng FastAPI TestClient, không cần chạy dịch vụ mạng. Cùng máy, cùng dữ liệu, mỗi route một lượt làm nóng và 30 lượt đo tuần tự. Phân vị theo thứ hạng làm tròn lên. Báo lỗi nếu trạng thái HTTP sai. Chưa có ngưỡng độ trễ được thống nhất nên số liệu là mốc so sánh. Để so sánh sau sửa, ghi thêm phiên bản thư viện, tải máy và điều kiện chạy.

| ID | Thao tác | Kỳ vọng |
|---|---|---|
| PF-01 | Đo GET /health | Tất cả trả 200, ghi p50, p95 và cao nhất bằng ms |
| PF-02 | Đo GET /health/ready với SQLite | Tất cả trả 200, tách thời gian có kiểm tra DB |
| PF-03 | Đo GET /api/v1/courses với fixture | Tất cả trả 200 và có thống kê riêng cho khóa học |
| PF-04 | Đo GET /api/v1/signs?q=Xin với fixture | Tất cả trả 200 và có thống kê riêng cho bộ lọc |
| PF-05 | Đo pipeline camera trên tập nhãn độc lập bằng chế độ ai | Ghi p95 xử lý chuỗi, số mẫu và phần cứng. Tách khỏi độ trễ thu hình và mạng |
| PF-06 | Đo thời gian mở trang từ điển và phát video đầu trên thiết bị thử | Tách lần đầu và khi có cache. Ghi cấu hình thiết bị, mạng, kích thước video, số lần và phân vị |
| PF-07 | So sánh cuộc gọi có 2 và 6 tài khoản thử đã đồng ý | Ghi thời gian vào phòng, chất lượng hình và tài nguyên trước, trong và sau khi rời. Dừng nếu thiết bị quá tải |

## Chấm điểm AI

Dùng `ai --dataset <đường-dẫn.jsonl>` với tập được phép dùng, lưu ngoài Git. Mỗi dòng JSON gồm `expected` là ID nhãn trong `classifier.labels` và `sequence` là ma trận số hữu hạn kích thước `classifier.seq_len × classifier.input_size` theo đúng thứ tự landmark của camera trước pipeline. Không tự suy ra nhãn từ kết quả dự đoán. Loại trừ mẫu huấn luyện và mẫu không có nhãn chuẩn trước khi tính điểm. Ghi nguồn, phiên bản mô hình, điều kiện và cách chia tập trong báo cáo nghiên cứu riêng.

`evaluate.py` gọi `process_camera_sequence` tại máy. Nhãn dự đoán -1 là từ chối, tính sai với mẫu có nhãn hợp lệ. Macro F1 lấy trung bình các lớp có mẫu thực, precision bằng 0 nếu không dự đoán lần nào cho lớp đó. JSON lưu ma trận thưa theo ID thật rồi ID dự đoán, ô thiếu có giá trị 0. Tỷ lệ từ chối ngoài bộ từ cần khảo sát riêng. Mã thoát thành công chỉ xác nhận đo được, không tự kết luận mô hình đạt chất lượng.
