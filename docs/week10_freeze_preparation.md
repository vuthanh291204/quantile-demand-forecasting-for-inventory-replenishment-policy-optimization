# Tuần 10, bước 4A — Chuẩn bị hồ sơ khóa lựa chọn trước test

Mục 3 đã commit **`2a7352d` — `Document validation conclusions and
preregister inventory test freeze plan`**. [Kết luận validation](../reports/week10_validation_conclusions.md)
và [kế hoạch 4A/4B/4C](week10_freeze_plan.md) phân biệt rõ phần
đã làm và phần còn thiếu. Trial 2 đã commit `af8d57e` sau xác nhận.

## Phạm vi bước này

Đây là **hồ sơ khóa dự kiến**, chưa hoàn tất đóng băng toàn bộ.
Chỉ đọc doanh số/giá tới d_1773, không đọc nhãn test; kiểm tra hash
cả file để truy vết không phải dùng nhãn test. Lịch M5 được kiểm
tra tới d_1962 theo giả định calendar/sự kiện đã biết.

Code bước này:

- Kiểm tra checksum nguồn tuần 9, source calibration tuần 6,
  code/cấu hình mô hình không đổi và phiên bản thư viện số học.
- Chạy lại đủ **96.228 đường ứng viên validation** từ các ngưỡng
  lưu cho L=3/7/14; mọi số liệu bảng ứng viên phải khớp chính xác
  nguồn. Lựa chọn độc lập cơ sở phải khớp cả bảng tuần 6.
- Chọn min chi phí đạt mục tiêu trong từng họ trên toàn validation
  cho đủ 81 kịch bản; giữ rõ không nhu cầu/không ứng viên đạt.
  Tham số và candidate_id không khuyến nghị để null, không chuyển
  cấu hình rẻ nhất của ca không nhu cầu thành khuyến nghị hợp lệ.
- Tính tồn đầu, giá và r/Q cố định test bằng quá khứ tới d_1773.
  Khóa cả 117 hash code/cấu hình hiện tại và nguồn đầu vào; không
  dùng combined hoặc biên mới làm quy tắc đã chứng minh tốt hơn.
- Ghi rõ `fresh_training_reproduced: False`, `ready_for_test: False`.
  Replay bằng dự báo lưu chưa phải chạy lại việc huấn luyện từ đầu.

## Cách hiểu nhóm và số đếm

Hồ sơ có **72.171 dòng = 81 kịch bản × 297 SKU × ba họ**. Trong
đó 67.014 dòng có cấu hình đạt mục tiêu trên validation; đây là
các lượt lặp của cùng tập SKU, không phải 67.014 sản phẩm độc lập
hoặc bảo đảm tương lai sẽ đạt mục tiêu.

Ở cơ sở, số có lựa chọn trong fixed/historical/quantile là
**270/279/291**; mỗi họ có sáu ca validation không nhu cầu, số
chưa có ứng viên đạt tương ứng **21/12/0**. Nhóm có lựa chọn ở cả
ba họ có 270 SKU. Nhóm này khác 264 SKU ghép đúng cùng lượng đáp
ứng của tuần 8/9: cùng có cấu hình đạt mục tiêu chưa đồng nghĩa
cùng mức đáp ứng thực tế. Test sẽ giữ nhóm xác định từ validation,
không bỏ các ca test không đạt hoặc chọn lại tham số bằng test.

`test_initial_state.csv` có 891 dòng = ba L × 297 SKU. Tồn đầu và
giá dùng chung giữa chính sách trong cùng SKU/L; pipeline đầu 0.
Đây vẫn là giả định, không phải tồn hoặc giá vốn thực của Walmart.
Giá bán dùng tại d_1773; r/Q tính từ W/k/bù đã chọn và cố định trong test.

## Lệnh sinh viên xác nhận 4A

Từ gốc repo, `.venv` đã kích hoạt:

```powershell
python -m src.simulation.run_experiment_freeze
python -m pytest tests/test_experiment_freeze.py -q
python -m pytest -q
```

