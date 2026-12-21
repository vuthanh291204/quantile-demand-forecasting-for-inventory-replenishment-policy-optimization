# Đối chứng cho dự báo phân vị doanh số từng ngày

## Giao thức trước khi chạy

Theo yêu cầu sinh viên: chỉ bổ sung đối chứng cho dự báo ngày tuần 4.
Không thay mô hình, dự báo, demo hoặc thí nghiệm tồn kho đã lưu.

- Baseline duy nhất: phân vị thực nghiệm q05/q50/q90/q95 từ **56 ngày
  lịch kết thúc tại mốc dự báo**, tính riêng từng sản phẩm–cửa hàng.
- Giữ ngày bán 0; loại ngày đóng cửa 25/12 theo cấu hình của dự án.
  Không lấy thêm ngày ngoài cửa sổ để bù ngày đóng cửa.
- Dùng `numpy.quantile(method="linear")`, giữ số thực không âm.
  Không phân biệt thứ trong tuần hoặc bước dự báo: bốn giá trị được giữ
  cố định suốt 28 ngày; chỉ cập nhật khi chuyển mốc tiếp theo.
- Không tìm cửa sổ lịch sử tốt nhất, không hiệu chỉnh bằng điểm test.
  56 ngày và cách nội suy đã được chốt trước lượt đối chiếu này.
- LightGBM lấy nguyên dự báo tuần 4: validation run
  `6677b9628294457fb1a3df04056875d1`, test run
  `6bb24de09d644f58bbaa63ab0a608ad2`. Không fit hoặc sửa dự báo cũ.
- Cả hai phương pháp dùng cùng 297 SKU, cùng sáu mốc 28 ngày mỗi tập,
  cùng quy ước loại ngày đóng cửa khi chấm. Phần lịch sử của baseline
  không dùng quan sát sau mốc dự báo. Quan sát đã xảy ra ở cửa sổ trước
  được phép dùng khi chuyển sang cửa sổ sau.
- Tái sử dụng scorer gốc: từng SKU/cửa sổ → trung bình đều các cửa sổ
  trong SKU → trung bình/trung vị đều qua SKU. Giữ trọng số đều của
  cửa sổ test có 27 ngày được chấm và các cửa sổ 28 ngày còn lại.
- Chỉ số chính đối chiếu là pinball loss tại từng mức phân vị. Báo thêm
  trung bình bốn pinball loss (trọng số đều), coverage/độ rộng khoảng
  q05–q95 danh nghĩa 90%, crossing, tỷ lệ ở từng đầu mút và số SKU
  coverage dưới 90%. Không coi coverage càng cao hoặc khoảng càng hẹp
  là luôn tốt hơn; không dùng pinball khác mức để xếp hạng phân vị.
- Nhóm thấp/vừa/cao chỉ dùng thống kê train, chia 99 SKU/nhóm như tuần 4.
  Kết quả nhóm là mô tả, không dùng chọn mô hình hoặc tham số theo test.
- Test đã được xem: đây là **đối chiếu bổ sung hồi cứu**, không phải
  holdout mới. Một baseline đơn giản chưa đại diện mọi phương pháp
  dự báo khoảng; kết quả không phải đánh giá hiệu quả đặt hàng.

## Chạy và xác nhận

Từ gốc repo, kích hoạt `.venv` rồi chạy:

```powershell
python -m src.evaluation.compare_quantile_baseline
python -m pytest tests/test_quantile_baseline_comparison.py -q
python -m pytest -q
```

Script chỉ đọc dữ liệu đã xử lý và nguồn dự báo/điểm cũ; không tạo
MLflow run. Mỗi lần tạo UUID mới tại
`reports/quantiles/baseline_comparison/<RUN_ID>/`, có `report.md`, CSV,
dự báo baseline, giao thức và checksum truy vết. Kiểm tra điểm LightGBM
tính lại khớp summary gốc và checksum đầu vào giữ nguyên trước/sau.
Thư mục lỗi giữ `status=FAILED`, không ghi đè lần trước.

Gửi output ba lệnh và xác nhận đã đọc `report.md`. Theo AGENTS.md,
chờ xác nhận trước khi commit tiếng Anh; chưa chuyển sang đầu mục khác.
