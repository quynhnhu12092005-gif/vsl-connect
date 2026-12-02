# UI-01 — UI và khả năng truy cập

Scope: styling, layout và tương tác. Priority: trung bình. Status: PROPOSED.

- MUST tìm và dùng lại `frontend/src/components/ui/`, layout và token trong `frontend/src/themes.css` khi phù hợp; không tạo design system thứ hai hoặc đổi visual identity ngoài yêu cầu.
- MUST hỗ trợ nhãn, bàn phím, focus hiển thị, trạng thái lỗi/loading/empty phù hợp và responsive; kiểm tra theme sáng/tối và reduced motion khi thay đổi tác động đến chúng.
- SHOULD giữ nội dung hiển thị tiếng Việt có dấu và không che bàn tay/khuôn mặt trong video ký hiệu. Camera/microphone chỉ bật theo hành động người dùng và phải được cleanup.
- Kiểm tra: viewport liên quan, tương tác bàn phím và theme. Nguồn: `frontend/src/themes.css`, `frontend/src/components/ui/`, `README.md`. Liên quan: frontend.md. Exception: artwork đặc thù có thể dùng màu riêng có lý do.
