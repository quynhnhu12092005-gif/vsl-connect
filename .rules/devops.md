# OPS-01 — Môi trường và triển khai

Scope: config, build, deployment. Priority: cao. Status: PROPOSED.

- OBSERVED: `compose.yaml` phục vụ môi trường local; `vercel.json`, `docs/vercel-deployment.md` và `docs/tidb-deployment.md` mô tả đường triển khai khác. Không mặc định local Compose là production-ready.
- MUST kiểm tra cấu hình, migration, secret, backup/restore và rollback theo môi trường trước deployment; không xóa volume hoặc dữ liệu nếu chưa được duyệt. Không commit credential.
- SHOULD cập nhật `.env.example` bằng placeholder và docs khi thêm biến; kiểm tra compatibility giữa frontend build, backend và database.
- NEEDS_CONFIRMATION: môi trường production chuẩn, CI và ownership vận hành. Đề xuất sau phê duyệt: CI chạy frontend build/typecheck, test scripts, pytest và contract/migration checks; đánh giá ESLint/formatter, schema validation và architecture tests theo nhu cầu, không tự cài.
- Nguồn: `compose.yaml`, `vercel.json`, `backend/README.md`. Liên quan: security.md, database.md.
