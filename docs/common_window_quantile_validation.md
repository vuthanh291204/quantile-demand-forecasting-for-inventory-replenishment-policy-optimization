# Dự báo phân vị ngày với cửa sổ lịch sử chung 1.000 ngày

## Giao thức thí nghiệm

Thử cách chuẩn bị dữ liệu theo một cửa sổ ngày lịch chung, bảo đảm mọi
sản phẩm đã bắt đầu bán trước ngày đầu cửa sổ. Chỉ huấn luyện/chấm
validation; không nạp doanh số hoặc giá test. Không chọn tham số theo
test hoặc thay các kết quả, mô hình và demo hiện có.

- Giữ nguyên 297 SKU. Cửa sổ chung là 1.000 ngày kết thúc ở mốc lịch
  d_1941 đã cố định trong cấu hình chia tập, tức **d_942–d_1941**.
  Mốc d_1941 dùng để xác định ngày bắt đầu, không dùng nhãn test.
- Dùng dữ liệu trước d_942 để kiểm tra tất cả SKU đã có doanh số dương;
  không dùng giá trị trước d_942 để tạo đặc trưng hoặc nhãn huấn luyện
  mới. Ngày bán dương đầu tiên là đại diện ngày bắt đầu bán theo giả
  định cũ, không khẳng định ngày ra mắt thật của sản phẩm.
- Bản train ban đầu có d_942–d_1605: 664 ngày lịch. Giữ ngày bán 0 sau
  khi sản phẩm đã bắt đầu bán; không tìm lại ngày bắt đầu bán từ lần
  bán dương đầu tiên bên trong cửa sổ đã cắt.
- Cùng 23 đặc trưng và toàn bộ cấu hình mô hình hiệu lực từ validation
  LightGBM gốc `6677b9628294457fb1a3df04056875d1`: q05/q50/q90/q95,
  500 cây, seed 29, bốn luồng, horizon 28 và stride 28. Không tuning.
- Tạo lag/rolling riêng từng SKU; warm-up nằm hoàn toàn trong cửa sổ
  chung. Lag 28 tại origin t chỉ hợp lệ khi t−28 >= d_942. Rolling dùng
  ngày lịch và loại ngày đóng cửa khỏi trung bình như bản gốc.
- Mốc origin huấn luyện vẫn căn lùi từ cutoff với stride 28 như gốc;
  chỉ bỏ các mốc không đủ warm-up chung. Không thêm mốc hoặc nhãn mới
  để bù. Mỗi SKU phải có đúng cùng danh sách origin và horizon 1–28.
- Nhãn là doanh số thật từng ngày t+h, kết thúc không muộn hơn cutoff.
  Lịch/sự kiện/SNAP tương lai biết trước là giả định cũ; giá tương lai
  giữ ở mức tại origin. Không đưa nhãn tương lai vào đặc trưng.
- Sáu cửa sổ validation d_1606–d_1773 giữ nguyên. Huấn luyện mở rộng
  từ d_942 tới từng cutoff; không phải cửa sổ train trượt 664 ngày.
- So ba phương pháp trên cùng ngày/SKU: LightGBM lịch sử chung,
  LightGBM gốc đã lưu, phân vị thực nghiệm 56 ngày đã định nghĩa trước.
  Baseline 56 ngày nằm trọn trong cửa sổ mới ở mọi mốc validation,
  nên không thay quy tắc hoặc tìm lại cửa sổ của baseline.
- Dùng scorer và cách gộp gốc: tính từng SKU/cửa sổ, trung bình cửa sổ
  trong SKU rồi trung bình/trung vị đều qua SKU. Báo pinball từng mức,
  trung bình đều bốn pinball, coverage/độ rộng danh nghĩa 90%, crossing,
  số SKU dưới 90% và kết quả từng cửa sổ/nhóm.
- Nhóm mức bán chỉ để mô tả, giữ nhóm train của bản gốc cho cả ba cách;
  không dùng chúng làm đặc trưng hoặc chọn tham số. Hiệu quả được so
  trong cùng nhóm, không so lỗi tuyệt đối của các nhóm khác quy mô.
- Chỉ chạy một cấu hình đã khai báo; báo kết quả cả khi không cải
  thiện. Ít dữ liệu hơn có thể giảm chất lượng hoặc đổi cân bằng mẫu.
  Đây là validation phát triển đã xem, không holdout mới. Giới hạn
  chọn tập con ban đầu có nhìn toàn kỳ vẫn giữ nguyên.

## Tệp và lệnh chạy

Cần dữ liệu đã xử lý, CSV validation gốc và `effective_config.json`
trong MLflow artifact của run nguồn theo cấu hình mới. Không dùng
CSV/model từ test. Run mới có MLflow riêng; mô hình và artifact cũ
không bị ghi đè. Báo cáo nằm dưới
`reports/quantiles/common_window_validation/<RUN_ID>/`; checkpoint
LightGBM nằm trong thư mục MLflow riêng của thí nghiệm.

```powershell
python -m src.evaluation.run_common_window_quantiles
python -m pytest tests/test_common_window_quantiles.py -q -p no:cacheprovider
python -m pytest -q -p no:cacheprovider
```

Xem `report.md`, gửi output và xác nhận trước khi commit theo quy
trình dự án. Lệnh chạy lại tạo run mới, không sửa nguồn cũ.
