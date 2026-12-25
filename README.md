# Dự báo nhu cầu theo khoảng và hỗ trợ đặt hàng tồn kho

Dự án dự báo doanh số bán lẻ và mô phỏng các phương án bổ sung hàng trên dữ liệu **M5 Forecasting – Accuracy**. Các phân vị dự báo giúp thể hiện mức bất định của doanh số; mô phỏng tồn kho giúp so sánh chi phí và mức đáp ứng nhu cầu trước khi lựa chọn phương án đặt hàng.

Dự án gồm hai phần:

- **Dự báo doanh số từng ngày:** LightGBM dự báo q05, q50, q90, q95 cho 28 ngày tiếp theo. Các thí nghiệm đối chiếu gồm baseline thống kê, baseline phân vị lịch sử và GRU/PyTorch.
- **Hỗ trợ quyết định đặt hàng:** tính lượng đặt từ trạng thái kho và so sánh ba chính sách trong mô phỏng. Người dùng xem xét kết quả để lựa chọn phương án.

## Demo

Ứng dụng Streamlit hỗ trợ:

- Chọn sản phẩm–cửa hàng và ngày lập kế hoạch trong dữ liệu mẫu.
- Xem dự báo từng ngày cùng khoảng q05–q95.
- Nhập tồn kho và các đơn hàng đang về.
- Tính lượng đặt, ngày nhận hàng và giải thích quyết định.
- Xem diễn biến tồn kho, lượng thiếu, chi phí và mức đáp ứng theo lượng.
- So sánh ba phương án và tải kết quả dưới dạng JSON.

![Bảng so sánh các phương án đặt hàng trong demo](reports/demo/week11_walkthrough/02b_default_table.png)

Demo sử dụng dự báo đã lưu và mô phỏng trên giai đoạn validation. Ứng dụng hiển thị các phương án để người dùng xem xét; chưa tự chọn chính sách đặt hàng.

## Dữ liệu và phương pháp

Tập dữ liệu gồm **297 chuỗi sản phẩm–cửa hàng** thuộc nhóm FOODS tại **CA_3, TX_2 và WI_1**. Mỗi chuỗi là doanh số hằng ngày của một sản phẩm tại một cửa hàng. Danh sách nằm trong [configs/subset_ids.csv](configs/subset_ids.csv).

| Thành phần | Phương pháp |
|---|---|
| Baseline dự báo điểm | Naive, seasonal naive, trung bình trượt, trung bình theo thứ, Croston SBA, ETS |
| Dự báo điểm bằng học máy | LightGBM |
| Dự báo phân vị từng ngày | LightGBM; GRU/PyTorch để đối chiếu |
| Baseline phân vị | Phân vị thực nghiệm của doanh số 56 ngày gần nhất |
| Dự báo phục vụ đặt hàng | LightGBM học trực tiếp phân vị tổng nhu cầu |
| Chính sách đặt hàng | Ngưỡng cố định, thống kê lịch sử, phân vị tổng nhu cầu |
| Theo dõi thí nghiệm | MLflow, cấu hình TOML, CSV và metadata truy vết |

Các thí nghiệm mới sử dụng **1.000 ngày chung từ d_942 đến d_1941**. Phần huấn luyện ban đầu bắt đầu từ d_942. Các kết quả đã công bố trước đó và demo dùng cách chia gốc trong bảng dưới đây.

| Tập | Khoảng ngày | Vai trò |
|---|---|---|
| Train | d_1–d_1605 | Huấn luyện ban đầu |
| Validation | d_1606–d_1773 | Đánh giá phát triển và chọn cấu hình |
| Test | d_1774–d_1941 | Đánh giá cấu hình đã cố định |

Validation và test đều gồm sáu cửa sổ 28 ngày. Tại mỗi mốc dự báo, mô hình chỉ sử dụng quan sát đã xảy ra. Phân vị tổng nhu cầu phục vụ đặt hàng được học riêng; không cộng các phân vị từng ngày thành phân vị của tổng.

## Kết quả thực nghiệm

### Dự báo ngày trên cửa sổ chung

Trên 6 đợt validation, LightGBM dự báo theo mức bán gần đây đạt RMSSE **0,6901**, so với **0,7024** của ETS. Dự báo thấp hơn tổng lượng bán thực tế **7,53%**. Hiệu chỉnh từ những đợt đã kết thúc đưa sai lệch tổng về **+0,78%** với RMSSE **0,6942**.

