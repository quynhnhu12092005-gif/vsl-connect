# BIZ-01 — Domain VSL

Scope: nghiệp vụ học, nhận diện và phòng gọi. Priority: cao. Status: OBSERVED + PROPOSED.

- MUST xác minh invariant bằng source/test trước khi thay đổi; không tự phát minh chính sách hay nội dung VSL. Không mô tả classifier từ vựng giới hạn là dịch toàn bộ VSL; không giả confidence hoặc coi confidence là điểm chính xác khách quan.
- OBSERVED: `backend/app/models.py` ràng buộc thứ tự bài/ký hiệu và role; `backend/app/room_models.py` giới hạn trùng participant theo phòng/user. `docs/call-rooms.md` mô tả giới hạn và consent phòng gọi: kiểm tra code hiện tại trước khi thay đổi.
- SHOULD giữ học tập hữu ích khi AI không khả dụng; không mặc định một từ tiếng Việt tương ứng duy nhất một ký hiệu. MUST NOT tự động lưu video/thông tin cuộc gọi ngoài phạm vi được cho phép.
- Kiểm tra: state transition, quyền và constraint trong module liên quan. NEEDS_CONFIRMATION: chính sách nghiệp vụ chưa được source/tài liệu chính thức xác nhận. Nguồn: `README.md`, `backend/app/models.py`, `docs/call-rooms.md`. Liên quan: security.md.
