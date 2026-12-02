# API-01 — Đồng bộ contract

Scope: endpoint, schema, client và thay đổi data liên quan. Priority: cao. Status: PROPOSED.

- OBSERVED: backend dùng Pydantic/FastAPI, nhiều endpoint `/api/v1`; frontend có types viết tay tại `frontend/src/services/adminApi.ts` và `frontend/src/features/rooms/roomApi.ts`. Chưa xác minh có generated types.
- MUST đối chiếu schema/route backend với client và consumer khi thay đổi tên, kiểu, enum, nullability, ID, pagination hoặc lỗi; cập nhật validation, quyền, tests và docs có liên quan. MUST nêu breaking change và phương án tương thích/migration.
- SHOULD dùng OpenAPI của FastAPI làm tham chiếu contract server; không tạo schema song song mới nếu có nguồn phù hợp. NEEDS_CONFIRMATION: chiến lược generated types và contract tests trước khi áp dụng.
- Kiểm tra: request/response và lỗi thực tế hai phía. Nguồn: `backend/app/schemas.py`, `backend/app/main.py`, `frontend/src/services/adminApi.ts`. Liên quan: security.md, database.md. Exception: endpoint health ngoài `/api/v1` giữ contract hiện có.
