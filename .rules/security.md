# SEC-01 — Security và privacy

Scope: xác thực, quyền, dữ liệu nhạy cảm, tích hợp. Priority: cao nhất. Status: PROPOSED.

- OBSERVED: session cookie và CSRF được xử lý trong `backend/app/auth.py`; Google auth và verification có module riêng; role learner/admin trong `backend/app/models.py`.
- MUST kiểm tra authorization ở server theo resource, giữ CSRF cho cookie-authenticated writes và validation ở backend; MUST NOT bypass bảo vệ để vượt test. Kiểm tra upload/URL đầu vào trước xử lý hoặc truy cập mạng.
- MUST NOT đưa secret vào source, frontend, log hay tài liệu; không log mật khẩu, token hay dữ liệu video cá nhân. Giữ `.env.example` ở dạng placeholder. Bảo vệ session cookie, HTTPS và CORS theo môi trường triển khai.
- SHOULD duy trì rate limit cho luồng nhạy cảm, kiểm tra tác động account enumeration và giới hạn thu thập media; báo giới hạn thực tế thay vì khẳng định an toàn tuyệt đối.
- Kiểm tra: quyền, CSRF, input và lỗi cho luồng sửa. Nguồn: `backend/app/auth.py`, `backend/app/google_auth.py`, `backend/app/verification.py`, `docs/account-security.md`. Liên quan: api-contract.md.
