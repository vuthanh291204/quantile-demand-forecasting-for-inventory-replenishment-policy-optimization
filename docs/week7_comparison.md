# Tuần 7, mục 6 — So sánh GRU và LightGBM trên validation

**Ngày bắt đầu: 19/11/2026. Trạng thái:** sinh viên đã xác nhận mục 6.
Mục 5 đã xác nhận và commit `b01d24b`.

Code: [backtest_gru.py](../src/evaluation/backtest_gru.py),
[chấm và tổng hợp](../src/evaluation/gru_comparison.py),
[xuất báo cáo](../src/evaluation/gru_comparison_report.py).
Nguồn được ghim trong [gru_comparison.toml](../configs/gru_comparison.toml).

## Giao thức chốt trước khi chạy

- GRU lấy nguồn học mục 4 `0b35bc95916a47cbbd179cfc0ed20738`, đã ghi
  vào MLflow run sinh viên `d450c1c171914e809d2b470d8fe87dbc` ở mục 5.
  Giữ kiến trúc, chuẩn hóa, Adam lr=0,001, clipping gradient 1, seed 29,
  batch 256, CPU bốn luồng và **25 epoch** đã chọn. Không chọn lại epoch
  bằng nhãn của từng cửa sổ sau.
- Đối chiếu là **LightGBM quantile tuần 4**, run validation đã xác nhận
  `6677b9628294457fb1a3df04056875d1`, bốn mức q05/q50/q90/q95, 500 cây.
  Không dùng LightGBM regression tuần 3 để thay thế q50 hoặc so sai mục tiêu.
- Hai bên cùng 297 chuỗi, validation d_1606–d_1773, sáu cửa sổ 28 ngày;
  mốc cuối lịch sử d_1605/1633/1661/1689/1717/1745.
- Cửa sổ đầu GRU dùng lại checkpoint/dự báo đã xác nhận của mô hình
  được chọn. Năm cửa sổ sau khởi tạo lại mô hình từ đầu, học đúng 25
  epoch trên lịch sử mở rộng tới mốc; học lại danh sách nhóm tới mốc.
  Số mẫu train được đối chiếu với số ngày nhãn của từng cửa sổ LightGBM.
- Nhu cầu thực tế sau mốc không vào đặc trưng dự báo. Khi chuyển sang
  cửa sổ tiếp theo, những ngày đã xảy ra được dùng làm lịch sử. Dataset
  và model giữ các kiểm tra chống rò rỉ của mục 2–4.
- Giữ raw và clipped=max(raw,0), chưa sắp xếp phân vị. Chấm ngày mở
  cửa theo quy tắc cũ. Không tính điểm hoặc chọn tham số bằng test.

Các nguồn MLflow phải FINISHED, đúng loại run và chưa chấm test. Khôi
phục file nguồn từ artifact, kiểm tra checksum, cấu hình, split và các
mức phân vị. Code lõi phải cùng nội dung với snapshot lúc chọn epoch
(cho phép khác CRLF/LF ở code đang làm việc). Dữ liệu parquet phải
khớp checksum nguồn GRU đã xác nhận.

Trước khi học năm cửa sổ mới, chấm lại toàn bộ dự báo LightGBM đã lưu
và đối chiếu với bảng điểm cũ, dùng đúng hàm đánh giá tuần 4. Có sai
khóa hoặc lệch điểm thì dừng, giữ nguyên lịch sử nguồn.

## Các chỉ số và cách đọc

- **Pinball từng mức** và trung bình đều qua bốn mức: càng thấp càng
  tốt; đơn vị số lượng hàng, không phải USD hoặc chi phí thiếu hàng.
- **MAE của q50:** sai số tuyệt đối trung bình của dự báo trung vị,
  đơn vị hàng/ngày. Tính trực tiếp bằng hàm MAE tuần 2; ở q50, pinball
  bằng một nửa MAE là kiểm tra nhất quán bổ sung.
- **Coverage khoảng q05–q95:** tỷ lệ quan sát nằm trong khoảng, mức
  danh nghĩa 90%; báo cùng độ rộng. Số bán rời rạc/nhiều 0 và đầu mút
  trùng có thể làm coverage cao; cao hơn chưa tự động tốt hơn.
- **Độ rộng và crossing:** giữ cách tính tuần 4. Khoảng đảo đầu mút
  tính là không phủ; độ rộng chỉ lấy trên khoảng có thứ tự, giữ số
  quan sát/chuỗi có metric xác định. Không thay số không xác định bằng 0.

Mỗi metric tính **từng chuỗi/từng cửa sổ**, rồi trung bình đều các cửa
sổ trong mỗi chuỗi, cuối cùng lấy trung bình/trung vị qua 297 chuỗi.
Không gộp tất cả ngày rồi tính lại theo một quy tắc khác; không để
chuỗi bán nhiều có trọng số lớn hơn trong phép tổng hợp cuối.

