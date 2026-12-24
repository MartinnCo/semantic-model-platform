---
name: verified-delivery
description: Giao việc theo giai đoạn, có bằng chứng kiểm tra thật. Dùng khi dự án có nhiều giai đoạn, khi sắp báo "xong", khi thiếu file/công cụ/kết nối, khi viết script kiểm tra môi trường, hoặc khi làm pipeline dữ liệu, thống kê, ML, mô phỏng. Use before claiming work is done, at stage gates, when blocked, and for reproducible data/ML pipelines.
---

# Verified Delivery

Đúc kết từ ba dự án dashboard, Monte Carlo và spatial analysis. Skill này nói **khi nào được coi là xong**. Chọn công cụ là việc của `skill-conductor`; cấu trúc thư mục và tài liệu là việc của `cach-lam-du-an`.

## 1. Báo cáo có bằng chứng

- Gắn nhãn mỗi khẳng định về file, lệnh, số liệu, kết nối: `[VERIFIED]` (vừa chạy hoặc đọc trong phiên này) hoặc `[ASSUMED]`.
- Bảng lệnh trong `CLAUDE.md` có cột trạng thái, ghi rõ hệ điều hành. Chỉ đổi thành "chạy được" sau khi đã chạy thật trên hệ đó.
- Đọc tên thật (bảng, cột, hàm, API) từ nguồn trước khi dùng. Không đoán.
- Kết quả lệch mốc đối chiếu thì dừng tìm nguyên nhân, không chỉnh mốc cho khớp.

## 2. Khi bị chặn

Thiếu file đầu vào, công cụ chưa kết nối, tên không khớp: dừng và viết `BLOCKER_REPORT` gồm thiếu gì, bằng chứng, cách gỡ. Không giả lập thành công.

## 3. Cổng giai đoạn

Mỗi giai đoạn ghi trong `docs/status.md`: đầu ra, Definition of Done đo được (script thoát mã 0, test đạt, ảnh chụp), trạng thái.

1. Không sang giai đoạn sau khi DoD chưa đạt, trừ khi người dùng chủ động chọn.
2. Hết giai đoạn: chạy kiểm tra, tóm tắt file đã đổi, nêu việc người dùng cần làm, rồi chờ xác nhận.
3. Commit trước mỗi lần sửa lớn. Mỗi commit một thay đổi có nghĩa.
4. File sinh tự động thì chạy lại script sinh, không sửa tay.

Nếu người dùng đang học: mỗi lượt một bước, nói rõ chạy ở thư mục nào, kết quả đúng trông ra sao, kết thúc bằng 2 câu hỏi kiểm tra hiểu bài.

## 4. Kiểm tra môi trường trước

Script kiểm tra (ví dụ `check_env.py`) chạy đầu mỗi pipeline: phiên bản, biến môi trường, thư mục ghi được, dung lượng trống. Sai thì dừng với lỗi rõ ràng. Đường dẫn máy lấy từ biến môi trường, không viết cứng.

## 5. Dự án dữ liệu, thống kê, ML

Đọc `references/data-projects.md`.

## 6. Repo công khai chỉ dùng tiếng Anh

Chạy từ gốc repo git: `python <đường dẫn skill>/scripts/check_english.py`. Thoát mã 1 nếu còn chữ tiếng Việt có dấu. Dòng phải giữ nguyên thì thêm `allow-vietnamese`.
