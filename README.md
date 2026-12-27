# Dự báo nhu cầu theo khoảng và hỗ trợ đặt hàng tồn kho

Dự án dùng dữ liệu **M5 Forecasting – Accuracy** để dự báo doanh số từng ngày và đề xuất lượng hàng cần đặt. LightGBM ước lượng nhu cầu trong 28 ngày tới và bốn phân vị Q05, Q50, Q90, Q95. Chính sách (s, S) dùng dự báo của 10 ngày đầu để tính ngưỡng đặt và lượng bổ sung.

## Demo

Chọn cửa hàng, sản phẩm, ngày chốt, tồn cuối ngày và đơn đang về. Nhấn **Dự báo và đề xuất** để xem dự báo 28 ngày, lượng đặt và ngày nhận dự kiến. Khi đầu vào thay đổi, kết quả và tệp tải xuống vẫn thuộc lần chạy trước cho đến khi bạn nhấn nút lần nữa.

- **Dự báo điểm + phân vị** là phương án chính. LightGBM dự báo nhu cầu và dùng khoảng cách Q95 − Q50 để tính dự phòng.
- **Dự báo điểm + dự phòng lịch sử** dùng cùng dự báo điểm và tính dự phòng từ độ lệch chuẩn lịch sử.
- **Thống kê lịch sử** tính cả nhu cầu và dự phòng từ 56 ngày gần nhất.

Ứng dụng hỗ trợ mô phỏng kho từ 1 đến 28 ngày, xem nhật ký từng phương án và tải kết quả CSV hoặc JSON. Thẻ **Đánh giá toàn tập** trình bày kết quả mô phỏng trên 297 chuỗi.