So ghép cặp giữ cùng khóa chuỗi/variant, báo `GRU - LightGBM` và tỷ lệ
so với LightGBM. Mẫu số 0 thì tỷ lệ để null. Đối với coverage/độ rộng,
chênh lệch không được đọc đơn giản như số dương/âm đều tốt/xấu.

## Phạm vi kết luận

Cửa sổ đầu đã dùng chọn epoch GRU; kết quả sáu cửa sổ **không phải đánh
giá test độc lập**. Lưu thêm bảng bỏ cửa sổ đầu để chẩn đoán, nhưng năm
cửa sổ còn lại vẫn là validation đã được sử dụng trong quá trình phát
triển dự án, không được mô tả là một tập test mới chưa từng xem.

Hai pipeline khác biểu diễn đặc trưng và cách học, nên không quy mọi
chênh lệch cho riêng kiến trúc GRU. Chưa có kiểm định ý nghĩa thống kê;
các chuỗi và cửa sổ không độc lập. Phân vị ngày chưa thay phân vị tổng
nhu cầu đặt hàng, chưa được cộng các phân vị ngày để làm phân vị tổng.
So sánh này chưa chứng minh giảm chi phí kho ở cùng mức đáp ứng.

LightGBM dùng lại dự báo đã học; thời gian đọc file không phải thời gian
huấn luyện LightGBM. Mục này chỉ đo các lần refit GRU mới và đánh dấu
cửa sổ đầu dùng lại nguồn, không so tốc độ hai mô hình bằng thời gian
chạy của lệnh so sánh.

## Kết quả tham chiếu cục bộ

Run `668679b468954582aaa1faa629d89962` FINISHED. Đủ 297 chuỗi và sáu
cửa sổ; 49.896 dòng dự báo mỗi mô hình, tổng 99.792 dòng. Có 7.128 dòng
điểm theo chuỗi/cửa sổ/variant và 1.188 dòng tổng hợp từng chuỗi. Không
chấm test; không thay cấu hình sau khi xem kết quả.

Các số dưới đây là **trung bình qua chuỗi, clipped**, theo phép gộp đã
chốt; thứ tự trong mỗi dòng là LightGBM → GRU:

- Pinball trung bình bốn mức: **0,392214 → 0,394291**, GRU cao hơn
  khoảng **0,53%**. Đây là chỉ số lỗi, nên thấp hơn mới tốt hơn.
- MAE của q50: **1,408585 → 1,381887** hàng/ngày, GRU thấp hơn khoảng
  **1,90%**. Tuy nhiên GRU có MAE thấp hơn ở **97/297 chuỗi**, cao hơn
  ở 200 chuỗi; cải thiện trung bình chưa phải cải thiện ở đa số chuỗi.
- Coverage khoảng q05–q95: **94,8693% → 86,5380%**; GRU thấp hơn mức
  danh nghĩa 90%. Không diễn giải coverage LightGBM cao hơn 90% là
  tự động tốt hơn; cần xem cùng độ rộng và sai số phân vị.
- Độ rộng khoảng có thứ tự: **6,048985 → 6,240030** hàng/ngày, GRU
  rộng hơn khoảng **3,16%** trong phép gộp này.
- Crossing: **4,7539% → 3,1626%**. Với raw, crossing GRU lại cao hơn:
  **7,3192% → 11,8406%**; báo riêng hai variant, không coi chặn âm là
  đã giải quyết vấn đề thứ tự phân vị.

Pinball q50 giảm; q05/q90/q95 đều cao hơn LightGBM ở phép gộp clipped.
GRU có pinball trung bình thấp hơn ở 95/297 chuỗi, cao hơn ở 202 chuỗi.
Kết quả này chưa cho ưu thế toàn diện của GRU và chưa chứng minh hiệu
quả đặt hàng. Nhận xét nguyên nhân và quyết định đầu tư thuộc mục 7;
không đổi mô hình sản phẩm chỉ dựa trên MAE trung bình này.

Bỏ cửa sổ đầu đã chọn epoch: pinball LightGBM → GRU là
**0,395736 → 0,395953**, MAE **1,421897 → 1,378306**, coverage
**94,7114% → 86,9192%**. Đây là chẩn đoán trên năm cửa sổ validation,
không phải kết quả trên một tập test độc lập mới.

Năm lần refit GRU đo được khoảng **74,52–79,99 giây/lần** cho phần
học 25 epoch, chưa tính chuẩn bị mẫu khoảng 3,13–5,07 giây/lần. Thời
gian gọi dự báo khoảng 0,037–0,048 giây/lần cho 297 chuỗi × 28 ngày;
phần tạo Dataset nằm ngoài khoảng đo dự báo này. Cửa sổ đầu dùng lại
nguồn, các cột thời gian bằng 0 nghĩa là không thực hiện lại, không
phải thời gian huấn luyện hoặc suy luận của mô hình bằng 0. Số đo phụ
thuộc môi trường/khối lượng công việc, không phải cam kết độ trễ demo.

