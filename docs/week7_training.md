# Tuần 7, mục 4 — Huấn luyện GRU và dừng sớm bằng validation

**Ngày bắt đầu: 19/11/2026. Trạng thái:** sinh viên đã gửi output đạt,
các artifact đã đối chiếu; mục 4 được xác nhận. Mục 3 đã xác nhận và
commit `34018ce`.

Code huấn luyện: [train_gru.py](../src/forecast/train_gru.py); ghép khóa
và chấm validation: [gru_validation.py](../src/evaluation/gru_validation.py).
Cấu hình ngân sách: [gru_training.toml](../configs/gru_training.toml).

## Giao thức chốt trước lần chạy M5

- Giữ GRU và cách chuẩn bị dữ liệu mục 2–3: 28 ngày quá khứ → 28 ngày
  tương lai, bốn phân vị q05/q50/q90/q95, batch 256, seed 29.
- Huấn luyện bằng nhãn đến d_1605; 13.852 cửa sổ, tương ứng 387.856 ngày
  nhãn. Học danh sách nhóm chỉ từ lịch sử đến d_1605.
- Chọn epoch bằng **cửa sổ validation đầu d_1606–d_1633**, cùng phạm vi
  cửa sổ đầu đã dùng chọn số cây LightGBM. Chưa chạy sáu cửa sổ GRU hoặc
  chấm test. Dữ liệu sau d_1633 được bỏ trước bước chuẩn bị dữ liệu.
- Adam, learning rate 0,001, weight decay 0; tối đa 30 epoch. Sau mỗi
  epoch chấm một lần. Dừng nếu **5 epoch liên tiếp** không giảm điểm
  tốt nhất; chỉ giảm nghiêm ngặt mới đặt lại bộ đếm, bằng điểm giữ epoch
  cũ. Khôi phục đúng trọng số epoch tốt nhất trong các epoch đã học.
- Chặn chuẩn L2 gradient ở 1 trước bước cập nhật, báo lỗi khi gradient
  không hữu hạn. Đây là giới hạn kỹ thuật để ổn định bước học, không
  phải giới hạn số lượng hàng hoặc tham số nghiệp vụ.
- Chạy CPU, bốn luồng, dùng chế độ thuật toán xác định của PyTorch.
  Seed và luồng được ghi lại; thời gian phụ thuộc máy và các tiến trình
  đang chạy. Chưa có phép so tốc độ công bằng với LightGBM.

Các con số trên là **lựa chọn thí nghiệm khởi đầu**, chưa tối ưu. Không
tăng ngân sách, đổi kiến trúc hoặc chọn tham số theo test. Nếu tốt nhất
nằm ở epoch 30 thì chỉ kết luận tốt nhất trong ngân sách đã thử, chưa
chứng minh hội tụ. Nếu muốn mở rộng, lưu thành thí nghiệm mới.

## Dừng sớm nghĩa là gì?

Một epoch là một lượt qua toàn bộ mẫu train. Sau mỗi lượt, mô hình dự
báo cửa sổ validation đầu. Validation giúp chọn thời điểm dừng, còn
gradient và Adam chỉ cập nhật bằng nhãn train.

Ví dụ tự tạo: điểm validation qua bốn epoch là 0,90 → 0,80 → 0,80 →
0,81. Nếu patience là 2, dừng ở epoch 4 và lấy trọng số epoch 2. Hai
điểm bằng nhau không được xem là cải thiện. Các số ví dụ này không
phải kết quả M5; cấu hình M5 dùng patience 5.

Chỉ số chọn là **pinball loss clipped, trung bình đều qua chuỗi và bốn
phân vị**. Mỗi chuỗi tính trên các ngày mở cửa của chính nó, loại ngày
đóng cửa khỏi cả tử và mẫu số. Đây là cách tính pinball đã có ở tuần 4;
không gộp theo lượng bán để chuỗi bán nhiều có trọng số cao hơn. Cửa
sổ đầu M5 có cùng 28 ngày mở cửa cho mọi chuỗi.

