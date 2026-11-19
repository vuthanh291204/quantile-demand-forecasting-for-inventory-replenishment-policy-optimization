# Tuần 7, mục 5 — Ghi thí nghiệm GRU vào MLflow

**Ngày thực hiện: 19/11/2026. Trạng thái:** sinh viên đã gửi output đạt;
receipt, source và metrics đã đối chiếu, mục 5 được xác nhận. Mục 4 đã xác
nhận và commit `68842b7`.

Code: [log_gru.py](../src/forecast/log_gru.py), cấu hình:
[gru_tracking.toml](../configs/gru_tracking.toml). Dùng lại SQLite
`mlruns/mlflow.db` và artifact store `mlruns/artifacts/` của dự án.
Experiment mới: **`week7-pytorch-forecasting`**.

## Run này ghi kết quả nào?

Nguồn mặc định được ghim vào run huấn luyện sinh viên đã xác nhận:
`0b35bc95916a47cbbd179cfc0ed20738`, trong
`reports/pytorch/training_first_window/`. Script không tự lấy thư mục
mới nhất. Có thể truyền nguồn hoàn tất khác bằng `--source-dir <đường_dẫn>`.

Lệnh này **ghi lại một lần học đã hoàn tất**, không fit hoặc suy luận
lại mô hình, không đọc lại nhãn nhu cầu. MLflow Run ID là mã của lần
ghi vào MLflow; source training run ID là mã của lần học ở mục 4.
Hai mã khác nhau và được nối bằng tag `source_training_run_id`.

Thời điểm bắt đầu run MLflow là thời điểm ghi lại. Thời gian học vẫn
lấy từ nguồn: `source_fit_seconds` khoảng 71,06 giây, không dùng thời
gian chạy logger thay cho thời gian học. Tag `retrospective_import=true`
và `trained_in_this_command=false` nói rõ điều này.

Chạy lại tạo MLflow run mới, giữ các run cũ và toàn bộ nguồn huấn luyện.
Việc chạy lại cùng nguồn không tạo thêm bằng chứng cải thiện mô hình.

## MLflow lưu gì?

- **Params:** cấu hình mô hình, ngân sách học, cửa sổ, đặc trưng và cách
  chia dữ liệu, lấy từ `effective_config.json` đã lưu khi học.
- **Metrics tóm tắt:** best epoch 25, stopped epoch 30, pinball chọn
  mô hình, pinball từng phân vị/raw/clipped, số mẫu/dòng/bước học và thời
  gian từ run nguồn.
- **Metrics từng epoch:** loss train raw, validation raw/clipped, điểm
  tốt nhất tới lúc đó, số epoch chưa cải thiện và thời gian; `step`
  chính là số epoch. Có bảy đường số, mỗi đường đủ 30 điểm.
- **Artifacts:** 24 file nguồn đã kiểm tra, trong `source/`: checkpoint,
  dự báo, bảng điểm, lịch sử, cấu hình và snapshot code; thêm manifest
  checksum, môi trường, code/config logger và biên nhận kiểm tra đọc lại.
- **Tags:** model đã học ở nguồn, test chưa chấm, cửa sổ dùng lựa chọn
  chưa phải đánh giá độc lập; nguồn run, lý do dừng và Git của logger.
  Code lúc học nằm trong snapshot nguồn; Git logger không được diễn
  giải thành commit tại thời điểm huấn luyện.

Hai metric dễ nhầm:

- `selection_clipped_pinball` là điểm của mô hình **được chọn ở epoch 25**,
  khoảng 0,38598381.
- `epoch_validation_clipped_pinball` là đường loss theo epoch. Giá trị
  cuối tại epoch 30 khoảng 0,39102305, khác điểm tốt nhất.

Trong UI, chọn trục ngang **Step** khi xem đường loss. Không dùng thời
gian ghi các metric vào MLflow để suy ra thời lượng từng epoch; các
thời lượng thực tế đã nằm trong lịch sử nguồn.

`source/training/run_info.json` vẫn có `mlflow_run_created=false` vì
lệnh học mục 4 chưa tạo run MLflow lúc đó. File này là lịch sử nguyên
trạng; biên nhận của mục 5 ghi MLflow Run ID mới.

