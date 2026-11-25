# Tuần 9, mục 2 — Chạy đủ lưới và lưu kết quả

**Sinh viên đã gửi output và xác nhận mục 2; đã đối chiếu artifact
khớp tham chiếu. Đã commit mục 2 `16cb2e5` trước khi làm biểu đồ
mục 3.**

Mục 1 đã được sinh viên xác nhận và commit **`c804ce4`** —
`Declare the validated week nine sensitivity scenario grid`.
Sinh viên yêu cầu chạy đủ **81 kịch bản**, không chọn riêng một cấu
hình. Giao thức/lý do các giả định giữ nguyên ở
[kế hoạch độ nhạy](week9_sensitivity.md); mục này triển khai runner,
chưa làm biểu đồ, phân tích ca thua hoặc viết kết luận tuần 9.

## Giao thức trước lần chạy dữ liệu thật

- Giữ đủ 297 chuỗi và 168 ngày validation d_1606–d_1773.
- Giữ 81 tổ hợp và 162 lượt ghép kịch bản–dung sai của mục 1.
  Không có tùy chọn chọn một kịch bản hoặc dùng test để tìm tham số.
- Dữ liệu vào mô hình chỉ gồm các cột được cho phép; xóa doanh số
  và giá sau d_1773, giữ lịch/sự kiện biết trước để phát hành dự báo
  tổng ở cuối kỳ. Không chấm tổng có ngày kết thúc sau validation.
- Mỗi L chuẩn bị đúng bộ kỳ tổng và 36 ứng viên mỗi cách. Cùng L,
  các ứng viên dùng cùng tồn đầu/pipeline, giá đại diện và nhu cầu;
  kho chạy liên tục qua mọi mốc refit. Giữ giới hạn tồn đầu đổi theo L.
- Dùng lại cache chỉ khi dữ liệu/code/cấu hình/phiên bản/kỳ tổng và
  checksum khớp. Cache tồn tại nhưng hỏng/thiếu thì dừng để kiểm tra,
  không tự ghi đè. Dự báo L=7/14 là nguồn mới, không sửa nguồn L=3.
- Mỗi đường mô phỏng không đổi khi chấm lại phí đặt/tỷ lệ lưu kho.
  Chấm toàn bộ ứng viên mỗi mức chi phí. Chọn lại ứng viên trong
  cửa sổ service đã công bố, không chỉ chấm lại cấu hình thắng cũ.
- Bộ ghép tuần 8 xác định cửa sổ lượng đáp ứng nguyên chung. Cửa
  sổ này phụ thuộc đường mô phỏng, mục tiêu và dung sai; không phụ
  thuộc tiền. Runner giữ cửa sổ đó để giảm tính lặp, rồi chọn chi
  phí thấp nhất/phá hòa lại cho từng kịch bản. Tests đối chiếu với
  việc gọi lại nguyên bộ ghép tuần 8 ở từng mức chi phí.
- Mọi đường được chọn, gộp theo chuỗi–ứng viên trong cùng L, chạy
  lại bằng simulator gốc và hàm metric gốc. Replay dùng cùng ngưỡng
  nhân quả đã tính, kiểm tra lượng đáp ứng/thiếu, tồn, số đơn, lượng
  nhận/đặt và chi phí cơ sở. Tests còn đối chiếu chính sách phân vị
  tổng riêng ở L=3/7/14. Không gọi replay cùng ngưỡng là phép chứng
  minh độc lập toàn bộ cách sinh ngưỡng.
- L=3 phải tái tạo đúng toàn bộ bảng 32.076 ứng viên cơ sở và bảng
  ghép tuần 8 tại 95% ở cả hai dung sai. Đối chiếu số chưa làm tròn;
  danh sách họ chính sách thiếu dạng rỗng được giải mã đúng từ CSV.
- Kiểm tra phí đặt 0: ba tỷ lệ lưu kho phải giữ cấu hình/service/
  trạng thái ghép và chỉ đổi thang chi phí. Có 27 kiểm tra cho ba L,
  ba mục tiêu và ba tỷ lệ, kể cả trường hợp đối chiếu với chính nó.
- Giữ đủ các trạng thái `matched`, `unmatched_target`,
  `unmatched_service`, `no_demand`. Tổng nhu cầu 0 vẫn được lưu là 0,
  nhưng tỷ lệ đáp ứng và chi phí so sánh để trống. Chi phí đường
  mô phỏng chưa được chọn vẫn có trong bảng toàn bộ ứng viên.
- Các bảng tổng hợp giữ nhóm ghép của từng kịch bản, phần dung sai
  trên nhóm ghép đúng của chính kịch bản đó, và nhóm giao từng cặp
  với cơ sở. Cùng nhóm qua kịch bản chưa bảo đảm service giữa các
  kịch bản bằng nhau; không gọi chênh đó là tác động thuần tham số.
