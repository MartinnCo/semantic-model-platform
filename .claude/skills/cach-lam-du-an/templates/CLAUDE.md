# Dự án: <tên>

<Một câu: làm gì, cho ai.>

- Trao đổi với tôi bằng tiếng Việt. Sản phẩm (code, tài liệu công khai, commit) bằng <tiếng Anh>.
- Mức quen code của tôi: <mới / quen>. <Nếu mới: mỗi bước một thao tác, nói rõ bấm ở đâu.>

## Đọc trước khi làm
1. `docs/brief.md`: mục tiêu và tiêu chí đạt
2. `docs/status.md`: đang ở đâu
3. <file số liệu / thiết kế>: chỉ khi đụng tới phần đó

"Đã chốt" thì làm theo, không hỏi lại. "Chưa chốt" thì hỏi.

## Lệnh
| Việc | Lệnh | Trạng thái |
|---|---|---|
| Chạy thử | `<lệnh>` | chưa thử |
| Build / test | `<lệnh>` | chưa thử |

## Quy ước
- <đặt tên, cấu trúc, phong cách code>
- Số liệu chỉ lấy từ `<file số liệu>`.

## Cách làm việc
- Việc nhiều hơn một file: nêu kế hoạch, chờ tôi đồng ý.
- Mỗi lượt một phần nhỏ, kết thúc bằng build hoặc ảnh chụp.
- Ghi `[ĐÃ KIỂM TRA]` hoặc `[GIẢ ĐỊNH]` khi báo kết quả. Thiếu công cụ thì dừng và nói thiếu gì.
- Cuối phiên cập nhật `docs/status.md`.

## Hỏi tôi trước khi
- Push, publish, xóa file, cài thư viện hoặc skill mới.

## Không bao giờ
- Commit `.private/`, `.env`, API key, dữ liệu thật.
- Nêu các từ trong `.private/terms.txt` ở bất kỳ file nào được commit, kể cả commit message.
