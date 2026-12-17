# Phòng gọi, bạn bè và tin nhắn

Đối chiếu `docs/call-rooms.md`, `frontend/src/features/rooms/roomApi.ts`, `RoomCall.ts`, `backend/tests/test_rooms.py` và `test_friends.py`. Dùng hai phiên độc lập A (chủ phòng) và B (người tham gia) trong môi trường thử. Chỉ dùng tài khoản thử có quyền tương tác với nhau. Đợi lượt đồng bộ hoặc điều kiện hiển thị có giới hạn thời gian, tránh kết luận ngay khi nhấn nút.

| ID | Tình huống và thao tác | Kỳ vọng |
|---|---|---|
| RM-01 | A tạo phòng riêng. B mở danh sách, link hoặc QR, gửi yêu cầu, hủy rồi gửi lại | Phòng không xuất hiện công khai. Yêu cầu chờ trả 202, chưa cho đồng bộ. Yêu cầu đã hủy không duyệt được. Sau duyệt, B tự chọn vào phòng |
| RM-02 | Tạo lại với cùng client_id, vào lại cùng phiên, thử tab khác và người thứ bảy bằng fixture | Không nhân đôi phòng hoặc thành viên. Cùng tài khoản ở tab khác và người thứ bảy nhận 409 |
| RM-03 | Lần lượt chọn cả bốn tổ hợp camera và micro. Từ chối một thiết bị, sau đó tắt và rời phòng | Ban đầu cả hai tắt. Chỉ yêu cầu thiết bị đã chọn. Khi một quyền bị từ chối, thiết bị còn lại vẫn hoạt động nếu được cấp quyền. Track dừng khi tắt hoặc rời |
| RM-04 | A khóa phòng, mở lại, khóa micro B rồi cho phép bật. Thử B điều hành phòng. A mời B ra | Người mới không vào khi khóa. B không có quyền điều hành. Mở khóa micro không tự bật mic người khác. B bị mời ra không vào lại cùng phòng |
| RM-05 | A rời trước, B ở lại rồi rời. Dùng test hết hạn cho phiên mất mạng | Quyền chủ phòng chuyển đi đúng. Sau khi người cuối rời, mã cũ không còn dùng được. Kiểm tra dọn thành viên và tín hiệu, không rò tín hiệu giữa hai phòng |
| FR-01 | A mời B trước khi B vào phòng rồi mời hai lần sau khi cả hai tham gia. Thử nhắn tin trước khi chấp nhận | Chỉ mời được người cùng phòng. B thấy một lời mời. A không tự chấp nhận lời đã gửi. Nhắn khi chưa là bạn trả 403 |
| FR-02 | Thử riêng hai nhánh A hủy và B từ chối. Thử mời lại ngay sau từ chối trong fixture | Lời mời biến mất. Nhánh từ chối áp dụng khoảng chờ, API trả 429 khi mời lại ngay |
| FR-03 | B chấp nhận, hai bên gửi chữ, chuỗi trắng, lời mời ôn tập. Đọc lại với tham số after | Tin chữ trả 201, chuỗi trắng trả 422. Tin ôn tập dẫn đến `/on-tap`. Đúng người gửi và thứ tự, không lặp tin cũ |
| FR-04 | A chặn B rồi bỏ chặn. Kiểm tra lại danh sách, đọc và gửi tin hai phía | Chặn xóa quan hệ và ngăn truy cập cuộc trò chuyện. Bỏ chặn không tự kết bạn lại và không tự mở quyền đọc |

## Xác minh trên thiết bị

`test:rooms` mô phỏng thiết bị. Pytest kiểm tra API và cấp cấu hình ICE trong môi trường thử. Để kết luận về cuộc gọi thực, dùng hai thiết bị được phép, thử Wi-Fi ↔ mạng di động, xem video hai chiều, giơ tay, mất mạng rồi kết nối lại, tắt media và rời phòng. Xác minh TURN bằng candidate pair đang dùng có loại `relay` theo tài liệu phòng gọi. Nếu chỉ kết nối trực tiếp, ghi TURN chưa xác minh. Chỉ ghi trạng thái, loại kết nối và thời gian. Không lưu SDP, địa chỉ mạng, credential, mã phòng, tin nhắn hay hình người tham gia.

## Gọi video và phụ đề

| ID | Thao tác | Kỳ vọng |
|---|---|---|
| RM-06 | Mở đường dẫn phòng cũ /giao-tiep/phong/{code} | Chuyển tới đúng phòng theo mã |
| RM-07 | Quét QR cho phòng riêng bằng thiết bị được phép | Mở đúng link và vẫn cần chủ phòng duyệt |
| RM-08 | Từ chối B ở phòng chờ và quan sát tab thứ hai của B | Quyết định áp dụng cho tài khoản B |
| RM-09 | A và B tham gia, B bật giơ tay rồi hạ tay | A thấy trạng thái thay đổi sau đồng bộ |
| RM-10 | Ghim video đang phát rồi mở toàn màn hình | Đúng video đã chọn và có thể thoát về phòng |
| RM-11 | Thử Picture-in-Picture trên trình duyệt hỗ trợ | Ưu tiên video được ghim và đóng được cửa sổ nổi |
| RM-12 | B tạm mất mạng rồi kết nối lại | Sau đồng bộ không nhân đôi thành viên, hiển thị hướng dẫn nếu phiên đã hết hạn |
| RM-13 | Tắt và bật lại camera khi đang gọi | Track cũ kết thúc, chỉ phát camera khi đã chọn bật |
| RM-14 | Giả lập camera không hỗ trợ ràng buộc ưu tiên | Thử lại với cấu hình thiết bị mặc định |
| RM-15 | Gửi phụ đề thử chứa dấu tiếng Việt và nhiều khoảng trắng | Giữ dấu và chuẩn hóa khoảng trắng |
| RM-16 | Đọc tin phụ đề trống hoặc có nguồn không hỗ trợ | Bỏ qua an toàn và vẫn đọc được tin hợp lệ kế tiếp |
| RM-17 | Tạo phụ đề 241 ký tự, sau đó nhận tin vượt 1600 ký tự | Giới hạn hiển thị 240 và bỏ qua tin nhận quá dài |
| RM-18 | Gọi giữa hai thiết bị khác mạng có cấu hình TURN thử | Quan sát truyền hình hai chiều, ghi riêng loại candidate được dùng và kết quả rời phòng |

## Quan hệ bạn bè

| ID | Thao tác | Kỳ vọng |
|---|---|---|
| FR-05 | Chuyển giữa danh sách lời mời đến và đã gửi ở hai phiên | Mỗi bên thấy đúng hướng lời mời |
| FR-06 | Người nhận chấp nhận rồi tải lại trang bạn bè | Quan hệ hiển thị hai chiều sau tải lại |
| FR-07 | Gửi tin có dấu và kiểm tra ở máy nhận | Văn bản đúng dấu, trạng thái người gửi đảo chiều giữa hai bên |
| FR-08 | Mở lời mời ôn tập từ cuộc trò chuyện | Đến trang ôn tập của ứng dụng |
| FR-09 | Bỏ chặn và gặp lại trong phòng thử | Không tự phục hồi quan hệ cũ, có thể gửi lời mời mới khi đủ điều kiện |
| FR-10 | Chặn liên hệ khi cả hai còn trong phòng | Quyền trò chuyện thay đổi độc lập với quyền điều hành phòng |
