# Luật cho dự án dữ liệu, thống kê, ML

Tên tầng, cột kỹ thuật và ngưỡng dung lượng dưới đây là mặc định. Giá trị trong `docs/02-xac-nhan.md` thắng.

## Pipeline
- Tầng dữ liệu: raw (giữ nguyên trạng), bronze, silver, gold. Tên `snake_case`.
- Cột kỹ thuật: `ingest_ts`, `source_system`, `batch_id`. Dữ liệu có hiệu lực theo thời gian thêm `valid_from`, `valid_to`.
- Nạp lại được (idempotent): chạy hai lần cho cùng kết quả. Thay dòng theo `batch_id`, không nối thêm.
- Schema khai báo ở một nơi; data dictionary và truy vết sinh từ đó.
- Giá trị bất thường thì gắn cờ và kiểm tra, không lặng lẽ xóa. Dữ liệu sai thì nạp batch mới, không sửa từng dòng.
- Script kiểm tra: số dòng, khóa trùng, khóa ngoại hỏng, null ngoài dự kiến, khoảng giá trị. Có lỗi thì thoát mã 1.
- Logic nằm trong `src/`; `scripts/` chỉ gọi; notebook chỉ để khám phá và vẽ.
- Không commit dữ liệu. Trước khi tải hoặc ghi vượt ngưỡng đã chốt (mặc định 200 MB), nêu ước lượng và hỏi.

## Tái lập
- Mọi bước ngẫu nhiên dùng seed cố định và lưu seed cùng kết quả.
- Khóa phiên bản thư viện bằng lockfile.
- Ước lượng RAM và dung lượng trước khi chạy nặng; vượt ngưỡng thì chia batch.

## Thống kê và mô hình
- Không nhìn trước tương lai: ước lượng tại thời điểm t chỉ dùng dữ liệu tới t.
- Chia tập theo cấu trúc dữ liệu: theo thời gian với chuỗi thời gian, theo khối với dữ liệu không gian. Không chia ngẫu nhiên khi các dòng phụ thuộc nhau.
- Không lấy giá trị nội suy hoặc dự báo làm nhãn huấn luyện.
- Cửa sổ chồng lấn làm kiểm định quá tự tin; chỉ báo cáo mô tả.
- So với một baseline đơn giản và nêu độ bất định, không chỉ một con số.