Loss train vẫn là pinball **raw** ở đơn vị số bán gốc, như mục 3. Lịch
sử train ghi trung bình loss qua các batch khi trọng số đang cập nhật,
có tính đúng batch cuối thiếu mẫu. Điểm validation chấm một bộ trọng
số cố định ở cuối epoch. Vì raw/clipped và thời điểm tính khác nhau,
không đọc hai đường số đó như cùng một phép đo.

## Tách nhãn validation khỏi đầu vào mô hình

Dataset dự báo không có `target`. Nhãn validation nằm trong bảng riêng,
ghép theo `id + day`, kiểm tra đủ khóa, ngày và horizon; không đưa nhãn
vào `forward` hoặc dùng để tính gradient. Giữ cả raw và clipped, không
sắp lại phân vị. File dự báo có cùng schema khóa và phân vị như LightGBM.

Trọng số cuối được **chọn bằng nhãn đến d_1633**, dù nhãn dùng cập nhật
gradient chỉ đến d_1605. Vì thế điểm d_1606–d_1633 là điểm dùng lựa chọn,
có thể lạc quan; chưa phải đánh giá độc lập. Không coi mô hình đã chọn
này là quyết định có thể biết tại d_1605 trước khi xem validation.
Metadata checkpoint ghi riêng `fit_end_day` và `selection_end_day`.

Đánh giá sáu cửa sổ và so sánh với LightGBM thuộc mục 6; kiểm chứng tác
động tới đặt hàng còn cần mô phỏng. Mục 4 không kết luận GRU thắng
LightGBM hoặc giảm chi phí kho.

## Lệnh chạy và file được lưu

Từ thư mục gốc với `.venv` đang kích hoạt:

```powershell
python -m src.forecast.train_gru
python -m pytest tests/test_gru_training.py -q
python -m pytest -q
```

Mỗi lần chạy tạo thư mục mới dưới `reports/pytorch/training_first_window/`:

- `effective_config.json`: cấu hình thực sự dùng cho lần chạy.
- `history.csv`: điểm train/validation, epoch tốt nhất, số epoch không
  cải thiện, số bước học và thời gian qua từng epoch; cập nhật khi chạy.
- `best_checkpoint.pt`: trọng số tốt nhất cùng cấu hình, vocabulary,
  schema và metadata. Chấm lại sau khi khôi phục phải khớp điểm tốt nhất;
  lưu rồi nạp lại phải tạo cùng dự báo.
- `forecasts_valid_first_window.csv`: 8.316 dòng dự báo của mô hình được
  chọn cho 297 chuỗi, có đủ raw/clipped; không chứa nhãn thật.
- `selection_per_series.csv`: pinball từng mức và trung bình qua mức,
  theo chuỗi/variant, kèm số ngày được tính điểm.
- `run_info.json`: trạng thái, nguồn/checksum, epoch được chọn, lý do
  dừng, thời gian, môi trường, cờ test chưa chạy và artifact checksums.
- `snapshot/`: bản chụp code, cấu hình, danh sách chuỗi và lock thư viện.

Chỉ run `FINISHED` và checkpoint có `full_training_completed=true` mới
được xem là hoàn tất bước huấn luyện theo ngân sách. Cờ đó không có
nghĩa đã hội tụ hoặc đã đạt chất lượng sản phẩm. Nếu lỗi, giữ metadata
`FAILED` và lịch sử đã ghi; không ghi thành hoàn tất. Một checkpoint
tạm đang chạy vẫn có cờ hoàn tất bằng false.

Chưa tạo run MLflow; mục 5 sẽ ghi thí nghiệm cùng nguồn, cấu hình và
artifact. Không đổi kết quả cũ. Khi có output, gửi cả dòng `Saved training`
để đối chiếu; chưa commit mục 4 trước khi sinh viên xác nhận.