Xem [tổng hợp cải tiến và cách hiệu chỉnh hệ số dự phòng](reports/p3a_improvements.md) và [ca dùng thử](#ca-dùng-thử).

## Dữ liệu và phương pháp

Tập dữ liệu gồm **297 chuỗi sản phẩm–cửa hàng** thuộc nhóm FOODS tại **CA_3, TX_2 và WI_1**. Mỗi chuỗi là doanh số hằng ngày của một sản phẩm tại một cửa hàng. Danh sách nằm trong [configs/subset_ids.csv](configs/subset_ids.csv).

| Thành phần | Phương pháp |
|---|---|
| Baseline dự báo điểm | Naive, seasonal naive, trung bình trượt, trung bình theo thứ, Croston SBA, ETS |
| Dự báo điểm bằng học máy | LightGBM |
| Dự báo phân vị từng ngày | LightGBM với trọng số giảm theo thời gian |
| Baseline phân vị | Phân vị thực nghiệm của doanh số 56 ngày gần nhất |
| Dự báo phục vụ đặt hàng | Dự báo điểm cho ngày 1–3 và 4–10, độ phân tán từ Q95 − Q50 cho ngày 1–3 |
| Chính sách đặt hàng | Ba phương án cùng áp dụng (s, S) |
| Theo dõi thí nghiệm | MLflow, cấu hình TOML, CSV và metadata truy vết |

Cấu hình hiện tại sử dụng **1.000 ngày chung từ d_942 đến d_1941**. Cả 297 chuỗi đều đã có giao dịch trước d_942.

| Tập | Khoảng ngày | Vai trò |
|---|---|---|
| Train | d_942–d_1605 | 664 ngày huấn luyện ban đầu |
| Validation đầu | d_1606–d_1689 | Hiệu chỉnh k của từng phương án đặt hàng |
| Validation sau | d_1690–d_1773 | Mô phỏng sau khi khóa k |
| Test | d_1774–d_1941 | Đánh giá hồi cứu trên 168 ngày với hệ số dự phòng đã khóa |

Dự báo ngày được đánh giá qua sáu đợt validation liên tiếp, mỗi đợt 28 ngày. Lịch sử huấn luyện mở rộng sau mỗi đợt. Mô phỏng cập nhật đầu vào mỗi ngày theo dữ liệu đã quan sát.

## Kết quả thực nghiệm

### Test trên 168 ngày cuối

Trên 297 chuỗi, LightGBM đạt RMSSE 0,7521 so với 0,7632 của ETS và pinball loss trung bình 0,408511 so với 0,441683 của phân vị lịch sử. Dự báo điểm kết hợp phân vị giảm 4,60% chi phí lưu kho so với thống kê lịch sử nhưng chỉ đáp ứng **94,96%**, dưới mục tiêu 95%. Chỉ thống kê lịch sử đạt mục tiêu với 95,11%. Giai đoạn này từng xuất hiện trong các thí nghiệm cũ. Xem [kết quả test, giới hạn và lệnh tái lập](reports/daily_holdout_results.md). Các kết quả validation bên dưới giữ nguyên.

### Dự báo ngày trên cửa sổ chung

Trên 6 đợt validation, LightGBM dự báo theo mức bán gần đây đạt RMSSE **0,6901**, so với **0,7024** của ETS. Dự báo thấp hơn tổng lượng bán thực tế **7,53%**. Hiệu chỉnh từ những đợt đã kết thúc đưa sai lệch tổng về **+0,78%** với RMSSE **0,6942**.

Pinball loss trung bình của bốn phân vị giảm từ **0,3886** xuống **0,3857** khi kết hợp mô hình theo phân vị và sắp thứ tự. Xem [kết quả dự báo ngày](reports/daily_validation_results.md).

[Danh sách đặc trưng theo đầu ra](docs/daily_forecast_inputs.md) giải thích 13 cột của dự báo điểm, 23 cột của Q05 và Q50, cùng 36 cột của Q90 và Q95.

[Ưu tiên dữ liệu gần đây](reports/weighted_quantile_validation_results.md) với trọng số giảm một nửa sau 365 ngày đưa pinball loss xuống **0,385331**, thấp hơn 6,62% so với phân vị lịch sử 56 ngày.

### Dự báo phân vị từng ngày trên cách chia gốc

So với baseline phân vị thực nghiệm 56 ngày, LightGBM có pinball loss trung bình bốn mức q05/q50/q90/q95 thấp hơn trên cả hai tập:

| Tập | Baseline 56 ngày | LightGBM | Mức giảm pinball loss |
|---|---:|---:|---:|
| Validation | 0,412667 | 0,392214 | 4,96% |
| Test | 0,441683 | 0,416593 | 5,68% |

Pinball loss thấp hơn là tốt hơn khi so cùng mức phân vị và cùng dữ liệu. Trên test, LightGBM tốt hơn ở q50/q90/q95 nhưng kém hơn ở q05. Khoảng q05–q95 có độ phủ **94,29%** và độ rộng trung bình **6,15 đơn vị hàng**, so với **93,01%** và **5,40** của baseline. LightGBM vẫn có **3,49%** dự báo bị đảo thứ tự phân vị.

Đây là đối chiếu bổ sung trên giai đoạn test đã được xem, chưa có kiểm định ý nghĩa thống kê. Kết quả thể hiện lợi thế về pinball loss so với baseline này; độ phủ cao hơn riêng lẻ chưa chứng minh khoảng tốt hơn. Xem [báo cáo đối chiếu](reports/daily_quantile_baseline_results.md) và [phân tích độ phủ](reports/week4_coverage.md).

### Chi phí và mức đáp ứng trong mô phỏng

Sau khi hiệu chỉnh với sàn 95,5%, mục tiêu vận hành vẫn là 95%. Kết quả 84 ngày sau khi khóa k trên 297 chuỗi như sau.

| Phương án | k | Đáp ứng gộp | Thiếu (đơn vị) | Chi phí (USD) |
|---|---:|---:|---:|---:|
| **Dự báo điểm + phân vị** | 0,11 | 95,08% | 2.783 | **473,14** |
| Dự báo điểm + dự phòng lịch sử | 0,17 | 94,70% | 2.994 | 474,35 |
| Thống kê lịch sử | 0,46 | 95,23% | 2.697 | 502,73 |

Phương án chính có chi phí thấp hơn thống kê lịch sử **5,89%** và thiếu thêm **86 đơn vị**. Dự báo điểm với dự phòng lịch sử chưa đạt mục tiêu. Xem [thiết kế và kết quả mô phỏng](reports/daily_policy_validation_results.md). Các [thí nghiệm chính sách trước đây](reports/week10_final_conclusions.md) dùng cấu hình khác.

## Chuẩn bị dữ liệu

Dữ liệu thô và dữ liệu đã xử lý không nằm trong Git. Cần chuẩn bị ba tệp từ M5 Forecasting – Accuracy trong `data/raw/`:

```text
data/raw/
├── sales_train_evaluation.csv
├── calendar.csv
└── sell_prices.csv
```

Sau khi cài môi trường Python như hướng dẫn bên dưới, chạy lần lượt:

1. [notebooks/01_explore_tables.ipynb](notebooks/01_explore_tables.ipynb).
2. [notebooks/02_explore_tables.ipynb](notebooks/02_explore_tables.ipynb).

Giữ seed 29 và đối chiếu danh sách trong `configs/subset_ids.csv` để tái tạo đúng tập con. Chi tiết cách chọn dữ liệu ở [tài liệu giả định](docs/assumptions.md).

Demo cần `data/processed/subset_long.parquet` cùng bốn tệp dự báo, đầu vào đặt hàng và bảng so sánh trong [cấu hình demo](configs/demo.toml). Các nguồn được ghim trong cấu hình và kiểm tra checksum khi nạp, nên cần dùng đúng phiên bản dữ liệu tương ứng. **Một bản clone chỉ chứa các tệp trong Git chưa đủ để chạy demo hoặc build image.**

## Chạy bằng Python

Môi trường nghiên cứu dùng **Python 3.12 trên Windows/CPU**. Từ thư mục gốc dự án, tạo môi trường và cài các phiên bản thư viện đã ghim:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-lock.txt
```

Chuẩn bị dữ liệu như hướng dẫn trên, sau đó kiểm tra và mở ứng dụng:

```powershell
python -m app.check_demo
python -m streamlit run app/streamlit_app.py
```

Mở **http://localhost:8501**. Demo nạp dự báo đã lưu, không cần mở MLflow hoặc chạy huấn luyện trước mỗi lần sử dụng.

## Chạy bằng Docker

Yêu cầu Docker hỗ trợ Linux containers và đã có dữ liệu demo trong `data/processed/`. Image chứa môi trường chạy ứng dụng, dữ liệu mẫu và các dự báo cần thiết.

```powershell
docker build --progress=plain -t m5-inventory-demo:local .
docker run --rm --name m5-inventory-demo -p 127.0.0.1:8502:8501 m5-inventory-demo:local
```

Mở **http://localhost:8502**. Ở terminal khác có thể kiểm tra:

```powershell
docker inspect --format '{{.State.Health.Status}}' m5-inventory-demo
docker exec m5-inventory-demo python -m app.check_demo
```

Lệnh kiểm tra demo cần trả về `status: PASSED`; health chuyển sang `healthy` khi ứng dụng sẵn sàng. Dừng bằng `Ctrl+C` tại terminal chạy container. Image Docker phục vụ demo, không chứa môi trường huấn luyện đầy đủ hoặc toàn bộ dữ liệu M5 thô.

### Ca dùng thử

Mở **CA_3 / FOODS_1_190 / d_1689** với 9 đơn vị tồn, 4 đơn vị về ngày d_1691 và mô phỏng 28 ngày. Nhấn **Dự báo và đề xuất**. Vị thế kho bằng 13, vừa chạm ngưỡng đặt. Phương án chính đặt **26** để nâng vị thế lên 39, dự báo điểm với dự phòng lịch sử đặt **0** và thống kê lịch sử đặt **32**. Đổi tồn kho lên 10 rồi nhấn nút lần nữa để thấy phương án chính dừng đặt khi vị thế vượt ngưỡng.

Ở ca mặc định, hai phương án dùng dự báo điểm cùng đáp ứng 105/107 đơn vị, thống kê lịch sử đáp ứng 107/107. Kết quả toàn tập ở thẻ riêng dùng trạng thái ban đầu chung của thí nghiệm, độc lập với đầu vào của ca mẫu.

## Kiểm thử và đối chiếu dự báo

Trong môi trường nghiên cứu đã cài đủ thư viện:

```powershell
python -m pytest -q
```

Kiểm tra riêng giao diện và luồng demo:

```powershell
python -m pytest tests/test_streamlit_app.py -q
python -m app.check_demo
```

Để tạo báo cáo so sánh phân vị lịch sử với dự báo LightGBM đã lưu, cần thêm `data/processed/sales_subset_wide.parquet` từ bước chuẩn bị dữ liệu:

```powershell
python -m src.evaluation.compare_quantile_baseline
```

Lệnh này không huấn luyện lại, tạo kết quả riêng dưới `reports/quantiles/baseline_comparison/<RUN_ID>/` và in đường dẫn `report.md`. Quy tắc baseline và cách gộp chỉ số nằm trong [giao thức đối chiếu](docs/daily_quantile_baseline.md).

Các thí nghiệm huấn luyện dùng thêm mô hình, cache và MLflow theo từng giao thức. Mốc `v1.0-experiments` lưu phiên bản thí nghiệm tồn kho gốc; các đối chiếu bổ sung được lưu riêng ở những phiên bản sau. Xem tài liệu kỹ thuật bên dưới để chuẩn bị nguồn và chọn đúng lệnh tái tạo.

## Cấu trúc dự án

```text
app/             Giao diện Streamlit, lớp dịch vụ và kiểm tra demo
src/data/        Chuẩn bị dữ liệu, chia thời gian và tạo đặc trưng
src/forecast/    Baseline, LightGBM, GRU và gói dự báo cho demo
src/evaluation/  Đánh giá dự báo và đối chiếu mô hình
src/simulation/  Chính sách đặt hàng, mô phỏng và đánh giá tồn kho
configs/         Cấu hình dữ liệu, mô hình và thí nghiệm
notebooks/       Khám phá dữ liệu và tạo tập con
reports/         Kết quả, biểu đồ và nguồn truy vết
tests/           Kiểm thử dữ liệu, mô hình, mô phỏng và ứng dụng
```

`requirements-lock.txt` dùng cho môi trường nghiên cứu Windows/CPU; `requirements-demo.txt` dùng cho image demo; `requirements.txt` liệt kê các thư viện chính mà không ghim phiên bản.

## Giả định và giới hạn

- **Phạm vi dữ liệu:** 297 chuỗi FOODS tại ba cửa hàng, không đại diện toàn bộ M5 hoặc sản phẩm mới. Bước chọn tập con ban đầu dùng thống kê cả giai đoạn, là một giới hạn của đánh giá.
- **Doanh số đại diện nhu cầu:** M5 không có tồn kho thực, nên không phân biệt được ngày bán 0 do không có nhu cầu hay do hết hàng.
- **Khoảng dự báo:** độ phủ không phải độ chính xác dự báo điểm hoặc tỷ lệ lượng hàng được đáp ứng. q95 không bảo đảm fill rate 95%.
- **Kịch bản demo:** thời gian chờ 3 ngày, lưu kho 20%/năm, phí đặt 0 và mục tiêu đáp ứng 95% là giả định mô phỏng. Giá bán được dùng đại diện giá trị hàng, không phải giá vốn thực tế.
- **Phạm vi chi phí:** gồm lưu kho và phí đặt theo cấu hình; chưa gồm mua hàng, lợi nhuận hay phạt mất bán. Kết quả không phải tiền tiết kiệm đã đạt tại kho doanh nghiệp.
- **Phạm vi quyết định** — Dự báo điểm kết hợp phân vị được chọn trước khi chạy mô phỏng. Người dùng quyết định có đặt hàng hay không. Mức đáp ứng gộp 95% không bảo đảm từng sản phẩm đạt 95%.

## Tài liệu kỹ thuật

| Chủ đề | Tài liệu |
|---|---|
| Dữ liệu và giả định | [Giả định](docs/assumptions.md), [schema dữ liệu](docs/table_schema.md) |
| Huấn luyện và đánh giá phân vị | [Huấn luyện](docs/week4_training.md), [đánh giá](docs/week4_evaluation.md) |
| Kết quả dự báo khoảng | [LightGBM](reports/week4_quantiles.md), [baseline 56 ngày](reports/daily_quantile_baseline_results.md) |
| Thử nghiệm học sâu | [GRU/PyTorch và so sánh với LightGBM](reports/week7_pytorch.md) |
| Mô phỏng và chính sách đặt hàng | [Simulator](docs/week5_simulation.md), [chi phí và chính sách](docs/week6_costs_and_policies.md) |
| Tái tạo thí nghiệm tồn kho | [Giao thức tái tạo](docs/week10_reproduction_protocol.md), [giao thức đánh giá](docs/week10_test_protocol.md) |
| Đánh giá chính sách bổ sung | [Giao thức đối chiếu hồi cứu](docs/week10_shared_policy_test.md) |
