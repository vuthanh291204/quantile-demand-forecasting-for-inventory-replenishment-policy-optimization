
# Dự báo nhu cầu và hỗ trợ đặt hàng tồn kho

Đồ án 3: **Dự báo nhu cầu theo khoảng và tối ưu cách đặt hàng tồn kho
trên dữ liệu bán lẻ (M5)**.

Mục tiêu chính là sản phẩm hỗ trợ lập kế hoạch bổ sung hàng chạy ổn và
có hiệu quả được kiểm chứng trong mô phỏng. Đọc
[mục tiêu sản phẩm và định hướng 12 tuần](docs/project_objectives.md)
trước khi tiếp tục phát triển. PyTorch là ứng viên cải thiện cần được
đánh giá, việc tích hợp phụ thuộc kết quả và khả năng vận hành.

## Chạy demo bằng Docker

Đã được sinh viên build và kiểm tra trên Linux/amd64: health `healthy`,
script kiểm tra PASSED, mở được UI và tải JSON ngày **29/11/2026**.
Image đã xác nhận: `m5-inventory-demo:week11`, ID bắt đầu
`sha256:5ef7892dd064`, kích thước 967.635.635 byte, khoảng 967,64 MB.

Từ thư mục gốc có đủ dữ liệu đã chuẩn bị, bật Docker Desktop ở chế độ
Linux rồi build nếu chưa có image:

```powershell
docker build --progress=plain -t m5-inventory-demo:week11 .
```

Chạy image và giữ terminal này mở:

```powershell
docker run --rm --name m5-inventory-demo -p 127.0.0.1:8502:8501 m5-inventory-demo:week11
```

Mở **http://localhost:8502**. Container có Python, thư viện và nguồn
demo riêng, không cần kích hoạt `.venv`, mở MLflow hoặc huấn luyện.
Ca mẫu: WI_1 / FOODS_2_148 / d_1633; tồn 5, đang về 4 tại d_1635,
dự trữ thêm 7 ngày, q=0,95, mô phỏng 28 ngày. Bấm **Đề xuất và mô
phỏng**: lượng đặt **0 / 0 / 15**, lượng đáp ứng **21 / 21 / 21**.

Ở PowerShell thứ hai, kiểm tra server và kết quả:

```powershell
Invoke-RestMethod http://127.0.0.1:8502/_stcore/health
docker inspect --format '{{.State.Health.Status}}' m5-inventory-demo
docker exec m5-inventory-demo python -m app.check_demo
```

Kỳ vọng `ok`, `healthy` và PASSED. Dừng bằng `Ctrl+C` ở terminal đang
chạy app; container được dọn, image và dữ liệu gốc vẫn còn.
[Giải thích từng file/lệnh và bằng chứng Docker](docs/week11_docker.md).
Dockerfile giữ tag Python 3.12; một lần build mới có thể có image ID
khác. ID phía trên chỉ áp dụng bản đã xác nhận, không hứa mọi build
giống từng byte. Chưa thử máy vật lý thứ hai hoặc deploy hosting.

## Cài môi trường và chuẩn bị dữ liệu trên Windows

