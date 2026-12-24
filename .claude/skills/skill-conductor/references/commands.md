# Danh mục lệnh theo pha (để tự đề xuất)

Dùng file này khi lập kế hoạch có lệnh cụ thể (mục "Sau pha phân tích yêu cầu" trong SKILL.md). Chỉ đề xuất lệnh của công cụ **đang cài thật**. Nếu đã có `.claude/bang-lenh.md` trong dự án, file đó thắng file này.

Quy ước cột "Khi chọn": điều kiện để đưa lệnh vào kế hoạch.

## Luôn có mặt (quy ước của người dùng)

| Lệnh | Khi chọn |
| --- | --- |
| `/ponytail lite` | Bước thiết kế/dựng giao diện (pha 5–7) |
| `/ponytail full` | Bước logic, sửa lỗi, kiểm tra, soát, phát hành (pha 8–13) |
| `/ponytail ultra` | Chỉ trong pha 3 khi còn bàn yêu cầu; chuyển `full` ngay khi spec được duyệt |
| `/unslop <các file vừa sửa>` | Sau **mọi** bước có sửa code và build/test đã xanh; sau đó luôn build/test lại |

Không bao giờ đề xuất `/ponytail off`. Không bỏ bước unslop vì "thay đổi nhỏ"; nếu không có file code nào đổi thì ghi "unslop: không có file code đổi".

## Pha 2 – Hiểu code (chỉ khi repo lạ hoặc lớn)

| Lệnh | Khi chọn |
| --- | --- |
| `/graphify .` | Lần đầu gặp repo, hơn ~50 file, hoặc người dùng hỏi "cấu trúc thế nào" |
| `/graphify . --update` | Đã có `graphify-out/`, code đã đổi nhiều |
| `/graphify query "<câu hỏi>"` · `/graphify path "A" "B"` · `/graphify explain "X"` | Cần trả lời một câu hỏi cụ thể về liên kết trong code |
| `/learn-codebase` | Muốn claude-mem nạp trước cả repo (tùy chọn, ~5 phút) |

## Pha 3 – Làm rõ yêu cầu (đầu vào của bước tự đề xuất)

| Lệnh | Khi chọn |
| --- | --- |
| `/interview-me` | Yêu cầu mơ hồ, người dùng chưa nói rõ tiêu chí |
| `/spec` | Đã biết khá rõ muốn gì, cần viết thành đặc tả |
| `/constraints` | Có ngưỡng chất lượng cần chốt (hiệu năng, a11y, kích thước bundle) |

## Pha 4 – Kế hoạch

| Lệnh | Khi chọn |
| --- | --- |
| `/plan` | Spec có từ 3 việc trở lên |

## Pha 5–7 – Thiết kế, dựng UI, component

| Lệnh | Khi chọn |
| --- | --- |
| `/design-taste-frontend <yêu cầu>` | Trang/section mới hoặc làm lại giao diện; luôn yêu cầu "đề xuất 2 hướng, chưa code" ở lượt đầu |
| `/frontend-design <yêu cầu>` | Dựng giao diện sau khi đã chọn hướng |
| 21st: "tìm … , show 3 lựa chọn" | Có phần dùng lại được (card, timeline, pricing, nav, logo) |
| 21st: tạo mới | Chỉ khi tìm không ra và người dùng đồng ý (tốn credit) |

## Pha 8 – Dựng logic

| Lệnh | Khi chọn |
| --- | --- |
| `/build` | Mỗi task trong kế hoạch, từng lát một |
| `/test-driven-development` | Logic có nhánh/điều kiện, dữ liệu, tính toán |
| `/debugging-and-error-recovery` | Đang sửa lỗi |
| `/build auto` | Không đề xuất, trừ khi người dùng yêu cầu |

## Pha 9 – Kiểm tra trực quan

| Lệnh | Khi chọn |
| --- | --- |
| `playwright-cli open <url>` → `screenshot --filename=screenshots/<tên>-1440.png` (và 390) | Mọi bước có sửa giao diện |
| `playwright-cli console` | Trang trắng, lỗi JS |

## Pha 10 – Soát UI

| Lệnh | Khi chọn |
| --- | --- |
| `/web-design-guidelines <file đã sửa>` | Mọi bước có sửa giao diện |
| `/a11y <thư mục>` · `/webperf <trang>` | Trước khi publish, hoặc spec có tiêu chí a11y/hiệu năng |
| 21st check | Có component lấy từ 21st |

## Pha 11 – Dọn và soát code

| Lệnh | Khi chọn |
| --- | --- |
| `/unslop <file đã sửa>` | Luôn (xem "Luôn có mặt") |
| `/agent-skills:review` | Trước commit lớn, cuối mỗi tính năng |
| `/ponytail-review` | Diff dài bất thường so với yêu cầu |
| `/security-and-hardening` hoặc `/security-review` | Có form, API key, dữ liệu người dùng, gọi mạng |
| `/code-simplify <file>` | Cấu trúc rối mà unslop không xử lý được |

## Pha 12 – Chữ

| Lệnh | Khi chọn |
| --- | --- |
| Viết ở Chat hoặc taste-copywriting | Spec có nội dung chữ mới |

## Pha 13 – Phát hành

| Lệnh | Khi chọn |
| --- | --- |
| `/ship` hoặc commit + push | Người dùng yêu cầu publish; luôn hỏi trước khi push |
| `/ponytail-debt` | Trước khi publish, gom các chỗ làm tắt còn nợ |
| `/documentation-and-adrs` | Có quyết định kiến trúc đáng ghi lại |

## Lệnh hỗ trợ giữa chừng (đề xuất khi thấy dấu hiệu)

| Dấu hiệu | Lệnh |
| --- | --- |
| Phiên dài, chậm | `/context` rồi `/compact giữ lại spec và kế hoạch` |
| Claude sửa hỏng | `/rewind` |
| Skill mới cài không hiện | `/reload-skills` |
| Hỏi "lần trước làm thế nào" | `/claude-mem:mem-search` |
| Sang việc khác hẳn | `/clear` |
