# FE-01 — Frontend logic

Scope: React/TypeScript. Priority: trung bình. Status: PROPOSED; hiện trạng theo source.

- MUST tìm component, hook, utility và client hiện có trước khi thêm mới; giữ route trong `frontend/src/App.tsx`, state cục bộ gần nơi dùng và theme dùng `ThemeContext`.
- SHOULD dùng `frontend/src/services/adminApi.ts` hoặc client theo domain cho API; giữ loading/error/empty và hủy request hoặc cleanup subscription/media khi thích hợp. MUST NOT tin client validation thay server.
- MUST giữ TypeScript types phù hợp contract; không thêm `any` không có lý do. Logic nghiệp vụ dùng chung SHOULD tách khỏi UI.
- LEGACY_EXCEPTION: `frontend/src/hooks/useGestureDetection.ts` gọi fetch trực tiếp cho inference; không coi đây là chuẩn cho API mới.
- Kiểm tra: build, test và luồng liên quan. Nguồn: `frontend/src/services/adminApi.ts`, `frontend/src/context/ThemeContext.tsx`, `frontend/src/hooks/useGestureDetection.ts`. Liên quan: api-contract.md, ui-ux.md.
