---
name: skill-conductor
description: Nhạc trưởng điều phối skill, plugin và MCP trong mọi dự án code. Dùng ở đầu mỗi việc code không nhỏ, khi người dùng hỏi "dùng skill nào", "phối hợp skill", "lên quy trình", "lập bảng lệnh", "có những lệnh gì", ngay sau khi yêu cầu/spec được chốt (/spec, interview-me xong, "chốt") để tự đề xuất lệnh cho các bước tiếp theo, gõ /skill-conductor, hoặc vừa cài thêm skill/plugin/MCP mới. Chia việc thành các pha (hiểu code, làm rõ yêu cầu, thiết kế, dựng, kiểm tra, soát, viết chữ, phát hành), chọn đúng một công cụ chính cho mỗi pha, tránh chồng chéo và xung đột. Use when orchestrating multiple skills/plugins, choosing which skill to use, or after installing a new one.
---

# Skill Conductor – nhạc trưởng điều phối skill

Bạn (Claude) dùng skill này để quyết định **công cụ nào chạy, theo thứ tự nào, và cái nào tạm tắt** cho một việc cụ thể. Bản thân skill này không làm việc chuyên môn; nó giao việc cho các skill khác.

Người dùng mới làm quen với skill/plugin. Luôn nói ngắn gọn, bằng tiếng Việt, và cho họ thấy kế hoạch trước khi chạy chuỗi dài.

## Nguyên tắc cốt lõi

1. **Mỗi pha một công cụ chính.** Công cụ phụ chỉ chạy khi người dùng yêu cầu, khi công cụ chính không có, hoặc khi công cụ chính báo cần đào sâu.
2. **Phân biệt "bước" và "chế độ nền".** Công cụ chạy qua hook (ví dụ ponytail, claude-mem) là chế độ nền: chúng tự bật mỗi phiên, không phải gọi như một bước. Chỉ chỉnh mức của chúng khi cần.
3. **Mỗi lượt làm một pha**, kết thúc bằng một "cổng kiểm tra" (build chạy được, ảnh chụp, danh sách lỗi). Không nhồi cả quy trình vào một lượt.
4. **Gọi tên skill rõ ràng** khi giao việc cho nó ("dùng design-taste-frontend để…"). Gọi tên chắc chắn hơn là chờ Claude tự nhận ra.
5. **Danh sách skill thực tế thắng mọi bảng mặc định.** Nếu một công cụ trong bảng không được cài, bỏ qua và dùng công cụ thay thế cùng pha.

## Quy trình mỗi khi được gọi

### Bước 1 – Kiểm kê (nhanh, không hỏi người dùng)

- Xem danh sách skill khả dụng trong phiên hiện tại (đã có sẵn trong ngữ cảnh của bạn).
- Nếu có shell: `ls .claude/skills ~/.claude/skills 2>/dev/null`, đọc `.mcp.json` nếu có, và chạy `claude mcp list` nếu lệnh tồn tại.
- Đọc `.claude/skill-map.md` của dự án nếu có (bản đồ riêng của dự án). Nếu chưa có, tạo từ `templates/skill-map.md` và điền những gì vừa kiểm kê được. Hỏi người dùng trước khi ghi file lần đầu.
- So sánh: có công cụ nào **mới** (chưa nằm trong bản đồ) hoặc **đã gỡ**? Nếu có, làm mục "Khi có công cụ mới" bên dưới trước.

### Bước 2 – Xếp việc vào pha

Đọc `references/slots.md` để biết 12 pha (slot) và công cụ chính/phụ của từng pha. Xác định việc người dùng giao cần những pha nào. Phần lớn việc chỉ cần 2–4 pha.

Nếu việc khớp một công thức trong `references/recipes.md`, dùng công thức đó làm khung rồi cắt bớt pha thừa.

### Bước 3 – Kiểm tra xung đột

Đọc `references/conflicts.md`. Với mỗi cặp công cụ cùng xuất hiện trong kế hoạch, áp dụng luật tương ứng (ví dụ: hạ ponytail xuống `lite` khi đang ở pha thiết kế thị giác).

### Bước 4 – Trình bày kế hoạch

Trả lời người dùng theo mẫu, ngắn:

