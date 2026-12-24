# 12 pha (slot) và công cụ cho từng pha

Bảng này là mặc định cho mọi dự án. Mỗi dự án có thể ghi đè trong `.claude/skill-map.md`.

Ký hiệu: **C** = công cụ chính, P = phụ (chỉ chạy khi cần), ⚙ = chế độ nền (hook, tự bật).

| # | Pha | Câu hỏi pha này trả lời | Công cụ mặc định |
|---|---|---|---|
| 0 | NỀN – Hạn chế phình code | "Có cần viết thêm code này không?" | ⚙ **ponytail** (mức `lite`/`full`/`ultra`/`off`) |
| 1 | NỀN – Nhớ qua phiên | "Lần trước đã làm gì, quyết định gì?" | ⚙ **claude-mem** (lịch sử phiên, luôn bật theo lựa chọn của người dùng, không đề xuất tắt) · **CLAUDE.md** (luật cố định, do người viết) |
| 2 | HIỂU CODE | "Codebase/tài liệu này có cấu trúc thế nào?" | **C** graphify (`/graphify .`, đọc `graphify-out/GRAPH_REPORT.md`) |
| 3 | LÀM RÕ YÊU CẦU | "Chính xác cần làm gì, tiêu chí xong là gì?" | **C** agent-skills `/spec` · P `interview-me`, `idea-refine` |
| 4 | LẬP KẾ HOẠCH | "Chia thành những lát nhỏ nào?" | **C** agent-skills `/plan` |
| 5 | HƯỚNG THIẾT KẾ | "Trông nó nên thế nào, gu gì?" | **C** design-taste-frontend · P frontend-design |
| 6 | DỰNG GIAO DIỆN | "Viết UI ra sao cho đẹp và đúng?" | **C** frontend-design · P agent-skills `frontend-ui-engineering` |
| 7 | NGUỒN COMPONENT | "Có component sẵn nào dùng được?" | **C** 21st MCP (`find` → `show`; hạn chế `create` vì tốn credit) |
| 8 | DỰNG LOGIC | "Viết phần không phải UI thế nào cho chắc?" | **C** agent-skills `/build` (incremental, TDD) |
| 9 | KIỂM TRA TRỰC QUAN | "Chạy lên trông có đúng không?" | **C** playwright-cli (chụp 1440px + 390px) · P agent-skills `browser-testing-with-devtools` |
| 10 | SOÁT UI / A11Y / TỐC ĐỘ | "Có vi phạm guideline, khả năng truy cập, hiệu năng?" | **C** web-design-guidelines · P `/a11y`, `/webperf`, 21st `check` |
| 11 | SOÁT CODE | "Code có lỗi, rủi ro, thừa không?" | Dọn code AI: **C** unslop (bản dọn code) · P agent-skills `/code-simplify` → Soát: **C** agent-skills `/agent-skills:review` · P `/ponytail-review`, `security-and-hardening` |
| 12 | CHỮ & NỘI DUNG | "Câu chữ có tự nhiên, không 'mùi AI'?" | Viết mới: **C** taste-copywriting (nếu có) hoặc Claude ở Chat · Làm sạch văn: chưa có công cụ (unslop đang cài là bản dọn code) |
| 13 | PHÁT HÀNH | "Đưa lên thế nào cho an toàn?" | **C** agent-skills `/ship`, `git-workflow-and-versioning` |

(Pha 0–1 là chế độ nền nên đánh số riêng; 12 pha làm việc là 2–13.)

## Cách nhận diện pha của một công cụ mới

Đọc mô tả công cụ và tìm động từ chính:

| Mô tả có các từ… | Thường thuộc pha |
|---|---|
| map, graph, index, explore, understand codebase | 2 HIỂU CODE |
| memory, remember, context across sessions, hook SessionStart | 1 NỀN – Nhớ |
| spec, requirements, interview, PRD, clarify | 3 LÀM RÕ |
| plan, tasks, breakdown, roadmap | 4 KẾ HOẠCH |
| taste, aesthetic, style, design direction, brand | 5 HƯỚNG THIẾT KẾ |
| UI, component, frontend, layout, Tailwind, React | 6 DỰNG UI hoặc 7 NGUỒN COMPONENT (nếu là thư viện/marketplace) |
| implement, TDD, refactor, API | 8 DỰNG LOGIC |
| browser, screenshot, e2e, Playwright, DevTools | 9 KIỂM TRA TRỰC QUAN |
| audit, accessibility, WCAG, lint UI, performance, Lighthouse | 10 SOÁT UI |
| review, diff, PR, security, simplify | 11 SOÁT CODE |
| writing, prose, copy, humanize, tone | 12 CHỮ |
| slop, cleanup AI code, redundant comments, dead code | 11 SOÁT CODE (bước dọn) |
| deploy, CI/CD, release, changelog, git | 13 PHÁT HÀNH |
| minimal, lean, over-engineering, restraint | 0 NỀN – Hạn chế |

Nếu công cụ phủ nhiều pha (ví dụ bộ agent-skills), ghi nó vào từng pha với vai trò riêng, đừng coi là một khối.

## Bộ agent-skills (Addy Osmani) – tra nhanh

Lệnh: `/spec` `/plan` `/build` (`/build auto` = tự lập kế hoạch và làm hết sau một lần duyệt) `/test` `/constraints` `/agent-skills:review` `/webperf` `/a11y` `/code-simplify` `/ship`.

Skill `using-agent-skills` là bộ định tuyến riêng của gói này. Thứ tự ưu tiên: skill-conductor chọn **pha**, sau đó trong các pha 3, 4, 8, 11, 13 để using-agent-skills chọn skill con.

## Skill có sẵn ở Chat (claude.ai), không cần cài

Ở Chat, những pha cần chạy lệnh (2, 7, 9, 13) không làm được. Chat hợp với pha 3 (làm rõ yêu cầu), 5 (bàn hướng thiết kế bằng lời), 12 (viết nội dung) và review ảnh chụp màn hình.