- Mỗi lần gọi tạo run/thư mục mới, lưu giao thức trước kết quả,
  snapshot code/cấu hình, phiên bản, nguồn/hash và trạng thái. Có
  lỗi thì giữ run `FAILED` cùng chẩn đoán, không dùng như kết quả.
  Chỉ `FINISHED` sau đối chiếu cơ sở, replay, kiểm tra nhất quán và
  tải lại toàn bộ artifact MLflow khớp checksum.

## Lệnh chạy để xác nhận

Từ thư mục gốc trong `.venv`:

```powershell
python -m src.simulation.run_sensitivity
python -m pytest tests/test_sensitivity.py -q
python -m pytest -q
```

Lệnh đầu chạy đủ lưới, không cần chọn trên Streamlit. Khi chưa có
cache, có phần học LightGBM offline cho các kỳ tổng tương ứng.
Chạy lần sau có thể dùng cache dự báo hợp lệ, nhưng vẫn tạo run
đối chiếu mới. Không xem hai lần chạy cùng cấu hình là hai thí nghiệm
độc lập. Thời gian thực tế sẽ ghi sau khi đo, chưa hứa trước số phút.

## File kết quả và đơn vị

Thư mục mới `reports/simulation/week9_sensitivity/<run_id>/`:

- `protocol.json`, `run_info.json`, `snapshot/`: giao thức hiệu lực,
  nguồn/hash, trạng thái, số lượt và môi trường. `run_info.json`
  chứa manifest SHA-256 của các artifact còn lại.
- `scenarios.csv`: **81 dòng** cấu hình và mã kịch bản ổn định.
- `cost_summary.csv`: **729 dòng**, ba cách × các phần ghép riêng/
  dung sai trên nhóm ghép đúng trong từng kịch bản. Chi phí là USD
  mỗi chuỗi/cả 168 ngày hoặc tổng USD trên nhóm theo tên cột; có
  mức đáp ứng trung bình qua chuỗi và gộp theo lượng cạnh chi phí.
- `paired_summary.csv`: **486 dòng**, phân vị so với hai baseline
  trên cùng nhóm trong từng phần; có số thắng/hòa/thua và mẫu số.
- `coverage.csv`: **648 dòng**, đủ bốn trạng thái × 162 lượt ghép.
- `base_intersections.csv`: **972 dòng**, mỗi kịch bản/dung sai có
  hai phía (kịch bản và cơ sở), mỗi phía ba cách, cùng nhóm giao.
  Cột cấu hình đầu dòng định danh cặp đang so; các cột `evaluated_*`
  ghi đúng cấu hình thực được chấm ở từng phía, kể cả mục tiêu 95%
  của cơ sở khi phía kịch bản có mục tiêu khác. Nhóm rỗng có kết
  quả null, không biến thành chi phí 0.
- `holding_rescaling_checks.csv`: **27 dòng** kiểm tra nhân tỷ lệ.

Trong mỗi `lead_03/`, `lead_07/`, `lead_14/`:

- `cumulative_forecasts.parquet`, `forecast_manifest.json`,
  `forecast_diagnostics.csv`: dự báo tổng/nguồn và chỉ số chỉ dùng
  các đích kết thúc trong validation. Mỗi L có **199.584 dòng**
  dự báo, ba L có **598.752 dòng**; đây là số dự kiến từ số khóa.
- `candidate_paths.parquet`: **32.076 dòng/L**, toàn bộ ứng viên,
  kết quả lượng và chi phí cơ sở. Không chỉ lưu ứng viên thắng.
- `candidate_grid.csv`, `thresholds.npz`: lưới và ngưỡng/trạng thái
  đầu, danh sách id theo trục để đối chiếu lại đường bất kỳ.
- `matched_candidates.parquet`: **48.114 dòng/L**, gồm cấu hình
  được ghép hoặc dòng null có trạng thái, đủ ba cách × 297 chuỗi ×
  27 kịch bản trong L × hai dung sai; toàn bộ **144.342 dòng**.
- `cohort_status.parquet`: **16.038 dòng/L**, toàn bộ **48.114
  dòng**, giữ cả trường hợp chưa so được.
- `selected_daily.parquet`, `replay_checks.csv`: nhật ký các đường
  được chọn không lặp và bằng chứng replay. Nhật ký **không chứa
  cột tiền** vì được dùng lại ở nhiều mức chi phí; `action_level`
  là Q với cách cố định hoặc S với hai cách (s,S). Số đường replay
  thực tế phụ thuộc ứng viên được chọn và sẽ báo sau lần chạy.

Code: [sensitivity.py](../src/simulation/sensitivity.py),
[run_sensitivity.py](../src/simulation/run_sensitivity.py).
Sau khi runner hoàn tất cục bộ, sinh viên chạy/gửi output; chỉ
commit mục 2 sau khi đã xác nhận ổn, rồi mới làm biểu đồ mục 3.

## Chẩn đoán trong quá trình kiểm tra cục bộ

