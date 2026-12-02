# Quản lý Rules

AGENTS.md là entry point; RULE_INDEX.md hỗ trợ routing khi phạm vi chưa rõ. Mỗi file theo domain là nguồn chính thức duy nhất của nhóm quy tắc đó. MUST/MUST NOT là bắt buộc; SHOULD là khuyến nghị có thể bỏ qua khi có lý do; MAY là tùy chọn. Nội dung áp dụng cho thay đổi mới, không mặc định hợp thức hóa legacy.

Trạng thái: OBSERVED = bằng chứng source; PROPOSED = chuẩn áp dụng cho thay đổi mới, không khẳng định đã triển khai; NEEDS_CONFIRMATION = chưa đủ căn cứ; LEGACY_EXCEPTION = hiện trạng chưa đạt chuẩn. Thay đổi chuẩn quan trọng cần chủ dự án phê duyệt; ghi lý do, phạm vi, exception và cập nhật CHANGELOG. ADR chỉ tạo khi có quyết định kiến trúc được duyệt; không tự xem đề xuất là ADR. Chủ sở hữu: chủ dự án (chưa chỉ định cá nhân). Quy tắc thay thế phải ghi rõ ngày, lý do và file thay thế; không xóa lịch sử tùy tiện.