Kiểm tra cục bộ:

- Chấm lại LightGBM khớp toàn bộ cột điểm đã lưu trước khi refit.
- Năm checkpoint mới nạp lại cho dự báo giống hệt; đủ khóa và đúng
  số mẫu train ở từng mốc so với nguồn LightGBM.
- 41 file có hash trong `run_info.json` khớp cục bộ và sau tải lại từ
  MLflow; `run_info.json` tải về giống từng byte. 92 metric trung bình
  MLflow khớp CSV khi đọc với `float_precision="round_trip"`.
- Hai hình PNG đã xem để kiểm tra nhãn/số liệu/bố cục. Bộ kiểm thử toàn
  repo **497 passed** (48,75 giây), bao gồm sáu tests mới; Ruff đạt.
  Hai cảnh báo cũ: deprecation MLflow và quyền ghi cache pytest trong
  sandbox, không có test thất bại.

Riêng run tham chiếu có thêm `execution_snapshot/` gồm 16 file
code/config/lock và manifest SHA256, được lưu trong lúc backtest đang
chạy, trước khi sửa tài liệu kết quả. Đây là bước QA bổ sung cho run
tham chiếu; lệnh chạy thông thường chưa tự tạo snapshot bổ sung này.
Nó cũng nằm trong danh sách hash và artifact MLflow của run tham chiếu.

[Mở báo cáo tham chiếu](../reports/pytorch/validation_comparison/668679b468954582aaa1faa629d89962/report.html).

## Xác nhận của sinh viên

Run `e056668ca0924c7c95fb9001604a2dc7` FINISHED. Bảy CSV kết quả và
sáu checkpoint khớp từng byte với run tham chiếu; lịch sử năm lần
refit khớp toàn bộ giá trị học, chỉ khác thời gian. Cấu hình và nguồn
giống nhau; 24 file trong danh sách hash của run sinh viên đều đúng.
92 metric trung bình MLflow khớp CSV đọc round-trip. Hai lần chạy
cùng seed/cấu hình không phải hai bằng chứng độc lập về cải thiện.

Sinh viên chạy sáu tests mới đạt (15,67 giây), toàn repo **497 passed**
(53,56 giây), một cảnh báo deprecation MLflow. Thời gian phần học năm
refit là khoảng **87,36–131,09 giây/lần**, chuẩn bị mẫu khoảng
4,71–10,34 giây/lần; gọi dự báo khoảng **0,052–0,096 giây/lần**. Dùng
số đo này cho môi trường sinh viên; không thay thời gian tham chiếu.

[Báo cáo run sinh viên](../reports/pytorch/validation_comparison/e056668ca0924c7c95fb9001604a2dc7/report.html).
Mục 6 đã xác nhận và commit `f2e786d` trước khi thực hiện mục 7.

## Lệnh chạy và artifact

Tại thư mục repo, với `.venv` đang kích hoạt:

```powershell
python -m src.evaluation.backtest_gru
python -m pytest tests/test_gru_comparison.py -q
python -m pytest -q
```

Lệnh có thể mất vài phút vì học năm mô hình mới. Mỗi lần tạo run MLflow
mới trong experiment `week7-pytorch-forecasting`, không sửa nguồn cũ.
Thư mục kết quả: `reports/pytorch/validation_comparison/<Run ID>/`:

- `forecasts_valid.csv`: dự báo hai mô hình, cùng khóa/ngày/horizon.
- `per_window.csv`, `per_series.csv`, `per_horizon.csv`, `summary.csv`:
  điểm theo các mức tổng hợp, raw và clipped.
- `summary_without_selection_window.csv`: chẩn đoán bỏ cửa sổ đầu.
- `paired.csv`: so ghép cặp từng chuỗi cho các metric chính.
- `window_info.csv`: số mẫu, cutoff, thời gian và cờ dùng lại nguồn.
- `models/window_N/model.pt`: checkpoint từng cửa sổ; năm mô hình mới
  có lịch sử train riêng, checkpoint được nạp lại để đối chiếu dự báo.
- `report.html`: bảng và hình dễ đọc; PNG/SVG của so sánh tổng hợp và
  pinball theo cửa sổ. Giữ các hình cạnh HTML khi sao chép báo cáo.
- `run_info.json`: trạng thái, cấu hình, source run IDs/checksum và hash
  các artifact. `.gitattributes` giữ nguyên byte các kết quả có checksum.

Trong MLflow, run có stage `gru_quantile_validation_comparison`; metric
theo từng cửa sổ dùng step là số cửa sổ. Khi chạy lại, đối chiếu `Run ID`,
trạng thái và dòng `Saved comparison` cùng các bảng kết quả. Lần chạy
sinh viên nêu trên đã được đối chiếu và xác nhận.
