---
name: cach-lam-du-an
description: Dùng khi khởi tạo hoặc sắp xếp lại một dự án làm song song ở Chat và Claude Code - chia việc, cấu trúc thư mục, README, CLAUDE.md, brief, file số liệu, bàn giao, kiểm tra trước khi publish.
---

# Cách làm dự án với Chat và Claude Code

Đúc kết từ hai dự án: website portfolio và dashboard Power BI. Mục nào ghi "(bổ sung)" là đề xuất thêm, chưa thử ở hai dự án đó.

## 1. Bốn nguyên tắc

1. **Quyết định nằm trong file, không nằm trong đoạn chat.** Phiên mới chỉ cần đọc file là làm tiếp được.
2. **Mỗi loại thông tin có một file gốc.** Chỗ khác dẫn link tới, không chép lại.
3. **Chốt trước, làm sau.** Claude đề xuất, người dùng chốt, rồi mới viết code.
4. **Mỗi lượt một việc nhỏ**, kết thúc bằng một thứ kiểm tra được: build chạy, ảnh chụp, script báo đạt.

## 2. Chat làm gì, Claude Code làm gì

| | Chat (Project trên Claude) | Claude Code (mở tại thư mục repo) |
|---|---|---|
| Việc | Làm rõ yêu cầu, viết nội dung, chốt số liệu, chọn hướng, review ảnh chụp | Viết code, chạy lệnh, test, chụp màn hình, commit |
| Kết quả | File `.md` đã chốt | Code chạy được và tài liệu trong repo |
| Không làm | Sửa code dài qua khung chat | Tự quyết nội dung, số liệu, hướng thiết kế chưa chốt |

Tài liệu trong Project không tự xuất hiện trong repo, và ngược lại. Vì vậy phải bàn giao:

**Chat → Code**
1. Chat viết hoặc sửa file `.md`, ghi ngày cập nhật ở đầu file.
2. Người dùng chép file vào đúng chỗ trong repo.
3. Mở phiên Code: "Đọc CLAUDE.md và docs/brief.md. Liệt kê việc sẽ làm, chờ tôi đồng ý rồi mới code."

**Code → Chat**
1. Cuối phiên, Code cập nhật `docs/status.md` (bổ sung).
2. Gửi file đó kèm ảnh chụp vào Chat để review.
3. Chat trả về danh sách sửa có đánh số, xếp theo mức độ.

Khi hai bản lệch nhau: nội dung và số liệu theo bản trong Project; code, lệnh và cấu trúc theo repo. Sửa ở bản gốc trước rồi mới chép sang.

## 3. Cấu trúc thư mục

```
ten-du-an/
├── repo/                    <- mở thư mục này bằng Claude Code
│   ├── CLAUDE.md            <- luật cho Claude
│   ├── README.md            <- cho người xem repo
│   ├── .gitignore
│   ├── .claude/skills/      <- skill riêng của dự án
│   ├── .claude/skill-map.md <- công cụ nào dùng ở bước nào (nếu có nhiều skill)
│   ├── .private/terms.txt   <- từ cấm; phải nằm trong .gitignore
│   ├── docs/
│   │   ├── brief.md         <- mục tiêu, người dùng, tiêu chí đạt
│   │   ├── status.md        <- đang ở đâu, việc tiếp theo
│   │   ├── architecture.md  <- cách các phần ghép với nhau
│   │   ├── user-guide.md    <- cách mở, dùng, sửa lỗi
│   │   └── images/          <- ảnh đưa lên README
│   ├── src/  (hoặc data/, scripts/, notebooks/)
│   └── templates/           <- phần người khác lấy dùng lại được
└── brief-goc/               <- tài liệu gốc có tên thật; NGOÀI repo
```

Chỉ tạo file khi có nội dung. Dự án nhỏ chỉ cần `CLAUDE.md`, `README.md`, `docs/brief.md`, `.gitignore`.

Trong Project trên Claude, chia tài liệu theo thư mục: `content/` (nội dung, số liệu, tham khảo) và `setup/` (cài đặt, công cụ).

## 4. Mỗi file trả lời một câu hỏi

| File | Trả lời | Người đọc | Cập nhật khi |
|---|---|---|---|
| `README.md` | Đây là gì, xem gì, chạy thế nào? | Nhà tuyển dụng, người lạ | Có tính năng xong |
| `CLAUDE.md` | Claude phải theo luật gì? | Claude | Có luật mới, hoặc Claude sai lặp lại |
| `docs/brief.md` | Làm cho ai, thế nào là xong? | Cả hai | Đổi phạm vi |
| `so-lieu.md` | Số nào được dùng, viết ra sao? | Cả hai | Có số mới hoặc đính chính |
| `design-references.md` | Lấy gì, không lấy gì từ mẫu? | Cả hai | Chốt hướng |
| `docs/status.md` | Đang ở đâu, tiếp theo là gì? | Phiên sau | Cuối mỗi phiên |
| `docs/architecture.md` | Vì sao dựng như vậy? | Người kỹ thuật | Đổi kiến trúc |
| `docs/user-guide.md` | Dùng và sửa lỗi thế nào? | Người dùng cuối | Đổi cách dùng |

