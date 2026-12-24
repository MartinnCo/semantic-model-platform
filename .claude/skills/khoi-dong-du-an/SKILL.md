---
name: khoi-dong-du-an
description: Hỏi mục đích dự án, rồi lập file xác nhận mọi giá trị thay đổi theo dự án (ngôn ngữ, stack, lệnh, giao diện, dữ liệu, bảo mật, riêng tư, plugin) và chỉ dựng CLAUDE.md, brief, status sau khi người dùng chốt. Dùng khi vừa chép bộ skill nền vào dự án, khi CLAUDE.md còn chỗ {{...}}, khi người dùng nói "bắt đầu dự án", "khởi động dự án", hoặc khi mục đích dự án đổi. Use at project start or when CLAUDE.md still has {{placeholders}}.
---

# Khởi động dự án

Bộ nền không biết trước dự án là gì. Mọi thứ thay đổi theo dự án phải đi qua hai file, theo đúng thứ tự:

1. `docs/01-muc-dich.md`: vì sao làm, cho ai, thế nào là xong.
2. `docs/02-xac-nhan.md`: các giá trị Claude đề xuất **sau khi hiểu mục đích**, chờ người dùng chốt.

Chưa chốt file 2 thì không viết code, không cài gì, không điền `CLAUDE.md`.

## Bước 1: Hiểu mục đích

- Chưa có `docs/01-muc-dich.md` thì chép từ `templates/01-muc-dich.md`.
- Dự án đang có code: đọc README, file cấu hình và cây thư mục trước. Điền sẵn điều đã thấy, ghi `(đọc từ <file>)`.
- Hỏi phần còn trống, mỗi lượt tối đa 3 câu, bắt đầu từ câu 1 đến 4. Người dùng chưa rõ thì dùng `/agent-skills:interview-me`.
- Tóm tắt mục đích trong 3 câu và hỏi "Tôi hiểu đúng chưa?". Đúng rồi mới sang bước 2.

## Bước 2: Lập file xác nhận

- Chép `templates/02-xac-nhan.md` thành `docs/02-xac-nhan.md`.
- Mỗi dòng: điền **Đề xuất** và **Vì sao**, lý do phải dẫn về một câu trong file mục đích. Cột **Chốt** để trống.
- Không đủ căn cứ thì ghi `CẦN HỎI`, không đoán.
- Dòng không liên quan (ví dụ kích thước ảnh khi không có giao diện) ghi `không áp dụng`.
- Phiên bản thư viện: tra tài liệu chính thức trước khi đề xuất.
- Không ghi mật khẩu, API key hay tên khách hàng thật vào hai file này.

## Bước 3: Xin chốt

Nêu trong chat các dòng `CẦN HỎI` và các dòng khó đổi về sau (công khai hay riêng tư, dữ liệu nhạy cảm, stack, phạm vi kiểm thử bảo mật). Người dùng chốt thì điền cột **Chốt** và đổi dòng trạng thái thành `ĐÃ CHỐT (ngày)`.

## Bước 4: Áp dụng

1. Thay mọi `{{...}}` trong `CLAUDE.md` và `.claude/skill-map.md` bằng giá trị đã chốt. Xóa dòng không áp dụng.
2. Tạo `docs/brief.md` và `docs/status.md` theo `cach-lam-du-an`.
3. Plugin hoặc MCP không dùng: đặt `false` trong `.claude/settings.json`, hoặc bỏ khỏi `.mcp.json`.
4. Repo công khai và đã chốt không commit skill: thêm `.claude/skills/` vào `.gitignore`.
5. Chạy `python check_env.py`. Còn dòng THIẾU thì đưa lệnh cài và hỏi trước khi chạy.
6. Chuyển sang `skill-conductor` để lập kế hoạch.

## Khi có thay đổi về sau

Sửa `docs/02-xac-nhan.md` trước, xin chốt lại dòng đó, rồi mới sửa `CLAUDE.md`. Không sửa thẳng `CLAUDE.md`.
