# VSL Connect — hướng dẫn agent

VSL Connect là ứng dụng học và giao tiếp VSL: `frontend/` (React/TypeScript/Vite), `backend/` (FastAPI/SQLAlchemy/Alembic), `docs/` và `compose.yaml`. Source và manifests là bằng chứng về trạng thái hiện tại; README có cả kế hoạch.

## Routing bắt buộc

Trước khi sửa source, xác định phạm vi và đọc các file trực tiếp liên quan trong `.rules/`; chỉ mở rộng khi phát hiện dependency hoặc tác động liên module. Không đọc toàn bộ `.rules/` hay repository mỗi task; không đọc lại nội dung còn đầy đủ trong context trừ khi file thay đổi. Dùng targeted search trước khi tạo component, service, schema hoặc logic mới. `RULE_INDEX.md` là chỉ mục bổ sung khi task chưa rõ phạm vi.

| Phạm vi | Đọc `.rules/` |
|---|---|
| UI styling | `ui-ux.md` |
| Frontend logic | `frontend.md` |
| Backend logic | `backend.md` |
| API | `api-contract.md` và rules module bị ảnh hưởng |
| Database | `database.md` |
| Authentication/authorization | `security.md` |
| Business logic | `business.md` |
| Architecture | `architecture.md` |
| Testing | `testing.md` |
| Performance | `performance.md` |
| Deployment | `devops.md` |

## Workflow

- SIMPLE: đọc rules và code liên quan, sửa và kiểm tra tương xứng. STANDARD: thêm phân tích dependency và test phù hợp. COMPLEX: phân tích ảnh hưởng, lập plan và kiểm tra liên module. HIGH_RISK: xin phê duyệt trước khi thực hiện nếu chưa được cấp, đặc biệt destructive migration, xóa dữ liệu, breaking change, đổi kiến trúc hoặc dependency mới.
- MUST giữ thay đổi của người dùng, không sửa ngoài scope, không giả kết quả, không đưa secret hoặc mock vào production. MUST NOT bỏ qua validation, authorization hoặc test để che lỗi.
- Khi hợp đồng/data đổi, kiểm tra tác động đến model, migration, API, client, UI, quyền và test; nêu breaking change và phương án migration.
- Xác minh theo phạm vi: `cd frontend && npm run build`; `npm run test:review`, `npm run test:rooms` khi liên quan; `cd backend && python -m pytest -q` khi môi trường có dev dependencies. Chỉ báo kết quả thực sự chạy; nêu blocker và rủi ro.
- Hoàn tất khi đáp ứng yêu cầu, bảo toàn contract và dữ liệu, cập nhật tài liệu cần thiết và đã kiểm tra phù hợp hoặc nêu giới hạn.

Hướng dẫn cấp hệ thống/developer và yêu cầu người dùng hợp lệ ưu tiên hơn rules repository. Trong rules: security/data integrity > global > quyết định kiến trúc được duyệt > business đã xác minh > module > convention > SHOULD. Khi conflict có rủi ro lớn, nêu rule và hỏi thay vì tự phá vỡ invariant. `rules.md` là tài liệu legacy; ưu tiên hệ thống này khi có mâu thuẫn.
