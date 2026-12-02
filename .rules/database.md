# DB-01 — Schema và toàn vẹn

Scope: model, migration và thao tác dữ liệu. Priority: cao. Status: PROPOSED.

- OBSERVED: SQLAlchemy models tại `backend/app/models.py`, `backend/app/room_models.py`; Alembic tại `backend/alembic/versions/`; cấu hình MySQL/TiDB tại `backend/app/db.py` và `docs/tidb-deployment.md`.
- MUST tạo migration Alembic cho schema thay đổi; kiểm tra FK, unique, nullability, index, transaction và tương thích dữ liệu cũ. MUST NOT dùng `create_all` thay migration production.
- MUST có phê duyệt và kế hoạch backup/khôi phục trước migration phá hủy hoặc thay đổi dữ liệu production; không chạy downgrade tùy tiện. Kiểm thử dialect production khi constraint có khác biệt.
- Kiểm tra: model/migration, dữ liệu hiện hữu và API consumer. NEEDS_CONFIRMATION: retention, timezone và monetary precision chưa có chính sách thống nhất được xác minh. Nguồn: `backend/README.md`, `backend/app/models.py`. Liên quan: api-contract.md.