Pinball loss trung bình của bốn phân vị giảm từ **0,3886** xuống **0,3857**. Các cấu hình này mới được đánh giá ở bước dự báo. Xem [phương pháp, bảng so sánh và giới hạn khi dùng cho đặt hàng](reports/daily_validation_results.md).

[Danh sách đặc trưng theo đầu ra](docs/daily_forecast_inputs.md) giải thích 13 cột của dự báo điểm, 23 cột của Q05 và Q50, cùng 36 cột của Q90 và Q95.

Trong [thử nghiệm trọng số E5–E7](reports/weighted_quantile_validation_results.md), E5 giảm thêm 0,089% pinball loss và tốt hơn ở 3 trong 6 đợt. E7 có lợi ở nhóm bán thấp nhưng làm tăng sai số toàn tập.

### Dự báo phân vị từng ngày trên cách chia gốc

So với baseline phân vị thực nghiệm 56 ngày, LightGBM có pinball loss trung bình bốn mức q05/q50/q90/q95 thấp hơn trên cả hai tập:

| Tập | Baseline 56 ngày | LightGBM | Mức giảm pinball loss |
|---|---:|---:|---:|
| Validation | 0,412667 | 0,392214 | 4,96% |
| Test | 0,441683 | 0,416593 | 5,68% |

Pinball loss thấp hơn là tốt hơn khi so cùng mức phân vị và cùng dữ liệu. Trên test, LightGBM tốt hơn ở q50/q90/q95 nhưng kém hơn ở q05. Khoảng q05–q95 có độ phủ **94,29%** và độ rộng trung bình **6,15 đơn vị hàng**, so với **93,01%** và **5,40** của baseline. LightGBM vẫn có **3,49%** dự báo bị đảo thứ tự phân vị.

Đây là đối chiếu bổ sung trên giai đoạn test đã được xem, chưa có kiểm định ý nghĩa thống kê. Kết quả thể hiện lợi thế về pinball loss so với baseline này; độ phủ cao hơn riêng lẻ chưa chứng minh khoảng tốt hơn. Xem [báo cáo đối chiếu](reports/daily_quantile_baseline_results.md) và [phân tích độ phủ](reports/week4_coverage.md).

### Chi phí và mức đáp ứng trong mô phỏng

Các chính sách được so sánh theo chi phí và tỷ lệ lượng hàng được đáp ứng. Kết quả thay đổi theo nhóm sản phẩm và giả định vận hành; chưa chứng minh phân vị giảm chi phí ổn định ở cùng mức đáp ứng trên toàn tập. Dự báo tốt hơn chưa tự động dẫn đến phương án đặt hàng tốt hơn.

Xem [đánh giá 81 kịch bản](reports/week10_final_conclusions.md) và [đối chiếu hồi cứu sáu chính sách](reports/simulation/week10_shared_policy_test/49025bab06f74bc291d0344e80f5a658/report.md).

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

Demo cần `data/processed/subset_long.parquet` cùng bundle dự báo và bảng so sánh có sẵn trong `reports/`. Các nguồn được ghim trong cấu hình và kiểm tra checksum khi nạp, nên cần dùng đúng phiên bản dữ liệu tương ứng. **Một bản clone chỉ chứa các tệp trong Git chưa đủ để chạy demo hoặc build image.**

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

Chọn **WI_1 / FOODS_2_148 / d_1633**, tồn kho 5, đang về 4 đơn vị tại d_1635, dự trữ thêm 7 ngày, q=0,95 và mô phỏng 28 ngày.

Lượng đặt ban đầu của ba phương án cố định/lịch sử/phân vị là **0 / 0 / 15**, cùng đáp ứng **21/21** đơn vị trong lần mô phỏng này. Đổi tồn kho thành 0 để xem trường hợp thiếu hàng và cảnh báo không đạt mục tiêu. Đây là ví dụ sử dụng, không đại diện hiệu quả trên toàn bộ sản phẩm.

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
- **Lựa chọn phương án:** người dùng xem xét thủ công; quy tắc tự chọn chính sách có hiệu quả chưa được kiểm chứng. GRU chỉ đối chiếu dự báo ngày, chưa thay backend phân vị tổng dùng cho đặt hàng.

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
