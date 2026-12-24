# Công thức cho các việc hay gặp

Mỗi công thức là khung tối đa. Cắt bớt pha không cần. Mỗi dòng là một lượt làm việc, kết thúc bằng cổng kiểm tra.

## A. Bắt đầu dự án mới (từ thư mục trống)

1. Pha 3 – `/spec` (hoặc `interview-me` nếu yêu cầu còn mơ hồ) → **cổng:** file spec được duyệt
2. Pha 1 – viết `CLAUDE.md` từ spec (luật, cấu trúc, việc cấm) → **cổng:** người dùng đọc và sửa
3. Pha 4 – `/plan` → **cổng:** danh sách task nhỏ
4. Lặp lại công thức B hoặc D cho từng task

Chế độ nền: ponytail `ultra` ở bước 1, `full` từ bước 3.

## B. Làm một trang/section giao diện (ví dụ Hero, trang case study)

1. Pha 5 – design-taste-frontend: đề xuất 2 hướng, chưa code → **cổng:** người dùng chọn một hướng
2. Pha 7 – 21st `find`/`show` cho phần có thể dùng lại (card, timeline) → **cổng:** chọn component
3. Pha 6 – frontend-design dựng section → **cổng:** `npm run build` chạy được
3b. Pha 11 – unslop dọn file vừa sửa → **cổng:** build lại vẫn chạy
4. Pha 9 – playwright-cli chụp 1440px và 390px → **cổng:** ảnh trong `screenshots/`, Claude tự so với hướng đã chọn và sửa chỗ lệch
5. Pha 10 – web-design-guidelines soát file vừa sửa → **cổng:** sửa xong lỗi mức cao

Chế độ nền: ponytail `lite` ở bước 1–3, `full` từ bước 4.

## C. Làm lại (redesign) một thứ đã có

1. Pha 2 – `/graphify .` nếu codebase lạ hoặc lớn (bỏ qua nếu dự án nhỏ, đã quen) → **cổng:** đọc GRAPH_REPORT.md
2. Pha 9 – playwright-cli chụp hiện trạng → **cổng:** ảnh "trước"
3. Pha 5 – design-taste-frontend chế độ audit/redesign → **cổng:** danh sách thay đổi được duyệt
4. Công thức B, bước 3–5
5. Chụp lại, đặt cạnh ảnh "trước" → **cổng:** người dùng duyệt

## D. Thêm tính năng không phải UI (script, API, xử lý dữ liệu)

1. Pha 3 – `/spec` ngắn (5–10 dòng) → **cổng:** tiêu chí "xong"
2. Pha 8 – `/build` (từng lát, có test) → **cổng:** test xanh
3. Pha 11 – unslop dọn file vừa sửa → **cổng:** test vẫn xanh
4. Pha 11 – `/agent-skills:review` → **cổng:** sửa lỗi mức cao

Chế độ nền: ponytail `full`.

## E. Sửa lỗi

1. Mô tả lỗi + cách tái hiện. Nếu là lỗi giao diện: pha 9 chụp màn hình lỗi
2. Pha 8 – skill `debugging-and-error-recovery` (agent-skills) → **cổng:** có test tái hiện lỗi, rồi test xanh
3. Pha 11 – unslop trên file vừa sửa → **cổng:** test vẫn xanh
4. Pha 9 chụp lại nếu là lỗi giao diện

## F. Viết hoặc sửa nội dung (case study, About, README)

1. Viết nháp: ở Chat (Project) hoặc taste-copywriting → **cổng:** người dùng duyệt ý
2. Người dùng đọc lại bản cuối (unslop đang cài là bản dọn code, không chạy trên file nội dung)
3. Kiểm tra lại phần đã ẩn danh: không còn tên thật, số liệu mật

## G. Trước khi publish

1. Pha 10 – web-design-guidelines toàn bộ `src/`
2. Pha 10 – `/a11y`, `/webperf`
3. Pha 11 – unslop trên các file code đã đổi, rồi `/agent-skills:review` trên toàn bộ thay đổi chưa phát hành
4. Pha 9 – chụp lại tất cả trang ở 2 kích thước
5. Pha 13 – `/ship` hoặc commit + push (hỏi người dùng trước khi push)

## H. Tiếp nhận một dự án lớn, lạ (ví dụ repo công ty, kho tài liệu)

1. Pha 2 – `/graphify .` → đọc GRAPH_REPORT.md, hỏi người dùng các "god node" có đúng là trung tâm không
2. Chạy `graphify claude install` nếu muốn mọi phiên sau tự đọc bản đồ
3. Pha 1 – viết CLAUDE.md tóm tắt kiến trúc và quy ước
4. Từ đây dùng công thức D/E cho từng việc

## I. Vừa cài skill/plugin mới

Làm mục "Khi có công cụ mới" trong SKILL.md. Không chạy thử công cụ mới trên code thật trước khi đọc SKILL.md và script của nó.
