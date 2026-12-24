# Bản đồ skill của dự án

<!-- Đặt file này tại .claude/skill-map.md trong từng dự án.
     skill-conductor đọc file này trước bảng mặc định. Chỉ ghi những gì KHÁC mặc định hoặc đặc thù dự án. -->

Dự án: <tên>
Cập nhật: <ngày>

## Công cụ đang cài trong dự án này

| Công cụ | Loại (skill / plugin / MCP / CLI) | Phạm vi (dự án / máy) | Pha | Chính/Phụ | Ghi chú |
|---|---|---|---|---|---|
| design-taste-frontend | skill | dự án | 5 | Chính | |
| frontend-design | skill | dự án | 6 | Chính | |
| web-design-guidelines | skill | dự án | 10 | Chính | Cần mạng |
| playwright-cli | CLI + skill | máy + dự án | 9 | Chính | |
| 21st | MCP | dự án | 7 | Chính | Key trong biến môi trường |
| ponytail | plugin (hook) | máy | 0 | Nền | |
| claude-mem | plugin (hook) | máy | 1 | Nền | Luôn bật |
| graphify | CLI + skill | máy | 2 | Chính | |
| agent-skills | plugin | máy | 3,4,8,11,13 | Chính | Dùng /agent-skills:review |
| unslop | skill | | 11 | Chính (bước dọn) | Bản dọn code; chạy sau build xanh, trước review |

## Ghi đè so với mặc định

- Ví dụ: Pha 6 dùng frontend-design, KHÔNG dùng agent-skills frontend-ui-engineering.
- Ví dụ: ponytail mặc định `lite` cho dự án này vì là portfolio thiên về thị giác.

## Luật riêng của dự án

- Ví dụ: Không chạy graphify trên `../brief/`.
- Ví dụ: Mỗi lượt UI kết thúc bằng ảnh chụp 1440px + 390px.

## Lịch sử thay đổi bản đồ

- <ngày>: tạo bản đồ.
