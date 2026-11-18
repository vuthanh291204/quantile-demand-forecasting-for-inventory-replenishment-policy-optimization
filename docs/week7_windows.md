# Tuần 7, mục 2 — Dữ liệu cửa sổ cho PyTorch

**Trạng thái:** sinh viên đã gửi output và xác nhận chuyển sang mục 3;
các artifact và kiểm thử khớp tham chiếu. Mục 1 đã commit `b8d41ed`.
Định hướng chung ở [week7_pytorch.md](week7_pytorch.md).

## Một mẫu là gì?

Một mẫu là **một sản phẩm–cửa hàng tại một mốc dự báo**. Cấu hình đầu
tiên dùng 28 ngày quá khứ và dự báo trực tiếp 28 ngày sau mốc. Ví dụ
đứng cuối d_1605:

- Đầu vào doanh số/giá lịch sử: d_1578–d_1605, đúng thứ tự thời gian.
- Lịch của các ngày cần dự báo: d_1606–d_1633.
- Khi học, nhãn là 28 số bán của các ngày đích. Khi dự báo, Dataset
  không có trường nhãn `target`, không đưa số bán thật tương lai vào X.

28 ngày nhìn lại, stride 28 và batch 256 là **lựa chọn kỹ thuật ban đầu**,
chưa được tối ưu hoặc chứng minh tốt hơn. Horizon lấy từ `split.toml`;
các lựa chọn còn lại ở [torch_windows.toml](../configs/torch_windows.toml).

Các mốc train lùi từ `cutoff - horizon`, cách nhau 28 ngày. Mọi nhãn
của một mẫu phải kết thúc trước hoặc tại cutoff. Giữ quy tắc đủ lịch sử
của LightGBM tuần 4, sau đó yêu cầu toàn bộ đoạn đầu vào nằm từ lần bán
dương đầu tiên trở đi. Với cấu hình hiện tại, điều kiện LightGBM cần
28 ngày **trước** mốc và quan sát tại mốc, dù chuỗi đầu vào chỉ lấy 28
ngày gần nhất tính cả mốc. Cách giữ điều kiện này giúp đối chiếu đúng
cùng khóa mẫu, không chỉ cùng số mẫu.

## Dữ liệu đưa vào mô hình

Một mẫu trả về các nhóm sau; DataLoader thêm chiều batch ở đầu:

- `past_numeric`: `(28, 11)`, float32. Gồm số bán đã chia tỷ lệ, giá so
  với giá tại mốc và chín cột lịch.
- `future_numeric`: `(28, 9)`, float32. Chỉ có lịch ngày đích: sin/cos
  thứ trong tuần, sin/cos tháng, ngày trong tháng chia 31, năm chuyển
  bằng `(year - 2000) / 100`, SNAP, cờ sự kiện và cờ đóng cửa.
- `past_categorical`, `future_categorical`: `(28, 4)`, int64. Mã của
  tên/loại sự kiện thứ nhất và thứ hai.
- `static_categorical`: `(4,)`, int64. Mã sản phẩm, bộ phận, cửa hàng
  và bang; đây là mã nhóm, không có ý nghĩa lớn/nhỏ về nghiệp vụ.
- `scale`, `origin_price`: mỗi trường `(1,)`, float32; giúp đổi đơn vị
  đầu ra và dùng thông tin giá đã quan sát.
- `target`: `(28,)`, float32, **số bán gốc chưa chia tỷ lệ**; chỉ có ở
  Dataset train. Khi chấm mô hình sau này phải xuất dự báo về đơn vị gốc.
- `id`, `origin_day`, `target_days`: khóa để ghép đúng dự báo và nhãn.
  `is_open` là cờ ngày mở cửa, phục vụ cách chấm đã có của dự án.

Các cột lịch dùng phép chuyển cố định; không học hằng số từ validation.
Tên cột và thứ tự lưu trong metadata. Không dùng `volume_group`,
`mean_live`, `first_date`, `live` hoặc thống kê EDA toàn giai đoạn.

