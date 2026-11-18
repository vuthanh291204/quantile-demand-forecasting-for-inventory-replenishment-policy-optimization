# Tuần 7, mục 3 — GRU nhiều phân vị và pinball loss

**Trạng thái:** sinh viên đã gửi output, cả hai lần kiểm tra và bộ tests
đều khớp; mục 3 được xác nhận. Mục 2 đã commit `0268c36`.

Code: [gru_model.py](../src/forecast/gru_model.py), lệnh kiểm tra:
[check_gru.py](../src/forecast/check_gru.py), tham số:
[gru.toml](../configs/gru.toml).

## Mô hình xử lý dữ liệu như thế nào?

Một GRU chung học từ nhiều chuỗi sản phẩm–cửa hàng. GRU đọc lần lượt
28 ngày lịch sử và tạo một vector tóm tắt. Các cổng trong GRU học cách
giữ hoặc thay thông tin của những ngày đã đọc. Cấu hình đầu tiên dùng
một lớp GRU, 64 chiều trạng thái, dropout 0.

Tên sản phẩm, cửa hàng và các nhóm sự kiện được chuyển thành vector
8 chiều bằng các bảng **embedding** có tham số học được. Mã nhóm chưa
biết 0 có vector 0. Thông tin ngày đích dùng lịch và sự kiện được giả
định biết trước, giống giả định đã ghi của dự án.

Với mỗi ngày cần dự báo, ghép vector lịch sử, thông tin sản phẩm/cửa
hàng, lịch/sự kiện ngày đó, bước dự báo chia horizon và `log1p` của tỷ
lệ số bán/giá đã biết tại mốc. Một mạng nhỏ với lớp ẩn 64 chiều dùng
chung cho các ngày xuất bốn giá trị q05/q50/q90/q95. Các mức phân vị
được đọc từ `quantiles.toml`; kích thước cửa sổ lấy từ mục 2.

Đây là các **lựa chọn kỹ thuật ban đầu**, chưa được tối ưu hoặc chọn
theo điểm validation/test. Chọn GRU để làm ứng viên đầu tiên; chưa có
kết quả so sánh GRU với LSTM.

Hàm `forward` chỉ đọc bảy nhóm tensor đầu vào: lịch sử số, lịch sử mã
sự kiện, lịch tương lai, mã sự kiện tương lai, mã nhóm tĩnh, tỷ lệ số
bán và giá tại mốc. Các trường `target`, `id`, `is_open`, `target_days`
không đi vào mạng. Không dùng số bán thật của một ngày tương lai để
tạo dự báo cho ngày kế tiếp bên trong horizon.

Đầu ra có dạng **(batch, 28 ngày, 4 phân vị)**. Mạng xuất ở đơn vị đã
chuẩn hóa rồi nhân với `scale` của mẫu để trả về **đơn vị số bán/ngày**.
Nhãn mục 2 giữ đơn vị gốc, nên loss không trộn hai hệ đơn vị.

## Pinball loss dùng để học phân vị

Gọi `e = số bán thật - dự báo`, mức phân vị là `q`:

```text
pinball = max(q * e, (q - 1) * e)
```

Ví dụ tính tay tại q90: thật 10, đoán 0 thì loss 9; thật 10, đoán 20
thì loss 1. Cùng lệch 10 nhưng dự báo thấp chịu trọng số lớn hơn. Đây
là quy tắc toán học để học phân vị, **không phải chi phí thiếu hàng**,
cũng không có nghĩa kho đạt mức đáp ứng theo lượng 90%.

Hàm loss lấy trung bình qua mẫu, ngày và bốn phân vị, trên đơn vị gốc.
Mỗi mức phân vị có trọng số bằng nhau. Khi train, giữ các nhãn thô,
kể cả ngày đóng cửa, theo quy tắc LightGBM đã có. Mask boolean tùy
chọn phục vụ chấm các ngày được tính: ngày bị loại không góp vào cả
tử và mẫu số; mask rỗng báo lỗi. Điểm validation theo chuỗi/cửa sổ sẽ
được tổng hợp đúng giao thức khi huấn luyện và so sánh ở các mục sau.

Bốn đầu ra độc lập có thể âm hoặc đảo thứ tự. Giữ **raw** và bản chính
**clipped = max(raw, 0)** như LightGBM tuần 4; chưa sắp xếp hay thêm
ràng buộc thứ tự. Việc này cho phép báo trung thực crossing và chất
lượng từng phân vị. Các dự báo giữ số thực; quy tắc đặt hàng nguyên
không âm được xử lý trong chính sách mô phỏng.

Đây là dự báo **từng ngày**. Chưa thay mô hình phân vị tổng nhu cầu
tuần 6; không cộng các phân vị ngày để coi là phân vị tổng nhiều ngày.

## Lệnh kiểm tra kiến trúc làm gì?

`check_gru` dùng đúng dữ liệu cửa sổ mục 2, tạo mô hình và thực hiện
**đúng một bước Adam trên một batch train** với learning rate 0,001.
Đây là lựa chọn kiểm tra kỹ thuật; chưa là huấn luyện ứng viên đầy đủ
hoặc lựa chọn learning rate bằng validation.

Lệnh kiểm tra gradient hữu hạn, khác 0; tham số được cập nhật; đầu
ra có đúng kích thước. Chạy suy luận cho đủ 297 chuỗi ở cửa sổ đầu
d_1606–d_1633 nhưng không chấm nhãn validation. Thay mọi doanh số/giá
sau d_1605 bằng số sai phải giữ nguyên toàn bộ dự báo của mô hình.

Mỗi lần tạo thư mục mới `reports/pytorch/architecture_smoke/<mã>/`:

