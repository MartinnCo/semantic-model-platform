# Dự án: {{TEN_DU_AN}}

{{MO_TA}}

> Còn chỗ `{{...}}` trong file này nghĩa là dự án chưa khởi động. Dùng skill `khoi-dong-du-an`: hỏi mục đích, lập `docs/02-xac-nhan.md`, chờ tôi chốt rồi mới điền. Chưa chốt thì chưa viết code. Điền xong thì xóa đoạn này.

- Trao đổi với tôi bằng {{NGON_NGU_CHAT}}. Code, tài liệu và commit bằng {{NGON_NGU_SAN_PHAM}}.
- Mức quen code của tôi: {{MUC_QUEN_CODE}}
- Phải chạy được trên: {{HE_DIEU_HANH}}

## Đọc trước khi làm

1. `docs/02-xac-nhan.md`: các giá trị đã chốt, thắng mọi file khác khi lệch nhau
2. `docs/brief.md`: mục tiêu, tiêu chí đạt
3. `docs/status.md`: đang ở đâu, việc tiếp theo

"Đã chốt" thì làm theo; "Chưa chốt" thì hỏi.

## Kỹ thuật

- Stack: {{STACK}}
- Cấu trúc: {{CAU_TRUC}}
- Quy ước: {{QUY_UOC}}
- Ngưỡng chất lượng: {{NGUONG_CHAT_LUONG}}

| Việc | Lệnh | Trạng thái |
|---|---|---|
| Kiểm tra môi trường | `python check_env.py` | chưa thử |
| Chạy thử | `{{LENH_CHAY}}` | chưa thử |
| Build / test | `{{LENH_KIEM_TRA}}` | chưa thử |

## Điều phối skill

- Việc nhiều hơn một file hoặc một bước: dùng `skill-conductor` lên kế hoạch, dựa trên `.claude/skill-map.md`.
- Khi yêu cầu được chốt: `skill-conductor` đề xuất bảng lệnh, hỏi tôi trước khi chạy bước 1.
- Mức ponytail: {{MUC_PONYTAIL}}
- Sau mỗi bước sửa code và build/test đã xanh: chạy {{CONG_CU_DON_CODE}}, rồi build/test lại.
- Mỗi lượt một pha, kết thúc bằng cổng kiểm tra theo `verified-delivery`. Giai đoạn: {{GIAI_DOAN}}

## Hỏi tôi trước khi

- {{HOI_TRUOC}}
- Push, publish, tạo repo, xóa file, tải hoặc cài từ mạng.

## Không bao giờ

- Commit `.env`, `.private/`, API key, mật khẩu, dữ liệu thật.
- Đưa ra ngoài: {{KHONG_DUOC_LO}}
- Kiểm thử bảo mật ngoài phạm vi: {{PHAM_VI_KIEM_THU}}
- Bịa số liệu, nguồn dữ liệu hoặc kết quả kiểm tra.