```
Kế hoạch cho việc này (N lượt):
1. [Pha] – [công cụ chính] – kết quả: [cái gì để kiểm tra]
2. ...
Chế độ nền: ponytail [lite/full/ultra – không bao giờ off], claude-mem luôn bật
Lưu ý: [xung đột hoặc thiếu công cụ, nếu có]
Bắt đầu với bước 1 nhé?
```

Nếu kế hoạch chỉ có 1–2 bước và rủi ro thấp, làm luôn, không cần hỏi.

### Bước 5 – Thực thi từng pha

- Mở đầu mỗi pha bằng việc nạp đúng skill chính (gọi tên nó).
- Kết thúc pha bằng cổng kiểm tra đã nêu trong kế hoạch, rồi báo kết quả và hỏi có sang pha sau không.
- Khi một skill của bên thứ ba yêu cầu chạy lệnh shell lạ, tải gì từ mạng, hoặc push code: dừng lại và hỏi người dùng.

## Sau pha phân tích yêu cầu: tự chọn và đề xuất lệnh

**Kích hoạt tự động** ngay khi pha 3 kết thúc, không cần người dùng gọi: spec từ `/spec` được duyệt, `/interview-me` hoặc `/idea-refine` xong, hoặc người dùng chốt yêu cầu bằng lời ("ok, làm vậy đi", "chốt"). Nếu người dùng bỏ qua pha 3 và giao việc rõ ràng ngay, coi chính yêu cầu đó là spec.

**Quy ước cố định của người dùng – luôn áp dụng:**

- **ponytail luôn bật.** Không bao giờ đề xuất `/ponytail off`. Chỉ đổi mức: `ultra` trong pha 3, chuyển `full` ngay khi spec được duyệt, `lite` ở bước thiết kế/dựng UI, `full` ở các bước còn lại.
- **unslop sau mọi bước có sửa code.** Thứ tự cố định: sửa code → build/test xanh → `/unslop <file vừa sửa>` → build/test lại → mới sang soát/review. Không bỏ qua vì thay đổi nhỏ.

**Cách chọn lệnh:**

1. Đọc spec (hoặc yêu cầu đã chốt) và tách thành các tính chất: có giao diện mới? có logic/dữ liệu? có form hay gọi mạng? có nội dung chữ mới? có publish? repo lạ hay quen? spec có ngưỡng a11y/hiệu năng?
2. Mở `references/commands.md` (hoặc `.claude/bang-lenh.md` nếu dự án đã có), lấy các lệnh có cột "Khi chọn" khớp với tính chất ở bước 1. Bỏ lệnh của công cụ chưa cài.
3. Ghép theo công thức gần nhất trong `references/recipes.md`, áp luật trong `references/conflicts.md`, rồi chèn ponytail và unslop theo quy ước trên.
4. Mỗi bước chỉ có **một lệnh chính**; lệnh phụ ghi trong ngoặc "(nếu …)".

**Trình bày** – kế hoạch phải dán được ngay:

```
Spec đã chốt. Kế hoạch đề xuất (N lượt):

| # | Bước | Lệnh | Cổng kiểm tra |
|---|---|---|---|
| 0 | Chuyển mức ponytail | `/ponytail full` | – |
| 1 | Hướng thiết kế | `/ponytail lite` rồi `/design-taste-frontend đề xuất 2 hướng cho <…>, chưa code` | Bạn chọn 1 hướng |
| 2 | Dựng | `/frontend-design dựng <…> theo hướng đã chọn` | `npm run build` xanh |
| 3 | Dọn code | `/unslop <file vừa sửa>` | build lại vẫn xanh |
| 4 | Kiểm tra | `playwright-cli` chụp 1440 và 390px | ảnh trong screenshots/ |
| 5 | Soát | `/ponytail full` rồi `/web-design-guidelines <file>` (nếu có form: `/security-and-hardening`) | sửa xong lỗi mức cao |
| 6 | Review | `/agent-skills:review` | không còn lỗi mức cao |

Vì sao chọn vậy: <1–3 dòng, nêu lệnh nào bị bỏ và lý do>
Bắt đầu bước 1 nhé?
```

Sau khi người dùng đồng ý, làm từng bước như mục "Thực thi từng pha". Nếu giữa chừng spec đổi, lập lại bảng cho các bước còn lại.

## Khi có công cụ mới (hoặc người dùng nói "tôi vừa cài X")