- `smoke_checkpoint.pt`: trọng số sau một bước kiểm tra, cấu hình,
  danh sách nhóm, schema đầu vào và metadata.
- `run_info.json`: shape, số tham số, loss trên batch train trước/sau
  một bước, checksum nguồn/code/checkpoint và kết quả kiểm tra.

Checkpoint được đánh dấu `stage=architecture_smoke`, `optimizer_steps=1`,
`full_training_completed=false`. Đây chưa phải mô hình dùng để so với
LightGBM hay đưa vào demo. Lưu rồi nạp lại phải cho cùng dự báo; loader
kiểm tra schema và nạp bằng `weights_only=True`. Chưa có run MLflow.

Loss giảm trên một batch chỉ cho biết bước học chạy được; chưa chứng
minh chất lượng dự báo hoặc lợi ích đặt hàng. Mục 4 mới huấn luyện đầy
đủ và dừng sớm bằng validation; mục 5 ghi thí nghiệm MLflow.

## Sửa file requirements không đọc được

`requirements.txt` ban đầu có BOM `FF FE`, là **UTF-16 LE**, với 3.756
byte NUL. Định dạng này có thể khiến IDE xem file như dữ liệu nhị phân.
Đã đổi sang UTF-8, xuống dòng LF. Theo yêu cầu cập nhật của sinh viên:

- `requirements.txt` chỉ ghi tên gói, không có phiên bản; hiện 200 tên,
  gồm `torch`. Tên cài đặt/import của PyTorch là `torch`, không phải `pytorch`.
- `requirements-lock.txt` giữ 194 pin cũ và bổ sung đúng sáu gói đã cài
  ở bước PyTorch: filelock, mpmath, networkx, setuptools, sympy, torch.
  Tổng 200 pin khớp các phiên bản đang cài; PyTorch là `torch==2.15.0+cpu`.
- Lock thêm nguồn CPU chính thức bằng `--extra-index-url` để lệnh
  `python -m pip install -r requirements-lock.txt` tìm được bản `+cpu`.
- `requirements-torch-cpu.txt` giữ các pin bổ sung CPU, phục vụ các lệnh
  cũ. Cài đầy đủ bằng lock hiện tại đã bao gồm bộ này.

Kiểm tra cú pháp và hai tập tên/pin khớp; 194 pin cũ giữ nguyên. Pip dry-run
offline trên môi trường đã cài đạt, `pip check` báo không có phụ thuộc lỗi.
Đây chưa phải kiểm tra cài mới trên môi trường sạch.

Hai file `requirements-lock.txt`, `requirements-torch-cpu.txt` đã ở
UTF-8 và không có byte NUL. Bộ bổ sung PyTorch CPU vẫn cài riêng theo
file tương ứng. Nếu IDE còn giữ thông báo cũ, đóng rồi mở lại tab
`requirements.txt` để đọc nội dung vừa lưu.

## Cách chạy để sinh viên xác nhận

Từ thư mục gốc với `.venv` đang kích hoạt:

```powershell
python -m pip check
python -m src.forecast.check_gru
python -m pytest tests/test_gru_model.py -q
python -m pytest -q
```

Output gồm dòng `Saved architecture check` để đối chiếu file xuất.
Sinh viên đã gửi kết quả đạt; huấn luyện đầy đủ ở mục 4 là phần tiếp theo.

## Kết quả cục bộ và xác nhận của sinh viên

Nguồn tham chiếu: `ebff687d42d14f8ab0b33cbe04a65cb0`,
[metadata](../reports/pytorch/architecture_smoke/ebff687d42d14f8ab0b33cbe04a65cb0/run_info.json).

- 32.740 tham số; các mức phân vị `(0.05, 0.5, 0.9, 0.95)`.
- Đầu ra batch train `(256, 28, 4)`, hai batch suy luận lần lượt
  `(256, 28, 4)` và `(41, 28, 4)`, đủ 297 chuỗi cửa sổ đầu.
- Đúng một bước Adam trên batch train: pinball `2.47179413` → `2.28574538`;
  chuẩn L2 gradient `4.13472080`, hữu hạn và khác 0.
- Cập nhật tham số, thay đổi dữ liệu tương lai và lưu/nạp: đều PASS.
- 32 tests mới đạt; toàn dự án `453 passed, 2 warnings in 55.63s`.
  Ruff đạt; hai cảnh báo cũ MLflow và quyền ghi cache pytest trong sandbox.

Tests gồm pinball tính tay, chiều gradient khi dự báo thấp/cao, đối chiếu
hàm NumPy đã có, mask/dtype/shape sai; nhãn không ảnh hưởng forward,
đổi về đơn vị gốc, giữ raw/clipped/crossing, nhóm chưa biết, batch thiếu,
học trên ví dụ tự tạo và lưu/nạp với schema/vocabulary/dtype khớp.
Các số loss trên là kiểm tra một batch train, không phải điểm validation.

Sinh viên chạy hai lần: `32774291767b41e78b4a549add9f7b8a` và
`d5db10e47e04461eaf87bf0dc706769d`. Metadata và từng tensor trọng số
đều khớp tham chiếu. Kiểm thử sinh viên: `32 passed in 4.22s`, toàn repo
`453 passed, 1 warning in 37.58s`; cảnh báo deprecation MLflow đã biết.
Mục 3 đã xác nhận, gồm chỉnh cấu trúc requirements theo yêu cầu mới.

Nguồn đối chiếu API: [GRU của PyTorch](https://docs.pytorch.org/docs/2.15/generated/torch.nn.GRU.html),
[Embedding](https://docs.pytorch.org/docs/2.15/generated/torch.nn.Embedding.html),
[torch.load](https://docs.pytorch.org/docs/2.15/generated/torch.load.html).
