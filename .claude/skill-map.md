# Bản đồ skill nền

Dùng cho mọi dự án coding. `skill-conductor` đọc file này trước bảng mặc định của nó.
Chỗ `{{...}}` được điền từ `docs/02-xac-nhan.md` sau khi người dùng chốt.

| Công cụ | Loại | Pha | Vai trò | Ghi chú |
|---|---|---|---|---|
| khoi-dong-du-an | skill | trước mọi pha | Chính khi mở dự án | Hỏi mục đích, lập file xác nhận, điền CLAUDE.md |
| ponytail | plugin (hook) | 0 | Nền | {{MUC_PONYTAIL}} |
| claude-mem | plugin (hook) | 1 | Nền | Bật: {{DUNG_CLAUDE_MEM}} |
| cach-lam-du-an | skill | 1, 3 | Phụ của khoi-dong-du-an | Khung thư mục, CLAUDE.md, brief, status |
| graphify | CLI + skill | 2 | Chính | Repo lạ hoặc lớn |
| agent-skills | plugin | 3, 4, 8, 10, 11, 13 | Chính | Review gọi `/agent-skills:review` |
| design-taste-frontend | skill | 5 | Chính | Chỉ khi có giao diện. Có Stop hook chạy `gate.mjs` |
| frontend-design | skill | 6 | Chính | Chỉ khi có giao diện |
| 21st | MCP | 7 | Phụ | Dùng: {{DUNG_21ST}}. `find`/`show`; `create` tốn credit, phải hỏi |
| playwright-cli | CLI + skill | 9 | Chính | Ảnh {{KICH_THUOC_ANH}} vào `screenshots/` |
| web-design-guidelines | skill | 10 | Chính | Luật nằm sẵn trong skill, không cần mạng |
| {{CONG_CU_DON_CODE}} | lệnh có sẵn hoặc skill | 11 | Chính (bước dọn) | Chạy sau khi build/test xanh |
| verified-delivery | skill | cuối mỗi pha | Cổng kiểm tra | Bằng chứng, DoD, luật dữ liệu |

## Ghi đè so với mặc định

- Chỗ nào `skill-conductor` nhắc `unslop` mà unslop chưa cài thì dùng {{CONG_CU_DON_CODE}}.
- `taste-copywriting` chưa cài: chữ và nội dung soạn ở Chat.
- Dự án không có giao diện: bỏ pha 5, 6, 7, 9, 10.
- Pha hoặc skill bỏ qua trong dự án này: {{BO_QUA}}
- Dự án có đăng nhập, dữ liệu người dùng, API key hoặc liên quan bảo mật: pha 11 luôn thêm `/agent-skills:security-and-hardening` và `/security-review`.
- Dự án dữ liệu: đọc `verified-delivery/references/data-projects.md` từ pha 4.

## Luật riêng của dự án

{{LUAT_RIENG}}
