# Chuẩn hóa dữ liệu cho dự báo phân vị ngày trên cửa sổ chung

## Phạm vi

Dùng [thiết kế cửa sổ 1.000 ngày](common_window_quantile_validation.md).
Từ d_942 trở đi, 297 chuỗi đều đã có giao dịch. Trước d_942 chỉ xác nhận điều
kiện này. Train ban đầu kéo dài 664 ngày tới d_1605 rồi mở rộng mỗi 28 ngày.
Sáu đợt validation liên tiếp từ d_1606 đến d_1773. Không đọc nhãn hoặc giá
test để học, đánh giá hoặc lựa chọn mô hình. Không thay đổi demo hay mô hình
phân vị tổng.

Giữ nguyên mốc học, đủ 28 nhãn thật cho mỗi mốc, stride 28, lịch đã biết,
giá tại mốc và cấu hình LightGBM của
[E0](../reports/quantiles/common_window_validation/be5cd61034aa471e9d4e498361681630/report.md).
Mỗi phương pháp mới huấn luyện 4 mô hình riêng q05, q50, q90, q95 ở từng
đợt, mỗi mô hình 500 cây, seed 29. Không tìm siêu tham số.

## Hai phép biến đổi độc lập

| Mã | Đặc trưng | Nhãn học | Trả về đơn vị gốc |
|---|---|---|---|
| E0 | 23 cột gốc | y | Dùng lại dự báo đã lưu |
| E1 | Chuẩn hóa 6 cột lượng bán và thêm sales_scale | y / s | Nhân với s của mốc dự báo |
| E2 | 23 cột gốc | log1p(y) | expm1 của dự báo |

Ở E1, s = max(1, trung bình lượng bán trong 28 ngày lịch tính đến hết mốc).
Trung bình giữ ngày bán 0 và bỏ ngày đóng cửa. Tính riêng cho từng SKU,
từng mốc học và mốc dự báo. Giữ cùng một s cho 28 bước từ một mốc. Chia
lượng bán tại mốc, ba lag 7/14/28 và hai trung bình 7/28 cho s. Giữ nguyên
giá, định danh, lịch, sự kiện và horizon. Vì thêm s, kết quả E1 phản ánh
cả phép đổi thang đo và thông tin quy mô. Khi s = 1, phép chia không thay
đổi giá trị. E2 chỉ biến đổi nhãn, giữ được nhãn 0.

## Đánh giá

Kiểm tra SHA-256 các nguồn E0 dùng trong thí nghiệm trước và sau chạy.
Đối chiếu ngày nhãn và số mẫu với bảng kiểm tra E0. Chấm lại dự báo E0
bằng cùng cách chấm với E1 và E2, kiểm tra độ khớp của các chỉ số chính
với sai số tuyệt đối tối đa 1e-12.

Sau quy đổi, chặn âm về 0, không làm tròn và không sắp lại phân vị.
Tính điểm từng SKU từng đợt, lấy trung bình các đợt trong SKU, sau đó
trung bình đều các SKU. Chỉ số chính là pinball trung bình đều bốn mức
trên đơn vị bán gốc. MAE của q50 bằng hai lần pinball q50. Đọc thêm độ phủ
q05–q95, độ rộng, tỷ lệ đảo thứ tự và số SKU có độ phủ dưới 90%.

Chia lại ba nhóm 99 SKU theo trung bình ngày mở cửa từ d_942 đến d_1605,
giữ cả ngày bán 0 đầu cửa sổ, phá hòa bằng mã SKU. Dùng chung các nhóm này
cho cả ba phương pháp. Do khác giai đoạn tính mức bán, bảng nhóm ở đây có
thể khác bảng nhóm E0 đã công bố. Nhóm chỉ dùng để phân tích sau dự báo.

## Chạy lại

Cần dữ liệu M5 đã xử lý khớp nguồn E0 và môi trường của dự án.

```powershell
python -m pytest tests/test_quantile_scaling.py -q -p no:cacheprovider
python -m src.evaluation.run_quantile_scaling
```

Mỗi lần chạy tạo một thư mục mới dưới `reports/quantiles/scaling_validation/`
theo mã MLflow. `report.md` và `summary.csv` tổng hợp điểm. Các tệp
`by_sku.csv`, `by_group.csv`, `by_window.csv` và `by_horizon.csv` cho phép
xem theo chuỗi, nhóm, đợt và bước dự báo. Hai tệp Parquet lưu dự báo thô
đã đổi về đơn vị gốc và dự báo chặn âm. `timing.csv` đo thời gian chuẩn bị
đầu vào mô hình, học, dự báo và lưu cây, không bao gồm tạo bảng lịch sử
hoặc chấm điểm. `models.csv` chứa đường dẫn tương đối từ
`mlruns/scaling_models/<run_id>/` và SHA-256 của 48 mô hình. Thư mục này
còn lưu danh sách mã phân loại từng lần học.