Kỳ vọng FINISHED: 297 chuỗi, 81 kịch bản, **72.171 frozen choices**,
**96.228 replayed paths**, `Base selection reproduced: True`.
Ba cờ fresh training/ready for test/test labels loaded đều False
đúng phạm vi bước này; không phải lỗi cần sửa thành True.

Mở `report.html` theo đường dẫn output, xem bảng cơ sở và trạng
thái chưa sẵn sàng chạy test. Gửi output ba lệnh cùng xác nhận
xem được báo cáo; sau đối chiếu mới commit 4A và làm 4B.

Mỗi lần chạy tạo run mới, không ghi đè nguồn. Chưa cần chạy lại
trial 1/2, batch độ nhạy hoặc mở MLflow. Chưa mở test, huấn luyện
mới hoặc tạo tag cuối ở lệnh 4A.

## Kiểm tra cục bộ, chờ sinh viên

Run **`e9fe0b01221a41a6808d6ee1e5a00a7e`** FINISHED:
[HTML](../reports/simulation/week10_freeze/e9fe0b01221a41a6808d6ee1e5a00a7e/report.html),
[manifest](../reports/simulation/week10_freeze/e9fe0b01221a41a6808d6ee1e5a00a7e/freeze_manifest.json).

12 tests mới đạt; Ruff đạt trên ba file code/test mới. Toàn repo
**772 passed, 1 warning in 113.11s**; cảnh báo SQLAlchemy/MLflow
cũ. Kiểm tra cục bộ tắt plugin cache pytest vì quyền cache trong
sandbox, không bỏ test.

Tests có ví dụ tính tay cho tồn đầu, r/Q và giá; giữ ca không
khuyến nghị, từ chối nhãn sau cutoff/giá không hợp lệ, thiếu hoặc
trùng dòng, sai tham số kịch bản, mất điều kiện chung giữa các
chính sách và từ chối tự biến stage 4A thành ready for test.

Đã đối chiếu 126 checksum artifact, 117 hash code/cấu hình hiện
tại, bảy liên kết HTML và hai bảng; đúng đủ coverage, nhóm và các
cờ phạm vi. Chỉ kiểm tra cấu trúc HTML, chưa ghi nhận agent xem
bố cục qua trình duyệt hoặc sinh viên đã chạy/xem bước 4A.
[Biên bản kiểm tra cục bộ](../reports/simulation/week10_freeze_verification.json).

## Bước tiếp sau xác nhận/commit

4B chạy fresh training validation trong cache riêng để kiểm tra
tái tạo mô hình/dự báo và quyết định, giữ lịch sử cũ. Nếu đạt và
đã ghi nhận đúng commit/code hash, mới chuyển 4C test tồn kho từ
tham số khóa. Kết luận cuối, tag và báo cáo Mốc 3 còn ở phía sau;
chưa tự coi checkbox tiến độ là nghiệm thu các phần này.

## Sinh viên xác nhận 4A

Ngày 26/11/2026: run `efd45220cfcd4f38a6b6780a2db19d4e` FINISHED,
đúng nguồn/số đếm và phạm vi. **126 artifact khớp từng byte** bản
tham chiếu, base selection reproduced True; fresh training/ready
for test/test labels loaded vẫn False. Sinh viên xác nhận xem
được báo cáo; không suy ra đã làm thêm kiểm tra thủ công.
12 tests mới đạt (2,31 giây), toàn repo **772 passed, 1 warning
in 66.14s**; cảnh báo SQLAlchemy/MLflow cũ.

[Biên bản xác nhận riêng](../reports/simulation/week10_freeze_student_confirmation.json).
Giữ nguyên metadata lúc xuất. Chốt 4A để commit tiếng Anh trước
khi triển khai 4B fresh training validation; chưa mở test tồn kho.

4A đã commit **`e40e029` — Freeze validation policy choices and pre-test
inventory state**. Tiếp theo là [giao thức 4B](week10_reproduction_protocol.md)
và [lệnh xác nhận 4B](week10_reproduction.md); nguồn 4A giữ nguyên.
