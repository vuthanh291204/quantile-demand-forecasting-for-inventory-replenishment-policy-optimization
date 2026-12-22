# Dự báo phân vị ngày với lịch sử chung 1.000 ngày

Thí nghiệm chỉ dùng validation, giữ mô hình và kết quả gốc. Một thay
đổi được thử là giới hạn lịch sử vào cửa sổ ngày lịch chung, bảo đảm
mọi SKU đã bắt đầu bán và đóng góp cùng số mẫu tại mỗi mốc.

[Giao thức và lệnh chạy](../docs/common_window_quantile_validation.md),
[báo cáo đầy đủ](quantiles/common_window_validation/fb9c314c9fd94e3f84d47b959b8faeb5/report.md),
[biểu đồ](quantiles/common_window_validation/fb9c314c9fd94e3f84d47b959b8faeb5/comparison.png),
[metadata](quantiles/common_window_validation/fb9c314c9fd94e3f84d47b959b8faeb5/run_info.json).

## Thiết kế và kiểm tra dữ liệu

- Giữ 297 SKU; ngày bán dương đầu tiên muộn nhất là d_937.
- Cửa sổ danh nghĩa d_942–d_1941 gồm 1.000 ngày. Thí nghiệm chỉ nạp
  doanh số/giá đến d_1773; d_1941 chỉ là mốc lịch đã có trong cấu hình.
- Train đầu d_942–d_1605 gồm 664 ngày lịch. Giữ ngày bán 0 và warm-up
  trong cửa sổ; trước d_942 chỉ dùng xác nhận SKU đã bắt đầu bán.
- Các origin train vẫn căn lùi theo cutoff như bản gốc. Ở mốc đầu,
  origin nhỏ nhất d_989; đầu vào sớm nhất được dùng là d_961, nhãn
  d_990–d_1605. Có 22 khối/616 nhãn mỗi SKU, tổng 182.952 dòng, so
  với 387.856 dòng gốc. Không khẳng định mọi ngày trong 664 ngày
  đều trực tiếp trở thành nhãn; xem bảng audit.
- Mỗi mốc sau thêm một khối nhãn cho mọi SKU. Train mở rộng từ d_942,
  không trượt thành cửa sổ train cố định 664 ngày.
- Giữ nguyên 23 đặc trưng và cấu hình hiệu lực của LightGBM gốc:
  500 cây, seed 29, bốn luồng và q05/q50/q90/q95; không tuning.
- Phiên bản Python, LightGBM, NumPy và pandas khớp môi trường nguồn.
  Cùng 49.896 quan sát validation và scorer/cách gộp gốc.

## Kết quả

Pinball thấp hơn tốt hơn khi so cùng dữ liệu và mức phân vị. Trung
bình bốn mức dùng trọng số đều cho cả ba phương pháp.

| Chỉ số validation | Baseline 56 ngày | LightGBM gốc | LightGBM lịch sử chung |
|---|---:|---:|---:|
| Pinball q05 | 0,115688 | 0,113422 | 0,113422 |
| Pinball q50 | 0,755632 | 0,704293 | 0,694915 |
| Pinball q90 | 0,461175 | 0,455200 | 0,448691 |
| Pinball q95 | 0,318174 | 0,295940 | 0,297264 |
| Pinball trung bình | 0,412667 | 0,392214 | 0,388573 |
| Coverage khoảng danh nghĩa 90% | 93,6227% | 94,8693% | 94,5366% |
| Độ rộng trung bình | 5,111813 | 6,048985 | 5,901876 |
| Crossing | 0% | 4,7539% | 5,7439% |
| SKU coverage dưới 90% | 58/297 | 15/297 | 25/297 |

So LightGBM gốc, bản lịch sử chung:

- Giảm pinball trung bình **0,9282%**.
- Giảm pinball q50 **1,3315%**, q90 **1,4298%**; q05 bằng nhau,
  q95 tăng **0,4475%**.
- Khoảng hẹp hơn **2,4320%**, coverage giảm **0,3327 điểm phần trăm**.
- Crossing và số SKU có coverage dưới 90% tăng.

So baseline 56 ngày, pinball trung bình thấp hơn **5,8386%**.

## Nhận xét

Cách chuẩn bị dữ liệu theo cửa sổ chung cho cải thiện nhỏ về pinball
trung bình trên validation này. Chưa có cải thiện đồng thời mọi phân
vị và độ tin cậy từng SKU. Không dùng giảm độ rộng riêng lẻ làm bằng
chứng tốt hơn, nhất là khi số SKU phủ dưới 90% tăng.

Thay đổi này vừa rút ngắn lịch sử vừa cân bằng số mẫu giữa SKU. Thí
nghiệm chưa tách riêng hai nguyên nhân, chưa kiểm định ý nghĩa thống
kê và chưa đánh giá ngoài mẫu mới. Giới hạn chọn tập con ban đầu vẫn
giữ nguyên. Kết quả chưa được đưa vào demo hoặc phần đặt hàng.

## Kiểm tra thực thi

Run `fb9c314c9fd94e3f84d47b959b8faeb5` FINISHED, 24 model fits, 297 SKU,
sáu cửa sổ và 49.896 dự báo. Điểm LightGBM gốc tính lại khớp raw/clipped
summary đã lưu; 22 checksum nguồn giữ nguyên, 32 artifact đầu ra và
24 checkpoint/các bản sao MLflow đã đối chiếu. Nhóm mô tả từ train khớp
nhóm gốc. Đã đọc biểu đồ và kiểm tra bảng báo cáo.

Thời gian thí nghiệm **82,57 giây**, không gồm khởi động Python.
11 tests mới đạt; toàn repo **857 passed, 1 warning** trong 114,81 giây;
cảnh báo MLflow/SQLAlchemy cũ. Ruff đạt. Pytest cache tùy chọn bị tắt
vì quyền thư mục, không bỏ test.

[Biên bản kiểm tra](quantiles/common_window_validation_verification.json).

## Tái tạo kết quả

Run chạy lại `be5cd61034aa471e9d4e498361681630` FINISHED; output đã được
cung cấp và xác nhận. 22 nguồn khớp bản tham chiếu; 30/32 artifact
giống từng byte. Hai khác biệt chỉ là đường dẫn checkpoint theo run
mới và thời gian trong báo cáo. Cả 24 checkpoint và bản sao MLflow
khớp hash của mô hình tham chiếu. Dự báo và toàn bộ bảng điểm tái tạo
đúng; không nạp hoặc chấm test.

Lượt chạy lại mất 62,19 giây; 11 tests mới đạt trong 9,03 giây, toàn
repo 857 tests đạt trong 65,78 giây với một cảnh báo cũ.
[Biên bản đối chiếu và output](quantiles/common_window_validation_student_confirmation.json),
[báo cáo chạy lại](quantiles/common_window_validation/be5cd61034aa471e9d4e498361681630/report.md).
Các lần chạy cùng cấu hình này kiểm tra khả năng tái tạo, không phải
hai thí nghiệm độc lập để suy ra ý nghĩa thống kê.
