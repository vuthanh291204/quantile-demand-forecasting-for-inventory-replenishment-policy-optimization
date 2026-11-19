# Tuần 7 — Thử PyTorch và đánh giá khả năng tích hợp

Ngày bắt đầu: 18/11/2026. Tuần 1–6 đã hoàn tất; tuần 7 triển khai từng
mục theo file tiến độ sinh viên cung cấp. Định hướng ưu tiên nằm trong
[mục tiêu sản phẩm](project_objectives.md), giả định và lịch sử kết quả
ở [assumptions.md](assumptions.md).

**Tuần 7 hoàn tất ngày 19/11/2026.** Output sinh viên mục 6 khớp tham
chiếu; mục 7 nhận xét và bàn giao đã hoàn thiện theo yêu cầu commit
luôn, không chờ xác nhận thêm. Xem [báo cáo tuần 7](../reports/week7_pytorch.md)
và [bàn giao tuần 8](week8_handoff.md).

## Tình trạng đầu tuần

- Dữ liệu đã xử lý: 297 chuỗi FOODS ở CA_3, TX_2, WI_1, 576.477 dòng,
  d_1–d_1941; kiểm tra cục bộ không trùng khóa `id + d`.
- Train đến d_1605; validation d_1606–d_1773; test d_1774–d_1941.
  Tập con được chọn bằng thống kê toàn giai đoạn; hạn chế chọn mẫu này
  đã được ghi nhận, tiếp tục giữ tập con để so sánh nhất quán.
- Baseline điểm mạnh trên validation: ETS và trung bình trượt 28 ngày.
  LightGBM điểm tuần 3 chưa vượt hai baseline này theo RMSSE trung bình.
- LightGBM phân vị ngày tuần 4: q05/q50/q90/q95, dự báo trực tiếp 28 ngày.
  Run validation đã xác nhận: `6677b9628294457fb1a3df04056875d1`, 49.896
  dự báo trên sáu cửa sổ, có lưu phân vị gốc và đặt âm về 0.
- Phân vị **tổng nhu cầu** tuần 6 là mô hình riêng cho bài toán đặt hàng.
  Không cộng các phân vị ngày để coi là phân vị tổng nhiều ngày.
- Tuần 6: trên cùng 270 chuỗi đạt mục tiêu 95% ở ba cách, chi phí phân
  vị cao hơn lịch sử khoảng 6,23%; mức đáp ứng thực tế vẫn khác nhau.
  Đây là kết quả validation theo giả định, giữ nguyên lịch sử.

[Báo cáo tuần 6](../reports/week6_inventory_costs.md) có nguồn, số đo và
giới hạn chi tiết. Các đoạn cũ ghi test tồn kho ở tuần 8 hoặc PyTorch
có thể bỏ được đọc cùng ưu tiên mới: thử PyTorch có kiểm soát, demo tối
thiểu tuần 8, test tồn kho chính sau đóng băng ở tuần 10.

## Các đầu mục và điểm dừng

1. **Đã xác nhận:** học tensor, Dataset, DataLoader, vòng huấn luyện bằng
   ví dụ tổng hợp nhỏ; output sinh viên khớp, 397 tests đạt.
2. **Đã xác nhận:** dữ liệu cửa sổ quá khứ → nhãn tương lai; audit sinh
   viên khớp, 24 tests mới và 421 tests toàn repo đạt. Xem [mục 2](week7_windows.md).
3. **Đã xác nhận:** GRU nhiều phân vị và pinball loss; hai lần chạy
   sinh viên khớp tham chiếu, 453 tests đạt. Xem [mục 3](week7_gru.md).
4. **Đã xác nhận:** học M5, chọn epoch 25; trọng số/dự báo sinh viên
   khớp tham chiếu, 475 tests đạt. Xem [giao thức mục 4](week7_training.md).
5. **Đã xác nhận:** run MLflow sinh viên FINISHED, source/metrics khớp,
   491 tests đạt. Xem [mục 5](week7_mlflow.md).