### README
Thứ tự: một câu mô tả, ảnh, điểm nổi bật có số, tech stack, cây thư mục, cách chạy, chi tiết, giới hạn.
- Người đọc hiểu dự án trong 30 giây đầu mà không cần cuộn nhiều.
- Mỗi con số phải kiểm chứng được. Dữ liệu giả lập thì ghi rõ.
- Lệnh chạy được thật. Trước khi publish, thay hết chỗ giữ chỗ như `<your-account>`.
- Chi tiết dài chuyển sang `docs/` rồi dẫn link.

### CLAUDE.md
- Ngắn, chỉ ghi luật Claude không tự đoán được. Không chép lại README hay brief, chỉ dẫn đường dẫn.
- Có đủ: ngôn ngữ, bối cảnh, file phải đọc trước, lệnh, quy ước, cách xác minh, việc phải hỏi trước.
- Bảng công cụ có cột trạng thái: `đã chạy`, `chưa thử`, `làm tay`. Như vậy Claude không coi thứ chưa thử là đã chạy được.

### Số liệu
Chia hai nhóm: **đã kiểm chứng** (dùng nguyên) và **ước lượng** (kèm cách viết, và cần gì để thành số thật). README, web và resume đều lấy từ đây.

### Tham khảo thiết kế
Mỗi mẫu ghi ba phần: **Lấy**, **Áp dụng cho dự án này**, **Không lấy**. Link có thể hỏng nên lưu kèm ảnh chụp.

### Ghi quyết định
Đặt mục "Đã chốt (ngày)" ở đầu file, ghi rõ nó thắng các mục bên dưới. "Đã chốt" thì làm theo, không hỏi lại. "Chưa chốt" thì hỏi, không tự quyết.

## 5. Quy trình

| # | Giai đoạn | Ở đâu | Xong khi |
|---|---|---|---|
| 1 | Brief: ai dùng, câu hỏi cần trả lời, ngoài phạm vi | Chat | `brief.md` được chốt |
| 2 | Nội dung và số liệu | Chat | File số liệu được chốt |
| 3 | Dựng khung: thư mục, CLAUDE.md, .gitignore, commit đầu | Code | Claude mở phiên mới tóm tắt đúng dự án |
| 4 | Hướng làm: 2 phương án, chưa code | Code hoặc Chat | Chọn 1, ghi "Đã chốt" |
| 5 | Dựng từng phần nhỏ | Code | Build hoặc test đạt sau mỗi phần |
| 6 | Dọn code, soát lỗi | Code | Build lại vẫn đạt |
| 7 | Review bằng ảnh, đóng vai người xem | Chat | Hết lỗi mức cao |
| 8 | README, kiểm tra riêng tư, publish | Code | Checklist mục 6 đạt |

Hết mỗi giai đoạn thì dừng chờ người dùng xác nhận. Nếu có skill `skill-conductor`, dùng nó để chọn công cụ cho từng bước.

## 6. An toàn và kiểm tra trước khi publish

- Tài liệu có tên khách hàng, số liệu nội bộ: để ngoài repo.
- API key để trong biến môi trường, không ghi vào file được commit.
- Commit trước khi để Claude sửa lớn.
- Claude báo cáo theo hai nhãn: `[ĐÃ KIỂM TRA]` (vừa chạy hoặc đọc trong phiên này) và `[GIẢ ĐỊNH]`. Thiếu công cụ thì dừng và nói thiếu gì, không báo thành công giả.
- Đọc `SKILL.md` và script của skill bên thứ ba trước khi cài.

Quét từ cấm trong các file đã `git add` (mỗi dòng một từ, không để dòng trống vì dòng trống khớp với mọi thứ):

```bash
git grep --cached -n -i -F -f .private/terms.txt
```

Không in ra gì là đạt. Lệnh này không đọc chữ trong ảnh, PDF và không quét lịch sử commit cũ, nên phải xem riêng.

- [ ] Quét từ cấm đạt; đã xem ảnh, PDF, lịch sử commit
- [ ] `git ls-files` không có `.private/`, `.env`, dữ liệu thật
- [ ] Số trên README, web, resume trùng file số liệu
- [ ] Làm theo README từ một bản clone mới thì chạy được
- [ ] Không còn `TODO` hoặc chỗ giữ chỗ ở phần công khai

## 7. Khi áp dụng cho một dự án

**Dự án mới:** hỏi mục tiêu, người xem, công khai hay riêng tư, cái gì không được lộ. Sau đó tạo file từ `templates/`, điền phần đã biết, phần chưa biết ghi "Chưa chốt".

**Dự án đang có:** đọc cây thư mục và tài liệu trước. Lập bảng "đang có / thiếu / trùng", đề xuất thay đổi, chờ đồng ý. Không đổi tên hay di chuyển file khi chưa được duyệt.

Mẫu có sẵn trong `templates/`: `CLAUDE.md`, `README.md`, `brief.md`, `so-lieu.md`, `design-references.md`, `status.md`, `gitignore.txt`, `project-instructions.md`, `cau-lenh-mau.md`.