**Tỷ lệ số bán của từng cửa sổ** bằng `max(trung bình số bán ngày mở
cửa trong 28 ngày lịch sử, 1)`. Đầu vào số bán được chia cho tỷ lệ đó.
Tất cả lượng này chỉ đọc tới mốc của mẫu, kể cả mẫu train. Cửa sổ toàn
0 dùng tỷ lệ 1 để tránh chia 0; số 1 là quy ước kỹ thuật. Giá lịch sử
chia cho giá tại mốc; giá tại mốc vẫn được trả riêng. Không dùng giá
thật của ngày tương lai. Chưa có bằng chứng chuẩn hóa này tăng chất lượng.

Danh sách mã nhóm chỉ học từ lịch sử đến cutoff của lần fit. Mã 0 dành
cho nhóm chưa biết, mã đã biết bắt đầu từ 1. Sự kiện không có tên được
biểu diễn bằng nhóm `none` đã biết, khác nhóm chưa biết. Không học thêm
nhóm mới từ lịch validation khi dùng cùng mô hình.

Các giả định cũ vẫn giữ: lịch/SNAP biết trước tại mốc; doanh số đại diện
nhu cầu; 25/12 đóng cửa. Giữ ngày đóng cửa trong chuỗi lịch sử và nhãn
thô, có cờ nhận diện; loại khỏi trung bình dùng làm tỷ lệ. Chấm dự báo
sau này loại ngày đóng cửa như tuần 4. Đổi nhu cầu ngày đóng cửa thành
0 để chạy tồn kho là việc của adapter mô phỏng.

## Kiểm tra dữ liệu và chống rò rỉ

Code chuẩn bị ở [torch_windows.py](../src/data/torch_windows.py), lệnh
kiểm tra ở [inspect_torch_windows.py](../src/data/inspect_torch_windows.py).

- Cắt dữ liệu tới cutoff trước khi tạo train và học danh sách nhóm.
- Xóa số bán/giá tương lai trước khi tạo đầu vào dự báo; giữ các trường
  lịch được giả định biết trước. Dataset dự báo không trả nhãn thật.
- Giữ thứ tự ngày trong từng mẫu; không vượt biên sản phẩm/cửa hàng,
  không dùng những ngày chưa bắt đầu bán. Báo lỗi khi thiếu lịch,
  giá lịch sử không hợp lệ hoặc mã đặc trưng tĩnh thay đổi trong chuỗi.
- Đối chiếu đầy đủ khóa train với bảng LightGBM hiện có. Hai mô hình
  sẽ dùng cùng mẫu/nhãn và mốc chia; cách biểu diễn đặc trưng khác nhau,
  nên kết quả sau này là so hai pipeline, chưa tách riêng tác động kiến trúc.
- Thay doanh số/giá **sau cutoff** bằng giá trị sai: toàn bộ mẫu train,
  nhãn train và danh sách nhóm phải giữ nguyên.
- Với từng mốc của sáu cửa sổ validation, thay mọi số bán/giá **sau mốc**
  bằng giá trị sai: toàn bộ đầu vào dự báo phải giữ nguyên.

Ở lệnh audit, danh sách nhóm fit đến d_1605 được giữ xuyên sáu cửa sổ
để kiểm tra thao tác tạo đầu vào. Đây chưa phải chạy backtest mô hình.
Khi huấn luyện/backtest ở các mục sau, học lại danh sách nhóm cùng mô
hình tại mỗi cutoff theo giao thức đã chốt, không dùng nhóm tương lai.