Run đầu `acd63b7476c741009447f0dee601ed7a` được giữ **FAILED**:
L=3 đã tái tạo đúng bảng ứng viên/ghép và replay 3.473 đường; nguồn
dự báo L=7 `e148573762ae449b962325395c2e57e5` đã FINISHED. Runner
dừng ở kiểm tra metadata do tuple trong bộ nhớ khác list sau đọc
JSON, không phải do số dự báo bị đổi. Đã chuẩn hóa cả hai phía và
thêm hai ca test cho nguồn mới/nguồn đọc JSON; không sửa artifact
run lỗi hoặc dự báo nguồn. Lần tiếp theo tạo run mới, có thể dùng
cache L=7 sau xác minh. Không coi run FAILED là kết quả đủ 81 kịch bản.

## Kết quả kiểm tra cục bộ và số cần đối chiếu

Ngày 25/11/2026, run **`71c5bf3586404bd898eca563e3654682`** đã
**FINISHED** cả cục bộ và MLflow. Xem
[run_info.json](../reports/simulation/week9_sensitivity/71c5bf3586404bd898eca563e3654682/run_info.json)
và [protocol.json](../reports/simulation/week9_sensitivity/71c5bf3586404bd898eca563e3654682/protocol.json).

- **81 kịch bản, 162 lượt ghép, 96.228 đường chuỗi–ứng viên**.
- Replay **9.771 đường** không lặp được chọn: L=3 có **3.473**,
  L=7 có **3.296**, L=14 có **3.002**. Đủ nhật ký 168 ngày mỗi
  đường, tổng 1.641.528 dòng nhật ký.
- **27 kiểm tra quy đổi lưu kho đạt**. Bảng cơ sở khớp số chưa làm
  tròn của nguồn tuần 6–8 tại cả hai dung sai, không đổi lịch sử.
- Bốn bảng tổng hợp đúng **729/486/648/972 dòng** như mô tả trên.
  Đủ **144.342 dòng** lựa chọn/trạng thái của ba cách và **48.114
  dòng** trạng thái chuỗi–kịch bản–dung sai. Tổng dự báo **598.752
  dòng** ở ba L.
- Tải lại từ MLflow **69 file**, gồm 68 artifact trong manifest
  và `run_info.json`, đều khớp checksum. Run FINISHED chiếm khoảng
  **61,21 MiB**, không tính model/cache ở `mlruns` và dữ liệu xử lý.
- Kiểm tra độc lập toàn bộ dữ liệu xuất: không trùng khóa; mỗi
  nhóm ghép giữ ba cách cùng mẫu số; **41.724 bộ ba** đạt ngưỡng
  lượng đáp ứng nguyên và dung sai. Ca chưa ghép không có cấu hình/
  chi phí/tỷ lệ được chọn; ca không nhu cầu giữ tổng nhu cầu 0.
- **14 tests mới đạt** (15,61 giây), Ruff đạt. Toàn repo
  **684 passed, 2 warnings in 115.36s**; hai cảnh báo cũ từ
  SQLAlchemy/MLflow và quyền ghi cache pytest trong sandbox.

Thời gian đo của run FINISHED khoảng **383,34 giây**, ghi trước
bước tải lại artifact. Lần này có cache L=3/L=7 và còn học mới L=14;
chạy cùng lúc với kiểm thử hồi quy, không phải benchmark huấn luyện
toàn bộ từ đầu hoặc cam kết tốc độ trên máy khác. Lần sinh viên chạy
có thể dùng cache đã có ở cả ba L, vẫn phải chấm/replay/kiểm tra.

Các số trên xác nhận runner đã chạy/lưu đủ giao thức. Phần biểu đồ,
phân tích thắng/thua và viết kết quả tuần 9 thực hiện ở mục 3–5 sau
nhịp xác nhận/commit tương ứng. Chưa có xác nhận output mục 2 của
sinh viên; chưa commit mục này.

Khi gửi output, chỉ cần phần cuối lệnh runner có Run ID, FINISHED,
81/162/96.228/9.771 và 27 kiểm tra đạt, cùng kết quả hai lệnh pytest.
Nếu có lỗi, gửi cả traceback; giữ thư mục lỗi để đối chiếu.

## Sinh viên xác nhận mục 2

Ngày 25/11/2026: run sinh viên **`3e40465ccffa4361b773822d313f623e`**
FINISHED, đủ 81/162/96.228/9.771, cơ sở khớp và 27 kiểm tra đạt.
Đã kiểm tra manifest: **68 artifact giống từng byte** run tham
chiếu; bốn bảng tổng hợp giống nhau, run_info chỉ khác thông tin
lần chạy. 14 tests riêng đạt **11,58 giây**; toàn repo **684 passed,
1 warning in 98.96s**. Cảnh báo còn lại từ SQLAlchemy/MLflow đã biết.

Run chạy lặp `6c058cdde3414fd5b690a30694d814e2` cũng đã FINISHED;
giữ lịch sử, không coi là thí nghiệm độc lập. Không còn run RUNNING
trong các lần chạy mục 2 đã ghi. Dùng run sinh viên `3e40465...` làm
nguồn ghim cho mục 3, không tự chọn thư mục mới nhất.