6. **Đã xác nhận:** so GRU với LightGBM trên sáu cửa sổ validation;
   run sinh viên khớp tham chiếu, 497 tests đạt. GRU giảm MAE
   trung bình nhưng pinball hơi cao hơn, coverage dưới 90%; chưa có
   ưu thế toàn diện. Xem [mục 6](week7_comparison.md).
7. **Hoàn tất:** nhận xét, chẩn đoán cận dưới và số đo vận hành;
   giữ LightGBM cho demo ban đầu, GRU làm ứng viên cải tiến; chốt đầu
   vào/đầu ra và giới hạn tích hợp. Xem [báo cáo](../reports/week7_pytorch.md).

Sau mỗi mục có code: kiểm tra cục bộ → gửi lệnh cho sinh viên → chờ
output/xác nhận → commit tiếng Anh → mới sang mục kế tiếp. Chưa đánh
dấu một mục hoàn tất chỉ dựa trên lần chạy của trợ lý.
Riêng mục 7, sinh viên yêu cầu hoàn thiện và commit luôn sau kiểm tra,
không cần hỏi lại. Mục 6 đã xác nhận và commit `f2e786d`.

## Mục 1 — Hiểu các khối cơ bản của PyTorch

Code: [torch_basics.py](../src/forecast/torch_basics.py).

**Dữ liệu học thao tác tự tạo:** 64 cặp số theo công thức `y = 2*x + 1`.
`x` chỉ là một số đầu vào để học thao tác; không phải doanh số M5.
Ví dụ dùng CPU và một mô hình tuyến tính nhỏ `y_hat = weight*x + bias`.
Số mẫu, batch 16, learning rate 0,1, 40 epoch và seed 29 là lựa chọn
kỹ thuật cho bài học, chưa là cấu hình dự báo nhu cầu.

- **Tensor:** mảng số có kích thước (`shape`), kiểu số (`dtype`) và nơi
  tính (`device`). Ở đây `X.shape = (64, 1)`: 64 mẫu, mỗi mẫu một số.
  `float32` là kiểu số thực dùng trong ví dụ.
- **Dataset:** quy định có bao nhiêu mẫu (`__len__`) và lấy đầu vào,
  nhãn của mẫu thứ i thế nào (`__getitem__`). Một mẫu ở đây có shape
  `(1,)`; nhãn là đáp án công thức để mô hình học.
- **DataLoader:** gom mẫu thành từng batch. Batch ở đây có shape
  `(16, 1)`, mỗi epoch đi qua bốn batch. `shuffle=True` đổi thứ tự các
  mẫu train. Trong mục 2, phải tạo mẫu và chia theo thời gian đúng
  trước; không đảo thứ tự ngày bên trong một cửa sổ hay trộn test vào
  train. `num_workers=0` lấy dữ liệu trong tiến trình hiện tại.
- **Model:** nhận tensor đầu vào và tính dự đoán. `nn.Linear(1, 1)`
  có hai tham số cần học: weight và bias. Mô hình chưa biết hệ số 2 và 1.
- **Loss:** đo sai lệch dự đoán với nhãn. Bài học dùng MSE, tức trung
  bình bình phương sai số. Mô hình phân vị ở mục 3 sẽ dùng pinball loss.
- **Autograd và optimizer:** `loss.backward()` tính gradient, nghĩa là
  hướng và mức thay đổi của loss theo từng tham số; `optimizer.step()`
  dùng gradient để cập nhật chúng. `optimizer.zero_grad()` xóa gradient
  của batch cũ vì PyTorch mặc định cộng dồn gradient.
- **Epoch:** một lượt đi hết tập train. Sau từng lượt, ví dụ đo lại
  MSE trên đủ 64 mẫu, tránh nhầm loss của batch cuối là loss cả tập.
- **Chế độ học/suy luận:** `model.train()` và `model.eval()` chọn chế
  độ hoạt động của mô hình; `torch.no_grad()` tắt việc ghi phép tính
  phục vụ gradient khi chỉ dự đoán. `eval()` không tự tắt gradient.

Vòng học của ví dụ có thứ tự:

