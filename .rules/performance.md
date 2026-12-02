# PERF-01 — Hiệu năng

Scope: hiệu năng frontend, inference, API và database. Priority: trung bình. Status: PROPOSED.

- MUST đo baseline và kết quả bằng cùng điều kiện trước khi khẳng định cải thiện; không đưa con số giả. Kiểm tra vòng đời camera, request trùng và cleanup khi thay luồng realtime.
- SHOULD giới hạn truy vấn list và kiểm tra query/index theo workload; giảm bundle/media khi thực sự có vấn đề đo được. Không thêm cache/hạ tầng khi chưa xác định invalidation và nhu cầu.
- Kiểm tra: latency, tài nguyên hoặc query liên quan với dữ liệu đại diện. Nguồn: `frontend/src/hooks/useGestureDetection.ts`, `backend/app/gesture.py`, `backend/app/db.py`. Liên quan: database.md, testing.md. Exception: chưa có ngân sách hiệu năng được xác nhận.