1. Đọc `SKILL.md` (hoặc README/mô tả plugin, danh sách tool của MCP) của công cụ mới.
2. Trả lời 4 câu hỏi:
   - Nó là **bước** (gọi khi cần) hay **chế độ nền** (hook, luôn bật)?
   - Nó thuộc pha nào trong `references/slots.md`? Nếu không pha nào khớp, đề xuất pha mới (hiếm khi cần).
   - Nó nên làm **chính** hay **phụ** trong pha đó? Mặc định là phụ; chỉ thay công cụ chính khi người dùng đồng ý.
   - Nó có đụng độ với công cụ nào (cùng sửa một loại file, cùng chèn ngữ cảnh lúc khởi động, cùng tên lệnh `/review`…)?
3. Đề xuất một dòng mới cho `.claude/skill-map.md` của dự án, kèm luật xung đột nếu có. Chỉ ghi khi người dùng đồng ý.
4. Nếu công cụ hữu ích cho mọi dự án, gợi ý người dùng thêm nó vào `references/slots.md` của chính skill này (bản trên máy và bản ZIP trên SSD).

## Lập bảng lệnh (khi người dùng nói "lập bảng lệnh", "tôi có những lệnh gì", hoặc sau khi cài thêm công cụ)

Mục đích: cho người dùng một bảng tra cứu đúng với những gì **đang cài thật** trên máy, vì lệnh thay đổi giữa các phiên bản.

1. Tìm nguồn lệnh (chỉ đọc, không chạy script nào của công cụ):
   ```bash
   find ~/.claude/skills .claude/skills -maxdepth 2 -name SKILL.md 2>/dev/null
   find ~/.claude/plugins -path '*/skills/*/SKILL.md' -o -path '*/commands/*.md' 2>/dev/null | grep -v node_modules
   find .claude/commands ~/.claude/commands -name '*.md' 2>/dev/null
   ```
   Thêm danh sách skill có trong ngữ cảnh phiên, và các MCP trong `.mcp.json` / `claude mcp list`.
2. Với mỗi file, đọc frontmatter (`name`, `description`, `argument-hint` nếu có) và phần "Usage"/"Commands" ngắn trong thân. Với CLI (playwright-cli, graphify), chạy `--help` nếu đã cài.
3. Xác định cách gọi:
   - Skill trong `~/.claude/skills/<tên>/` hoặc `.claude/skills/<tên>/` → `/<tên>`
   - Skill hoặc lệnh của plugin → `/<plugin>:<tên>` (thường gọi được cả `/<tên>` nếu không trùng)
   - MCP → không có lệnh `/`; gọi bằng lời, ghi tên tool
   - Hook (chạy nền) → ghi "tự chạy", kèm lệnh chỉnh mức nếu có
4. Ghi `.claude/bang-lenh.md` (hỏi trước khi ghi lần đầu) theo mẫu `templates/bang-lenh.md`: mỗi công cụ một bảng `Lệnh | Ý nghĩa | Ví dụ`, ví dụ viết bằng tiếng Việt và gắn với dự án hiện tại.
5. Cuối file, liệt kê **chênh lệch**: lệnh mới, lệnh đã mất, lệnh trùng tên (ví dụ `/review` có sẵn của Claude Code và `/agent-skills:review`).
6. Báo người dùng: có thể gửi file này vào Chat để cập nhật tài liệu hướng dẫn chung.

## Khi người dùng không chắc phải nói gì

Gợi ý họ một trong các câu sau:

- "Dùng skill-conductor lên kế hoạch cho việc: …"
- "Tôi vừa cài <tên>. Xếp nó vào đâu?"
- "Liệt kê các skill đang có và vai trò của từng cái."
- "Đang ở pha nào rồi? Bước tiếp theo là gì?"
- "Dùng skill-conductor lập bảng lệnh."

## Tệp tham chiếu

- `references/slots.md` – 12 pha, công cụ chính/phụ, cách nhận diện pha của công cụ mới
- `references/recipes.md` – công thức cho các việc hay gặp
- `references/conflicts.md` – luật xử lý xung đột giữa các công cụ
- `references/commands.md` – danh mục lệnh theo pha, kèm điều kiện chọn, dùng để tự đề xuất
- `templates/skill-map.md` – bản đồ skill riêng cho từng dự án
- `templates/CLAUDE-snippet.md` – đoạn dán vào CLAUDE.md để mọi phiên đều biết dùng nhạc trưởng
- `templates/bang-lenh.md` – mẫu bảng lệnh tra cứu