```python
optimizer.zero_grad()
predictions = model(inputs)
loss = loss_fn(predictions, targets)
loss.backward()
optimizer.step()
```

Ví dụ đo thêm sai số tại 16 đầu vào khác tập train và dự đoán `x=0.5`
(đáp án công thức là 2). Đây chỉ là kiểm tra học được quy luật đơn giản;
loss giảm ở bài này chưa chứng minh hiệu quả dự báo M5 hoặc đặt hàng.
Không đọc dữ liệu dự án, tạo run MLflow, lưu mô hình hoặc sửa kết quả cũ.

### Cài và chạy

Môi trường đầu mục: Python 3.12.10 trên Windows, `.venv` ban đầu chưa có
`torch`. Phần bổ sung CPU được ghim phiên bản trong
[requirements-torch-cpu.txt](../requirements-torch-cpu.txt), cài sau bộ
thư viện nền của dự án. Không cần torchvision hoặc torchaudio cho bài này.
Lựa chọn CPU ở mục này phục vụ ví dụ nhỏ; phần cứng cho huấn luyện M5
ở mục 4 sẽ được kiểm tra riêng.

Từ thư mục gốc dự án, dùng đúng Python của `.venv`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-torch-cpu.txt
.\.venv\Scripts\python.exe -m src.forecast.torch_basics
.\.venv\Scripts\python.exe -m pytest
```

Output cần đọc: shape một mẫu và một batch; MSE đầu/cuối; weight gần 2,
bias gần 1; dự đoán tại 0,5 gần 2; `Synthetic learning check: PASS`.
Sinh viên đã gửi output khớp tham chiếu và kết quả kiểm thử đạt. Để tự
kiểm tra mức hiểu, thử giải thích ngắn vai trò của `zero_grad`,
`backward`, `step`.

### Kết quả kiểm tra và xác nhận mục 1

Đã cài `torch 2.15.0+cpu`; `pip check` báo không có phụ thuộc bị lỗi,
Ruff đạt. Ví dụ đã chạy hai lần thành công. Số đo của lần chạy dùng
ký hiệu khoa học trên môi trường này:

- X có shape `(64, 1)`, một mẫu `(1,)`, một batch `(16, 1)`.
- MSE train trước học `2.62675047`, sau 40 epoch `2.79192391e-10`.
- Weight `1.999972`, bias `1.000000`.
- MSE tại 16 đầu vào khác train `2.68988831e-10`.
- Dự đoán `x=0.5` được `1.999986`, so với đáp án công thức là 2.
- `Synthetic learning check: PASS`.

MSE rất nhỏ nhưng không bằng 0; output dùng ký hiệu khoa học để không
làm tròn thành 0 khi hiển thị. Đây là bài tuyến tính tự tạo, chưa có số
đo dự báo hoặc chi phí tồn kho mới. Chưa tạo run MLflow hoặc chấm test.

Bộ kiểm thử phần mềm toàn dự án: `397 passed, 2 warnings in 90.74s`.
Hai cảnh báo đã có ở các mục trước: deprecation SQLAlchemy trong MLflow
và quyền ghi cache pytest trong sandbox. Đây là chạy tests của code,
khác với việc chấm mô hình trên tập dữ liệu test.

Sinh viên đã gửi output: toàn bộ shape, MSE, weight, bias và dự đoán khớp
tham chiếu; `Synthetic learning check: PASS`. Bộ kiểm thử người thực hiện:
`397 passed, 1 warning in 30.18s`, chỉ còn cảnh báo deprecation MLflow.
Mục 1 được xác nhận; commit tiếng Anh trước khi triển khai mục 2.
Commit mục 1: `b8d41ed`, `Add a reproducible PyTorch basics exercise for week 7`.

### Tài liệu chính thức

Đối chiếu ngày 18/11/2026:

- [PyTorch Quickstart](https://docs.pytorch.org/tutorials/beginner/basics/quickstart_tutorial.html).
- [Dataset và DataLoader](https://docs.pytorch.org/tutorials/beginner/basics/data_tutorial.html).
- [Cài PyTorch trên máy](https://pytorch.org/get-started/locally/).
