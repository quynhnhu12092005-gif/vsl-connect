---
name: vsl-test
description: Kiểm thử VSL Connect (React/Vite và FastAPI), lập test case, chạy hồi quy, kiểm tra phân quyền, bảo mật, E2E, hiệu năng API, đánh giá AI và xuất báo cáo đồ án. Dùng khi xác minh tính năng, bản sửa hoặc đánh giá trước khi merge.
---

# Kiểm thử VSL Connect

Làm việc từ thư mục chứa `frontend/package.json` và `backend/app/main.py`. Dùng đường dẫn tương đối cho tài nguyên trong skill tính từ thư mục chứa SKILL.md. Các đường dẫn mã ứng dụng tính từ gốc repo.

## Chọn phạm vi

1. Phân biệt yêu cầu soạn ca kiểm thử, chạy test, viết test tự động và sửa lỗi. Khi chỉ kiểm tra, giữ nguyên mã ứng dụng và dữ liệu.
2. Đọc `AGENTS.md`, `.rules/testing.md` và các rule phù hợp với phần đang kiểm tra. Với thay đổi hiện tại, xem `git status --short`, `git diff --stat HEAD` và tệp mới liên quan. Khi được chỉ định nhánh hoặc commit, dùng đúng mốc so sánh. Nếu cây làm việc sạch, vẫn chạy theo chức năng được hỏi hoặc `full` khi kiểm tra cả hệ thống.
3. Đối chiếu route, schema, client và test hiện tại trước khi dùng kỳ vọng dưới đây. Ghi rõ chỗ tài liệu khác hành vi đã xác minh. Đọc đúng tài liệu cho luồng cần kiểm tra.