## Kiểm tra trước và sau khi ghi

Trước khi tạo run, kiểm tra nguồn FINISHED, cờ hoàn tất, checksum bốn
artifact chính và toàn bộ snapshot; cấu hình, số mẫu/bước, quy tắc dừng
sớm, epoch nhỏ nhất, metadata checkpoint, đầy đủ khóa dự báo và các
bảng điểm phải nhất quán. Từ chối nguồn kiểm tra kiến trúc một bước,
nguồn đã dùng test, nguồn thiếu/sai checksum hoặc sai logic chọn epoch.

Sau khi ghi, đọc lại qua MLflow: params, metric tóm tắt, toàn bộ đường
loss và tải lại 24 artifact để đối chiếu checksum. Nếu kiểm tra đọc lại
thất bại, run mới được đánh dấu FAILED. Nguồn và các run cũ giữ nguyên.
Đây là kiểm tra ghi dữ liệu đúng, không phải huấn luyện/đánh giá mới.

Biên nhận được ghi vào `reports/pytorch/mlflow_import/<MLflow Run ID>/receipt.json`
và artifact `tracking/receipt.json`. `.gitattributes` giữ nguyên byte
biên nhận; MLflow DB, artifact store và bản tải kiểm tra trong `mlruns/`
được Git bỏ qua. Cần giữ/sao lưu `mlruns/` nếu muốn giữ lịch sử MLflow
trên máy, ngoài các bản source và receipt đã lưu trong repo.

## Lệnh để sinh viên xác nhận

Từ thư mục gốc với `.venv` đang kích hoạt:

```powershell
python -m src.forecast.log_gru
python -m pytest tests/test_gru_tracking.py -q
python -m pytest -q
```

Output cần đối chiếu: experiment, Run ID, FINISHED, source `0b35bc...`,
best epoch 25, điểm 0,38598381, `Read-back verified: 30 epochs; 24 source artifacts`.
Gửi cả dòng `Saved MLflow receipt`.

Để mở UI, dùng terminal riêng và giữ lệnh chạy:

```powershell
mlflow ui --backend-store-uri sqlite:///mlruns/mlflow.db --host 127.0.0.1 --port 5000
```

Mở `http://127.0.0.1:5000`, chọn experiment `week7-pytorch-forecasting`
và Run ID khớp terminal. Xem Params, Metrics và Artifacts `source/model`,
`source/training`, `source/snapshot`. Cách mở giống [tuần 3](week3_mlflow.md).

## Kết quả cục bộ, chờ sinh viên xác nhận

MLflow run `b96672d592fc4bdda9a84e69dde5c0ba` FINISHED, nguồn run sinh
viên đã ghim; đọc lại đúng 30 epoch và 24 artifact. Best epoch và điểm
giữ nguyên. Không học/suy luận lại và không chấm test.

16 tests mới đạt: nguồn hợp lệ, hai lần ghi giữ run riêng, đọc lại
params/metrics/curves/checkpoint, không sửa nguồn; từ chối lỗi checksum,
snapshot ngoài nguồn, nguồn smoke/test, epoch/bộ đếm/điểm/khóa sai kể
cả khi đã cập nhật checksum. Cố tình làm mất đường metric để kiểm tra
run mới được đánh FAILED. Ruff đạt.

Toàn repo: `491 passed, 2 warnings in 42.54s`. Hai cảnh báo cũ MLflow
và quyền ghi cache pytest trong sandbox.

Sinh viên gửi MLflow run `d450c1c171914e809d2b470d8fe87dbc` FINISHED.
Receipt chỉ khác mã run và thời gian ghi so với tham chiếu; source hashes
và mọi metric tóm tắt giống nhau. Đủ 30 epoch/24 artifact. Kiểm thử:
`16 passed, 1 warning in 8.31s`, toàn repo
`491 passed, 1 warning in 30.08s`; cảnh báo deprecation MLflow đã biết.
Mục 5 được xác nhận; commit tiếng Anh trước khi làm mục 6.
Commit mục 5: `b01d24b`, `Track archived GRU experiments in MLflow with verified artifacts`.

API logging đối chiếu với [tài liệu MLflow](https://mlflow.org/docs/latest/ml/tracking/tracking-api/).
