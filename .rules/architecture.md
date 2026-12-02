# ARCH-01 — Kiến trúc và ranh giới

Scope: thay đổi kiến trúc/module. Priority: cao. Status: OBSERVED + PROPOSED.

- OBSERVED: `frontend/src/App.tsx` định tuyến; `components/`, `features/`, `pages/`, `hooks/`, `services/` phân chia theo chức năng. `backend/app/main.py` đăng ký routers; `models.py`, `schemas.py` và các module router cùng cấp. Không có service/repository layer thống nhất; không tạo layer giả để khớp sơ đồ.
- MUST khảo sát nơi logic đang được dùng, tái sử dụng và giữ dependency theo hướng UI → client → API → persistence; SHOULD tách logic mới khi có nhiều consumer hoặc dễ kiểm thử hơn.
- MUST NOT đổi stack, chuyển module diện rộng hoặc thêm hạ tầng khi chưa được duyệt. Phân biệt current implementation với target được phê duyệt.
- Kiểm tra: search consumer và route; đánh giá tương thích. Nguồn: `frontend/src/App.tsx`, `backend/app/main.py`, `rules.md`. Liên quan: api-contract.md. Exception: module hiện hữu có thể chứa nhiều trách nhiệm; không nhân rộng chỉ vì đã tồn tại.