Dùng Python **3.12** cho môi trường nghiên cứu đã kiểm tra. Với môi
trường mới, chạy từ thư mục gốc:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-lock.txt
```

Dữ liệu là M5 Forecasting - Accuracy, tập con 297 chuỗi FOODS tại
CA_3, TX_2, WI_1. Cần có `sales_train_evaluation.csv`, `calendar.csv`
và `sell_prices.csv` trong `data/raw/`.

Raw M5 và `data/processed/` không nằm trong Git. Chuẩn bị lại bằng
`notebooks/01_explore_tables.ipynb` rồi `notebooks/02_explore_tables.ipynb`,
theo [giả định và cách chọn tập con](docs/assumptions.md). Giữ seed 29
và đối chiếu `configs/subset_ids.csv`; không chọn tập con mới để ghép
vào dự báo cũ.

Demo cần `data/processed/subset_long.parquet` khớp checksum bundle.
Bundle dự báo và bảng đối chiếu đã ghim trong `reports/` được Git
theo dõi; demo không tự lấy run mới nhất hoặc huấn luyện khi thiếu
nguồn. Kiểm tra rồi chạy demo Windows:

```powershell
python -m app.check_demo
python -m streamlit run app/streamlit_app.py
```

Bản Windows thường ở **http://localhost:8501**. Khi checksum hoặc
nguồn không khớp, gửi lỗi để đối chiếu cách chuẩn bị; không sửa hash
hoặc thay file dự báo để vượt kiểm tra. Một checkout Git trống chưa
đủ dữ liệu để build demo; cần chuẩn bị parquet hoặc dùng image đã có
đủ nguồn. [Hướng dẫn demo và ca đầu vào](docs/week11_demo.md).

## Tái tạo thí nghiệm và chạy kiểm thử

Phiên bản thí nghiệm cuối là tag **`v1.0-experiments`**. Để tái tạo
đúng phiên bản đã chốt, dùng một checkout riêng, ví dụ:

```powershell
git worktree add --detach ../m5-experiments-repro v1.0-experiments
```

Trong checkout đó, cài môi trường nghiên cứu theo lock, chuẩn bị M5
và đủ nguồn đã ghim theo giao thức. Image demo không là môi trường
huấn luyện toàn dự án. Các file dữ liệu/cache/MLflow ngoài Git không
tự xuất hiện ở checkout mới. Chưa có xác nhận tái tạo toàn bộ nghiên
cứu chỉ từ checkout trống không kèm những nguồn này.

Trình tự phần cuối khi đã đủ nguồn:

1. [Khóa validation và trạng thái trước test](docs/week10_freeze_preparation.md)
   cùng [giao thức đóng băng](docs/week10_freeze_plan.md).
2. [Fresh training validation để đối chiếu](docs/week10_reproduction.md):
   `python -m src.simulation.run_reproduction` thực hiện 54 lần fit mới,
   tạo output/cache UUID riêng và so với nguồn; không ghi đè lịch sử.
3. [Chuẩn bị/thực thi test khóa](docs/week10_test_protocol.md):
   `python -m src.simulation.run_frozen_test` kiểm tra chuẩn bị;
   `python -m src.simulation.run_frozen_test --execute` thực thi phép
   chấm đã khóa theo [hướng dẫn](docs/week10_test_execution.md).

Không chọn tham số mới theo kết quả test. Baseline, mô hình và độ nhạy
có giao thức/lệnh ở danh mục dưới; không chạy script có output cố
định đè lên kết quả lịch sử.

Trong môi trường nghiên cứu đầy đủ, kiểm thử code bằng:

```powershell
python -m pytest tests/test_streamlit_app.py -q
python -m pytest -q
```

Sinh viên đã xác nhận 34 tests demo và 834 tests toàn repo ở bản demo
tuần 11; một cảnh báo MLflow/SQLAlchemy cũ. Phần đóng gói chạy lại 34
tests demo, kiểm tra môi trường riêng và script trong Linux; không mô
tả 834 là lượt chạy mới sau mỗi lần sửa tài liệu. Xem
[bằng chứng demo](reports/demo/week11_demo/student_confirmation.json)
và [bằng chứng container](reports/demo/week11_docker/student_runtime_confirmation.json).

## Cách đọc kết quả và giới hạn

- Demo replay validation; backend đặt hàng là LightGBM phân vị tổng,
  GRU chỉ đối chiếu phân vị ngày. Không cộng phân vị từng ngày thành
  phân vị tổng.
- Tồn kho, đơn đang về, L=3 ngày, lưu kho 20%/năm, phí đặt 0, mục tiêu
  đáp ứng theo lượng 95% là giả định. Giá bán cuối train đại diện giá
  trị hàng, không phải giá vốn doanh nghiệp.
- Chi phí gồm lưu kho/phí đặt trong mô hình; không tính mua hàng,
  lợi nhuận hoặc phạt thiếu. Thiếu hàng mất bán, doanh số đại diện
  nhu cầu theo giả định đã ghi.
- q95 không bảo đảm đáp ứng 95%; đạt trong replay không bảo đảm kỳ
  sau. Không nhu cầu giữ tỷ lệ null. Service khác nhau thì tiền thấp
  hơn chưa chứng minh tiết kiệm ở cùng service.
- Quy tắc tự chọn/dự phòng hiệu quả chưa đạt kiểm chứng; UI yêu cầu
  xem xét thủ công. JSON `test_evaluated=false` chỉ nói lần demo,
  không có nghĩa cả dự án chưa chấm test tồn kho chính.
- [Kết luận cuối tuần 10](reports/week10_final_conclusions.md): chưa
  chứng minh phân vị giảm chi phí ổn định ở cùng mức đáp ứng trên
  toàn tập; không gọi kết quả mô phỏng là tiền tiết kiệm thực tế.

## Tài liệu chi tiết

- [Đối chứng bổ sung cho dự báo ngày: phân vị thực nghiệm 56 ngày](docs/daily_quantile_baseline.md)
  và [kết quả đối chiếu với baseline](reports/daily_quantile_baseline_results.md).
- [Giả định và quyết định](docs/assumptions.md).
- [Tiến độ kỹ thuật tuần 6](docs/week6_costs_and_policies.md).
- [Báo cáo chi phí sơ bộ tuần 6](reports/week6_inventory_costs.md).
- [Tuần 7: học và thử PyTorch](docs/week7_pytorch.md).
- [Kết quả tuần 7 và quyết định mô hình](reports/week7_pytorch.md).
- [Bàn giao đầu vào/đầu ra cho demo tuần 8](docs/week8_handoff.md).
- [Tuần 8: xuất dự báo, ghép mô phỏng và demo](docs/week8_integration.md).
- [Tuần 8, mục 2: quyết định đặt hàng và mô phỏng](docs/week8_planning.md).
- [Tuần 8, mục 3: so chi phí ở cùng mức đáp ứng thực tế](docs/week8_matching.md).
- [Tuần 8, mục 4: kiểm tra vài sản phẩm bằng hình và nhật ký](docs/week8_inventory_review.md).
- [Tuần 8, mục 5: bảng so sánh tổng hợp](docs/week8_comparison.md).
- [Tuần 8, mục 6: chạy demo Streamlit và xác nhận](docs/week8_streamlit.md).
- [Báo cáo Mốc 2 tuần 8](reports/week8_milestone2.md).
- [Tuần 8, mục 7: kịch bản trình bày và theo dõi góp ý](docs/week8_milestone2.md).
- [Tuần 9, mục 1: lưới giả định và kiểm tra kế hoạch độ nhạy](docs/week9_sensitivity.md).
- [Tuần 9, mục 2: chạy đủ 81 kịch bản và lưu kết quả](docs/week9_batch.md).
- [Tuần 9, mục 3: biểu đồ chi phí, mức đáp ứng và độ bao phủ](docs/week9_plots.md).
- [Tuần 9, mục 4: phân rã chi phí và kiểm tra các ca phân vị thua](docs/week9_loss_analysis.md).
- [Tuần 9, mục 5: kết quả, độ nhạy và hàm ý cho sản phẩm](docs/week9_results.md).
- [Phần viết kết quả và độ nhạy tuần 9](reports/week9_sensitivity.md).
- [Tuần 10, mục 1: chẩn đoán theo nhóm và giai đoạn, lệnh xác nhận](docs/week10_error_analysis.md).
- [Nhận xét lỗi theo nhóm và thời gian trên validation](reports/week10_error_analysis.md).
- [Tuần 10, mục 2: phân nhóm từ train và lệnh xác nhận](docs/week10_segmentation.md).
- [So sánh theo mức bán và ngày bán 0](reports/week10_segmentation.md).
- [Tuần 10: giao thức thử quy tắc chọn cấu hình trước kỳ](docs/week10_policy_selection.md).
- [Thử cải tiến 1: kết quả, lệnh chạy và điểm dừng](docs/week10_policy_selection_results.md).
- [Thử cải tiến 2: giao thức biên đáp ứng](docs/week10_service_buffer.md).
- [Thử cải tiến 2: kết quả, lệnh chạy và điểm dừng](docs/week10_service_buffer_results.md).
- [Tuần 10, mục 3: kết luận validation và giới hạn](reports/week10_validation_conclusions.md).
- [Kế hoạch đóng băng, tái tạo và test tồn kho chính](docs/week10_freeze_plan.md).
- [Tuần 10, bước 4A: hồ sơ khóa dự kiến và lệnh xác nhận](docs/week10_freeze_preparation.md).
- [Tuần 10, bước 4B: giao thức tái huấn luyện validation](docs/week10_reproduction_protocol.md).
- [Tuần 10, bước 4B: kết quả tái tạo và lệnh xác nhận](docs/week10_reproduction.md).
- [Tuần 10, bước 4C: giao thức thực thi test đã khóa](docs/week10_test_protocol.md).
- [Tuần 10, chuẩn bị mã chạy test và lệnh xác nhận](docs/week10_test_preparation.md).
- [Tuần 10, bước 4C: chạy test từ cấu hình khóa và xác nhận](docs/week10_test_execution.md).
- [Kết luận cuối tuần 10 và bộ tài liệu Mốc 3](reports/week10_final_conclusions.md).
- [Trạng thái chốt thí nghiệm và việc chuyển sang tuần 11](docs/week10_closeout.md).
- [Tuần 11: bố cục, hoàn thiện demo và các ca xác nhận trước commit](docs/week11_demo.md).
- [Tuần 11: tự build/chạy demo bằng Docker, giải thích từng bước](docs/week11_docker.md).

### Các file thư viện

- `requirements.txt`: chỉ tên gói, không ghim phiên bản; có `torch`
  (tên gói cài đặt của PyTorch).
- `requirements-lock.txt`: phiên bản chính xác của môi trường Windows /
  Python 3.12 / CPU hiện đã kiểm tra, gồm `torch==2.15.0+cpu` và nguồn
  tải CPU chính thức. Dùng file này khi tái tạo môi trường.
- `requirements-torch-cpu.txt`: bộ bổ sung PyTorch CPU cho môi trường
  đã có thư viện nền, giữ để dùng lại các lệnh tuần 7 trước đó.
- `requirements-demo.txt`: bộ chạy demo đã lưu dự báo, phục vụ image
  Python 3.12/Linux; giữ phiên bản tương ứng từ lock nghiên cứu, bỏ các
  gói chỉ phục vụ notebook/huấn luyện/Windows. Chưa thay thế môi trường
  nghiên cứu. Sinh viên đã build và kiểm tra dữ liệu/kết quả trên
  Linux thành công; ngày 29/11/2026 đã xác nhận health, giao diện và
  tải JSON trong container. Chưa là kiểm tra trên máy vật lý thứ hai.

Trong `.venv` mới, cài bộ phiên bản đã ghi:

```powershell
python -m pip install -r requirements-lock.txt
```

<details>
<summary>Nhật ký triển khai trước tuần 11 — thông tin lịch sử</summary>

Tuần 1–7 đã hoàn thành; mục xuất/nạp dự báo tuần 8 đã được sinh viên
xác nhận và commit. Phần ghép đặt hàng/mô phỏng ở mục 2 cũng đã được
sinh viên xác nhận và commit. Mục 3 ghép mức đáp ứng thực tế cũng đã
được xác nhận và commit. Mục 4 đã xác nhận output/hình và commit;
bảng tổng hợp mục 5 cũng đã được sinh viên xác nhận và commit `938fecc`.
Giữ LightGBM cho demo ban đầu; GRU là ứng viên
cải tiến đã được so sánh, chưa thay backend đặt hàng. Demo Streamlit
tối thiểu đã được sinh viên chạy kiểm thử và xác nhận xem được giao diện:

```powershell
python -m streamlit run app/streamlit_app.py
```

Cần dữ liệu đã xử lý và bundle đã chuẩn bị như hướng dẫn mục 6;
không cần mở MLflow hoặc huấn luyện khi dùng demo. Mục 6 commit
`ff7dfcc`; báo cáo Mốc 2 đã chuẩn bị ở mục 7, chờ sinh viên tự gửi
hoặc trình bày và ghi nhận phản hồi. Đóng gói Docker/môi trường sạch
ở tuần 11; chưa triển khai tuần 9 trong mục 7.

Tuần 9 đã bắt đầu riêng ở mục 1: khai báo lưới giả định và kiểm tra
tương thích trước chạy, sinh viên đã xác nhận output/670 tests đạt.
Lệnh kiểm tra lưới (không chạy mô phỏng):

```powershell
python -m src.simulation.sensitivity_plan
```

Mục 1 đã commit `c804ce4`. Runner mục 2 tự chạy toàn bộ lưới trên
validation, tạo run mới và kiểm tra tái tạo kết quả cơ sở:

```powershell
python -m src.simulation.run_sensitivity
```

Mục 2 đã được sinh viên xác nhận: run
`3e40465ccffa4361b773822d313f623e` FINISHED, 68 artifact khớp
tham chiếu, 14 tests mới và toàn repo 684 tests đạt.
Mục 2 commit `16cb2e5`. Mục 3 xuất hình từ đúng run đã xác nhận:

```powershell
python -m src.simulation.run_sensitivity_plots
```

Mục 3 đã được sinh viên xác nhận: run hình
`f238d1c7d22a4a5594b750916e954935`, 27 artifact khớp tham chiếu,
9 tests mới/toàn repo 693 tests đạt; sinh viên xem được report.html.
Mục 3 commit `53deb0e`. Mục 4 chỉ đọc kết quả đã lưu để phân tích:

```powershell
python -m src.simulation.run_loss_analysis
```

Kiểm tra cục bộ đã đối chiếu 83.448 cặp, 324 dòng tổng hợp và sáu
ca minh họa; [giao thức và lệnh xác nhận](docs/week9_loss_analysis.md).
Mục 4 đã được sinh viên xác nhận run `db79ffdd998e49bf942c19e4bd86c232`,
42 artifact khớp tham chiếu; 15 tests mới/toàn repo 708 tests đạt và
xem được báo cáo. Mục 4 commit `7d78fa3`. Mục 5 đã tổng hợp và
đối chiếu số liệu trong [báo cáo tuần 9](reports/week9_sensitivity.md).
Đã đủ năm đầu mục; phần viết chờ sinh viên đọc/góp ý trước tuần 10.

</details>

## Trạng thái tuần 11

Demo và Docker đã được sinh viên xác nhận chạy cục bộ, tải JSON;
Docker commit `f974c6f`. README tổng hợp cài/chạy/tái tạo ở trên.
**Đã chốt checklist tuần 11 ngày 30/11/2026** trong phạm vi demo cục
bộ bằng Docker: bốn ảnh thật đã được đọc và JSON mặc định đã đối chiếu
khớp kết quả container. Xem [biên bản và bằng chứng](docs/week11_walkthrough.md#biên-bản-nghiệm-thu-ngày-30112026).
FastAPI riêng là mục tùy chọn hiện chưa cần. Tính năng tự chọn/dự
phòng có hiệu quả vẫn chưa nghiệm thu; báo cáo/slide tuần 12 cần giữ
rõ giới hạn này cùng các kết luận nghiên cứu đã khóa.
