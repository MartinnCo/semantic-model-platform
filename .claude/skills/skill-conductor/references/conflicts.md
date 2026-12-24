# Luật xử lý xung đột

Áp dụng khi hai công cụ cùng xuất hiện trong kế hoạch. Nếu gặp cặp chưa có trong danh sách, dùng **luật chung** ở cuối.

## ponytail × design-taste-frontend / frontend-design

Ponytail ép viết ít code; skill thiết kế muốn giao diện có chiều sâu (motion, hiệu ứng, chi tiết).

- Ở pha 5–6 (thiết kế, dựng UI): chuyển ponytail sang `lite` (`/ponytail lite`).
- Những gì người dùng đã yêu cầu trong brief (ví dụ "motion mức vừa", "nền grid kiểu blueprint") là **yêu cầu thật**, không phải tính năng thừa. Ponytail không được cắt chúng.
- Ponytail vẫn có ích để chặn thư viện thừa (cài cả framer-motion chỉ để fade một dòng chữ).
- Xong pha UI thì trả ponytail về `full`.

## ponytail `ultra` × spec đã chốt

Không để `ultra` khi đang làm theo spec đã duyệt: nó sẽ phản biện lại các quyết định đã chốt. Dùng `ultra` ở pha 3 (làm rõ yêu cầu), `full` khi dựng.

## agent-skills `/build auto` × ponytail

Không xung đột về nguyên tắc, nhưng `/build auto` chạy nhiều task một mạch. Với người mới: dùng `/build` (từng lát) thay vì `/build auto`, để mỗi lát còn kịp xem lại.

## Ba loại "trí nhớ": CLAUDE.md × claude-mem × graphify

Chúng không thay thế nhau:

| Công cụ | Chứa gì | Ai viết |
|---|---|---|
| CLAUDE.md | Luật cố định của dự án: quy ước, việc cấm, cấu trúc thư mục | Người dùng (Claude đề xuất) |
| claude-mem | Lịch sử: phiên trước làm gì, sửa gì, quyết định gì | Tự động (hook) |
| graphify | Bản đồ cấu trúc hiện tại của code/tài liệu | Tự động khi chạy `/graphify` |

- Khi chúng mâu thuẫn: **CLAUDE.md thắng** (là ý người dùng), rồi đến code thực tế, rồi graphify, cuối cùng là claude-mem (có thể đã cũ).
- Quyết định quan trọng phải được chép vào CLAUDE.md, đừng chỉ để trong claude-mem.

## Ba lớp review trùng nhau

web-design-guidelines, `/a11y`, `/agent-skills:review`, `/ponytail-review`, 21st `check` đều "soát". Mặc định chỉ chạy theo thứ tự này, dừng khi đủ:

1. web-design-guidelines (giao diện, mỗi khi sửa UI)
2. unslop trên file vừa sửa, rồi `/agent-skills:review` (trước khi commit lớn hoặc merge)
3. `/a11y` và `/webperf` chỉ trước khi publish
4. `/ponytail-review` khi thấy code phình
5. 21st `check` chỉ cho component lấy từ 21st

Không chạy cả 5 mỗi lượt: tốn token và kết quả trùng nhau.

## Lệnh `/review` trùng tên

Claude Code có sẵn `/review`. Gói agent-skills dùng `/agent-skills:review`. Luôn gọi tên đầy đủ.

## unslop (bản dọn code) – vị trí trong quy trình

Người dùng dùng unslop để **dọn code do AI viết**: comment thừa, code chết, wrapper dùng một lần, class Tailwind lộn xộn. Nó không đổi hành vi của code.

- Chạy **sau** khi build/test đã xanh, **trước** `/agent-skills:review`. Thứ tự: dựng → build xanh → unslop → build/test lại → review.
- Chỉ chạy trên file đã sửa trong lượt đó, không quét cả repo mỗi lần.
- Sau unslop luôn chạy lại build (và test nếu có). Nếu vỡ, hoàn tác thay đổi của unslop ở file đó rồi báo người dùng.
- Không chạy trên file nội dung (`content/**/*.md`, README): bản này dành cho code.

## unslop × ponytail

Hai công cụ bổ sung nhau: ponytail **ngăn** code phình khi đang viết, unslop **dọn** phần còn sót sau khi viết. Không chạy `/ponytail-review` ngay sau unslop trên cùng file; chỉ dùng `/ponytail-review` khi người dùng thấy code vẫn phình.

## unslop × agent-skills `/code-simplify`

Trùng việc. unslop là chính; `/code-simplify` chỉ dùng khi cần đơn giản hóa cấu trúc sâu hơn (tách hàm, đổi thiết kế), việc mà unslop không làm.

## Chữ & nội dung (pha 12)

Hiện chưa có công cụ làm sạch văn. Viết bằng taste-copywriting (nếu có) hoặc Claude ở Chat, rồi người dùng duyệt. Nếu sau này người dùng cài một skill làm sạch văn, xếp nó vào pha 12.

## playwright-cli × browser-testing-with-devtools

Cùng việc mở trình duyệt. Dùng playwright-cli làm chính. Chỉ dùng skill DevTools khi cần đọc console/network sâu và đã có Chrome DevTools MCP.

## 21st MCP `create` × chi phí

`find` và `show` trước. `create` tiêu credit AI; chỉ dùng khi người dùng đồng ý và không tìm được component sẵn.

## Thông tin nhạy cảm × công cụ tự ghi chép

claude-mem ghi lại mọi thứ Claude đọc trong phiên, kể cả tài liệu gốc. graphify cũng có thể đọc tài liệu.

- Không chạy graphify trên thư mục chứa tài liệu mật (ví dụ `brief/`) trừ khi người dùng đồng ý, và luôn thêm `graphify-out/` vào `.gitignore`.
- claude-mem luôn bật theo lựa chọn của người dùng; không đề xuất tắt. Dữ liệu của nó nằm trên máy (`~/.claude-mem/`), không đồng bộ qua SSD. Chỉ mở tài liệu mật trong phiên khi việc thật sự cần.

## Luật chung cho cặp chưa có luật

1. Hai công cụ cùng pha → giữ cái chính, cái kia thành phụ.
2. Hai công cụ cùng sửa một loại file trong cùng lượt → chạy tuần tự, cái tạo trước, cái soát sau.
3. Hai công cụ cùng chèn ngữ cảnh lúc khởi động (hook SessionStart) → để ý phiên có bị chậm hoặc đầy ngữ cảnh không; tắt bớt nếu cần.
4. Không chắc → hỏi người dùng, ghi luật mới vào `.claude/skill-map.md`.
