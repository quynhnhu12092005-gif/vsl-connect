# BE-01 — Backend

Scope: FastAPI và xử lý backend. Priority: cao. Status: PROPOSED.

- MUST dùng router/module domain hiện có, `Db` dependency và Pydantic schema phù hợp; xác thực dữ liệu ở server và dùng SQLAlchemy ORM/parameterized query. MUST NOT trả nội bộ hoặc sensitive fields ngoài contract.
- SHOULD tách logic dùng chung khỏi route khi có nhu cầu; không giả định đã có service layer. Giữ transaction rõ ràng, rollback khi lỗi, cân nhắc concurrency/idempotency cho thao tác có tác dụng phụ.
- MUST xử lý lỗi có status phù hợp; không log credential, token, ảnh/video hoặc dữ liệu cá nhân nhạy cảm. Với xử lý nặng, đo ảnh hưởng event loop trước khi chọn cơ chế thực thi.
- Kiểm tra: test route, validation và lỗi liên quan. Nguồn: `backend/app/main.py`, `backend/app/dependencies.py`, `backend/app/schemas.py`. Liên quan: security.md, database.md.