Dataset lưu dữ liệu nền và vị trí cửa sổ; chỉ lấy mảng của mẫu khi cần,
không nhân bản sẵn mọi cửa sổ thành một khối tensor lớn.
Lớp dùng giao thức `__len__`/`__getitem__`, DataLoader tự chuyển NumPy
thành tensor theo [tài liệu PyTorch](https://docs.pytorch.org/docs/2.15/data.html#map-style-datasets).
`shuffle=True` chỉ đổi thứ tự các **mẫu train** đã tạo, không tráo ngày
trong mẫu hay thay cách chia dữ liệu theo thời gian.

## Lệnh chạy và file cần đối chiếu

Từ thư mục gốc, với `.venv` đã kích hoạt:

```powershell
python -m src.data.inspect_torch_windows
python -m pytest tests/test_torch_windows.py -q
python -m pytest -q
```

Mỗi lần audit tạo thư mục mới dưới `reports/pytorch/window_data/<mã>/`:

- `train_windows.csv`: khóa mẫu và các mốc bắt đầu/kết thúc lịch sử, nhãn.
- `validation_windows.csv`: các mốc dự báo cho toàn bộ chuỗi và cửa sổ.
- `vocabulary.json`: danh sách nhóm và cutoff đã dùng fit.
- `run_info.json`: checksum dữ liệu/code/cấu hình, kích thước batch,
  số mẫu và kết quả kiểm tra thay đổi tương lai; cờ chưa học/chấm mô hình.

Đây là metadata và chỉ mục để tái tạo Dataset, không phải dự báo đã học.
Chưa tạo run MLflow ở mục 2. Giữ nguyên tất cả kết quả cũ. Mục 2 được
xác nhận; commit tiếng Anh trước khi xây GRU/LSTM ở mục 3.

## Kết quả cục bộ và xác nhận của sinh viên

Audit tham chiếu: `e2c92bd45ad4449d8ebae4d73b3d721b`,
[metadata](../reports/pytorch/window_data/e2c92bd45ad4449d8ebae4d73b3d721b/run_info.json).

- 13.852 mẫu train, 297 chuỗi, 56 mốc d_37–d_1577; 387.856 ngày nhãn,
  nhãn cuối cùng d_1605. Khóa train khớp bảng LightGBM hiện có.
- Sáu mốc validation d_1605/1633/1661/1689/1717/1745, mỗi mốc 297 mẫu;
  tổng 1.782 cửa sổ, tương ứng 49.896 ngày đích d_1606–d_1773.
- Thay dữ liệu sau cutoff không đổi train; cả sáu kiểm tra thay doanh
  số/giá tương lai không đổi đầu vào dự báo. Dataset dự báo không có nhãn.
- Batch train: lịch sử `(256, 28, 11)`, nhãn `(256, 28)`; float32.
- 24 tests mới đạt; toàn repo `421 passed, 2 warnings in 54.21s`.
  Ruff đạt. Hai cảnh báo cũ: deprecation MLflow và quyền cache pytest.

Các tests có ca tính tay về ngày/chuỗi/tỷ lệ/nhãn, ca đổi nhãn train
sau một mốc không làm đổi đầu vào tại mốc đó, ngày đóng cửa, lịch sử
toàn 0, sản phẩm chưa bán, thiếu ngày/giá, nhóm sự kiện chưa biết,
DataLoader với batch cuối thiếu mẫu và vòng ghi/đọc artifact.

Chưa có mô hình M5, điểm dự báo, chi phí tồn kho mới hoặc kết luận cải
thiện. Các file xuất và số đo trên dùng làm tham chiếu để đối chiếu
output sinh viên.

Sinh viên gửi audit `1a20398bdfed4a3bab59710ad5b63fa4`: cả bốn file
CSV/JSON giống tham chiếu theo từng byte. Kiểm thử người thực hiện:
`24 passed in 4.14s`, toàn repo `421 passed, 1 warning in 35.72s`;
cảnh báo deprecation MLflow đã biết. Đã xác nhận mục 2.
Commit mục 2: `0268c36`, `Prepare leakage-checked PyTorch demand window datasets`.
