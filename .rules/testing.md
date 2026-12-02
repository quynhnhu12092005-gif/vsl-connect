# TEST-01 — Kiểm thử

Scope: tests và verification. Priority: cao. Status: PROPOSED.

- MUST chọn kiểm tra theo rủi ro và hành vi thay đổi; test contract/quyền/migration khi liên quan. MUST báo chính xác kết quả và lý do nếu không chạy được; không vô hiệu test để vượt kiểm tra.
- OBSERVED: frontend có `npm run build`, `npm run test:review`, `npm run test:rooms` trong `frontend/package.json`; backend dùng pytest tại `backend/tests/`, dev dependencies trong `backend/requirements-dev.txt`. Backend README lưu ý SQLite tests không thay thế MySQL verification.
- SHOULD kiểm tra UI responsive và keyboard khi thay đổi giao diện. Kiểm tra integration thực tế cho WebRTC/TURN theo `docs/call-rooms.md` khi sửa luồng gọi.
- Nguồn: `frontend/package.json`, `backend/README.md`, `backend/tests/`. Liên quan: api-contract.md, database.md. Exception: công cụ chưa cài phải báo giới hạn, không tự cài nếu không được phép.
