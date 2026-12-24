# Xác nhận cấu hình dự án

Trạng thái: CHỜ CHỐT

Claude điền **Đề xuất** và **Vì sao** từ `docs/01-muc-dich.md`. Bạn chỉ cần xem và điền **Chốt**: ghi `ok`, hoặc ghi giá trị khác. Chưa chốt thì chưa viết code.

## A. Dự án

| Mã | Giá trị | Đề xuất | Vì sao | Chốt |
|---|---|---|---|---|
| `TEN_DU_AN` | Tên dự án | | | |
| `MO_TA` | Một câu mô tả: làm gì, cho ai | | | |
| `NGON_NGU_CHAT` | Ngôn ngữ trao đổi | | | |
| `NGON_NGU_SAN_PHAM` | Ngôn ngữ của code, tài liệu, commit | | | |
| `MUC_QUEN_CODE` | Mức quen code và cách hướng dẫn | | | |
| `HE_DIEU_HANH` | Các hệ điều hành phải chạy được | | | |

## B. Kỹ thuật

| Mã | Giá trị | Đề xuất | Vì sao | Chốt |
|---|---|---|---|---|
| `STACK` | Ngôn ngữ, framework, phiên bản | | | |
| `CAU_TRUC` | Cây thư mục chính | | | |
| `QUY_UOC` | Quy ước đặt tên và code | | | |
| `LENH_CHAY` | Lệnh chạy thử | | | |
| `LENH_KIEM_TRA` | Lệnh build, test, lint | | | |
| `NGUONG_CHAT_LUONG` | Ngưỡng phải đạt (test, a11y, tốc độ) | | | |
| `KICH_THUOC_ANH` | Kích thước ảnh chụp khi có giao diện | | | |
| `NGUONG_DU_LIEU` | Tải hoặc ghi quá bao nhiêu thì phải hỏi | | | |

## C. Riêng tư và bảo mật

| Mã | Giá trị | Đề xuất | Vì sao | Chốt |
|---|---|---|---|---|
| `CONG_KHAI` | Repo công khai hay riêng tư | | | |
| `KHONG_DUOC_LO` | Loại thông tin không được lộ | | | |
| `COMMIT_SKILL` | Có commit `.claude/skills/` (khoảng 120 MB) không | | | |
| `PHAM_VI_KIEM_THU` | Hệ thống được phép kiểm thử bảo mật, ai cho phép | | | |

## D. Skill, plugin, MCP

| Mã | Giá trị | Đề xuất | Vì sao | Chốt |
|---|---|---|---|---|
| `MUC_PONYTAIL` | Mức ponytail theo từng pha | | | |
| `CONG_CU_DON_CODE` | Công cụ dọn code (`/simplify`, unslop) | | | |
| `DUNG_CLAUDE_MEM` | Bật claude-mem không (nó ghi lại nội dung phiên) | | | |
| `DUNG_21ST` | Dùng 21st không (cần API key) | | | |
| `BO_QUA` | Pha hoặc skill không dùng trong dự án này | | | |
| `LUAT_RIENG` | Luật riêng của dự án khi phối hợp skill | | | |

## E. Cách làm việc

| Mã | Giá trị | Đề xuất | Vì sao | Chốt |
|---|---|---|---|---|
| `GIAI_DOAN` | Các giai đoạn và điều kiện xong | | | |
| `HOI_TRUOC` | Việc phải hỏi trước khi làm | | | |

## Câu còn mở

- <câu hỏi>