Các API huấn luyện đối chiếu với tài liệu chính thức:
[PyTorch optimization](https://docs.pytorch.org/tutorials/beginner/basics/optimization_tutorial.html),
[giới hạn chuẩn gradient](https://docs.pytorch.org/docs/2.15/generated/torch.nn.utils.clip_grad_norm_.html).

## Kết quả cục bộ, chờ sinh viên xác nhận

Run tham chiếu: `ea96eeadede945b2926495943079b071`,
[metadata](../reports/pytorch/training_first_window/ea96eeadede945b2926495943079b071/run_info.json).

- FINISHED; chọn **epoch 25**, điểm pinball clipped trung bình qua bốn
  phân vị/297 chuỗi trên cửa sổ lựa chọn là **0,38598380748500005**.
- Dừng epoch 30 với `stop_reason=patience`: các epoch 26–30 không cải
  thiện epoch 25. Điều kiện patience kích hoạt ngay tại giới hạn 30 epoch;
  lần này không tiết kiệm số epoch so với ngân sách tối đa.
- Run thực hiện 1.650 bước Adam = 30 epoch × 55 batch/epoch; trọng số
  được lưu cuối cùng là của epoch 25. Batch cuối có đủ 28 mẫu còn lại.
- 8.316 dòng dự báo × 13 cột, đủ 297 chuỗi, không trùng khóa, chỉ các
  ngày d_1606–d_1633. Raw/clipped và ngày được giữ đúng schema.
- Chấm độc lập từ CSV đã lưu và nhãn M5 cùng cửa sổ cho pinball clipped
  q05/q50/q90/q95 lần lượt 0,1173286574 / 0,6998967545 / 0,4335280334 /
  0,2931817847; trung bình khớp điểm đã chọn tới sai số dưới 1e-12.
- Epoch nhỏ nhất của cột validation trong lịch sử là 25; khôi phục và
  nạp lại checkpoint giữ nguyên dự báo. Checksum mọi artifact khớp.
- Chuẩn bị Dataset khoảng 7,38 giây, phần học/chọn epoch 93,60 giây;
  suy luận mô hình đã chọn từ Dataset đã chuẩn bị cho 297 chuỗi 0,0420
  giây. Tổng xử lý trong hàm run khoảng 103,65 giây. Chưa đo tốc độ
  demo từ đầu đến cuối hoặc so tốc độ với LightGBM cùng điều kiện.

Đây là **điểm dùng chọn epoch trên một cửa sổ**, không phải kết quả test
hoặc đánh giá sáu cửa sổ. Mục 6 mới so sánh theo cùng phạm vi; chưa có
kết luận về ưu thế dự báo hoặc tiết kiệm chi phí tồn kho. Chưa có run
MLflow mới ở mục này.

22 tests mới đạt; toàn repo `475 passed, 2 warnings in 37.02s`, Ruff đạt.
Hai cảnh báo cũ: deprecation SQLAlchemy trong MLflow và quyền ghi cache
pytest trong sandbox. Các ca kiểm tra gồm dừng vì patience/ngân sách,
giữ epoch trước khi bằng điểm, khôi phục bản sao trọng số tốt nhất,
gradient lỗi, batch cuối, khóa/ngày/clip sai, ngày đóng cửa, tái tạo
trọng số khi đổi phần dữ liệu sau cửa sổ lựa chọn và việc nhãn validation
không cập nhật trọng số. Run lỗi giữ chẩn đoán và không ghi thành hoàn tất.

Sinh viên gửi run `0b35bc95916a47cbbd179cfc0ed20738` FINISHED. Trọng số,
metadata checkpoint, cấu hình, dự báo và bảng điểm theo chuỗi khớp tham
chiếu; lịch sử từng epoch khớp toàn bộ số đo ngoài thời gian. Chọn epoch
25, dừng epoch 30, cùng điểm `0.38598380748500005`. Fit 71,06 giây,
suy luận 0,0449 giây; khác thời gian không phải khác chất lượng mô hình.
Kiểm thử sinh viên: `22 passed in 5.33s`, toàn repo
`475 passed, 1 warning in 21.92s`; cảnh báo deprecation MLflow đã biết.
Mục 4 được xác nhận; commit tiếng Anh trước khi triển khai mục 5.
Commit mục 4: `68842b7`, `Train quantile GRU with validation-based epoch selection`.

`.gitattributes` giữ nguyên byte trong thư mục artifact huấn luyện. Khi
stage lần đầu, Git đổi CRLF thành LF ở bốn file snapshot và làm checksum
khác manifest đã xác nhận. Quy tắc `-text` cho thư mục này ngăn chuyển
đổi xuống dòng; kiểm tra lại blob được stage với manifest trước commit.