| Tham số | Phạm vi tự động | Ca kiểm thử bổ sung |
|---|---|---|
| `learning`, `review` | Nội dung công khai hoặc logic ôn tập, lưu theo tài khoản, build | [Học, từ điển và trò chơi](references/learning.md) |
| `account`, `admin` | Cùng chạy test backend chung và tài khoản, cùng build | [Phiên, quản trị, API](references/api-data.md) |
| `database` | Cấu hình DB và test backend chung | [Migration và dữ liệu](references/api-data.md) |
| `rooms`, `friends` | Pytest phòng và bạn bè, build. `rooms` chạy thêm test thiết bị và phụ đề | [Phòng gọi và tin nhắn](references/rooms.md) |
| `gesture` | API nhận diện chuỗi và build | [Nhận diện và giao diện](references/gesture-ui.md) |
| `security` | Các tệp pytest liên quan tài khoản, quyền, dữ liệu, phòng và bạn bè. Bao gồm cả test chức năng | [Bảo mật](references/security-performance.md) |
| `performance` | Đo p50, p95, tối đa của 4 API trên SQLite tạm | [Điều kiện đo](references/security-performance.md) |
| `e2e` | Build và chạy Chromium cho từ điển ở hai kích thước màn hình, đăng nhập và lưu tiến độ | [Kiểm tra trình duyệt và nghiệm thu](references/gesture-ui.md#trinh-duyet) |
| `ai` | Chạy pipeline camera với tập có nhãn được chỉ định bằng `--dataset` | [Dữ liệu và chỉ số](references/security-performance.md) |
| `frontend`, `backend` | Ba nhóm Node và build hoặc toàn bộ pytest mặc định trong backend | Đối chiếu ca theo chức năng |
| `full` | Frontend, backend, đo API và E2E. Chỉ tính điểm AI nếu truyền tập nhãn | Chọn mục trên theo rủi ro. Không cộng lại số test của các nhóm con đã chạy |

## Chạy và kiểm chứng

Từ gốc repo, dùng lệnh sau khi có bản skill trong dự án. Nếu chỉ có bản cài, thay đường dẫn script bằng đường dẫn tuyệt đối đến [trình chạy](scripts/run_tests.py) của skill.

```powershell
python skills/vsl-test/scripts/run_tests.py rooms --dry-run
python skills/vsl-test/scripts/run_tests.py rooms
python skills/vsl-test/scripts/run_tests.py full --report docs/testing
python skills/vsl-test/scripts/run_tests.py security --report docs/testing
python skills/vsl-test/scripts/run_tests.py performance
python skills/vsl-test/scripts/run_tests.py e2e
python skills/vsl-test/scripts/run_tests.py ai --dataset "D:\data\holdout.jsonl" --report docs/testing
```

Chọn một phạm vi phù hợp. Dùng `full` cho thay đổi dùng chung nhiều module hoặc kiểm tra trước khi tích hợp. `--dry-run` chỉ liệt kê lệnh. Script ưu tiên Python trong `backend/.venv`, kế đến `.venv` ở gốc, cuối cùng là Python đang chạy. Build chuyển thư mục đầu ra sang thư mục tạm vì Git theo dõi `frontend/dist`.

- Nếu thiếu công cụ, đối chiếu phiên bản Node hỗ trợ `--experimental-strip-types`, gói trong `frontend/package-lock.json` và `backend/requirements-dev.txt`. Không tự cài khi chưa có quyền. Tiếp tục các nhóm độc lập. Ghi lại cả lỗi đầu tiên lẫn kết quả chạy lại.
- E2E cần Playwright với Chromium headless, không cần máy chủ đang chạy. [Kịch bản](scripts/scenarios.py) dùng fixture `client`, tự mở cổng loopback rồi đóng lại. [Trình duyệt](scripts/browser.cjs) chỉ truy cập origin thử. React dành `127.0.0.1` cho admin, dùng `localhost` cho người học. Cửa sổ nhỏ là mô phỏng kích thước, không chứng minh chạy trên điện thoại thật.
- Máy mới đã có phép cài công cụ có thể dùng `npm install --prefix frontend/node_modules/.vsl-qa --no-save --package-lock=false --ignore-scripts --no-audit --no-fund playwright@1.65.2` rồi `node frontend/node_modules/.vsl-qa/node_modules/playwright/cli.js install chromium` nếu thiếu trình duyệt. Dùng bản skill trong repo cùng `backend/tests/test_regression.py` và `frontend/tests/captions.test.mjs` để các bài bổ sung có mặt. Tránh ghi đè thư mục cài đã tồn tại.
- Khi viết test, tìm ca gần nhất trong `frontend/tests` hoặc `backend/tests`. Với lỗi tái hiện được, chạy ca tối thiểu trước và sau bản sửa nếu yêu cầu bao gồm sửa. Kiểm tra cả kết quả trả về và trạng thái đọc lại. Không nới assertion hoặc bỏ test để làm xanh kết quả.
- Dùng dữ liệu giả trong môi trường thử cô lập. Không lấy cấu hình từ `.env` thật, gửi tin/email tới người thật, ghi hình, thay đổi DB dùng chung hay gọi dịch vụ tính phí khi chưa được phép. Tách riêng xác minh trình duyệt, thiết bị, TURN, MySQL/TiDB và tích hợp ngoài.

## Trả kết quả

`--report` tạo Markdown và JSON theo thời gian. Với `full`, đọc thêm tệp `.cases.md` đối chiếu 150 ca theo 12 nhóm. [Bảng liên kết](scripts/checklist.py) chỉ chấm các tiêu chí có đủ kết quả pytest tương ứng. “Cần đối chiếu” không đồng nghĩa với lỗi. Kiểm tra ca còn lại bằng chứng cứ Node hoặc thử thủ công, ghi rõ trình duyệt, thiết bị, dữ liệu và phiên bản mã. Khi đổi yêu cầu, cập nhật cả liên kết test lẫn tiêu chí. Không dùng tỷ lệ liên kết làm độ bao phủ mã nguồn.

Khi soạn test case, dùng cột **ID | Ưu tiên | Điều kiện và dữ liệu | Thao tác | Kỳ vọng | Trạng thái**. Mặc định ghi “Chưa chạy” cho ca mới. Ưu tiên lỗi mất dữ liệu, sai quyền, riêng tư và luồng chính bị chặn.

Khi đã chạy, nêu phạm vi và mốc mã, lệnh, môi trường, số ca đạt/trượt/bỏ qua từng nhóm và kết quả build riêng. Phân biệt **Đạt**, **Lỗi**, **Bị chặn** và **Chưa chạy**. Với mỗi lỗi, ghi tác động, cách tái hiện ngắn nhất, mong đợi, thực tế và bằng chứng đã ẩn dữ liệu riêng tư. Nêu phần chưa xác minh và rủi ro còn lại. Kiểm tra lại `git status --short` để phát hiện tệp phát sinh.
