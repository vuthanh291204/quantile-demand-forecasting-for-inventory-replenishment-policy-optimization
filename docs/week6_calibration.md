# Tuần 6, mục 7 — Hiệu chỉnh chính sách trên validation

Mục 1–6 đã có code và output người thực hiện xác nhận. Mục 6 được lưu
trong commit `25db9c7`. Mục 7 bắt đầu hiệu chỉnh thật bằng chi phí và
mức đáp ứng trên M5; các tham số của ví dụ trước không còn được mặc định
coi là cấu hình đã tốt.

Trạng thái: code, tests, lần chạy đầy đủ và lần chạy lại dùng cache đã
được kiểm tra cục bộ; chờ người thực hiện gửi output trước khi commit.
Đây là kết quả chọn trên validation, chưa phải kết quả test cuối cùng.

## Giao thức đã chốt trước khi chạy

[inventory_calibration.toml](../configs/inventory_calibration.toml) ghi
toàn bộ lưới và trạng thái đầu. Không tự mở rộng lưới sau khi xem kết
quả. Lệnh hiện chỉ hỗ trợ hiệu chỉnh **validation**, không có tùy chọn
chuyển sang test để tìm tham số.

- Giữ 297 chuỗi đã chọn, validation d_1606–d_1773, đủ 168 ngày.
- L = 3 ngày lịch; giữ cách đếm ngày và lost sales của tuần 5.
- Mục tiêu chính 95% unit fill rate từ cấu hình mục 2.
- Tỷ lệ lưu kho 20%/năm, 365 ngày, phí đặt mặc định chưa đưa vào mô hình.
- Giá trị hàng của từng chuỗi là giá bán M5 tại d_1605, cố định trong kỳ.
- Học lại mô hình mỗi 28 ngày; thống kê và đầu vào dự báo cập nhật
  hằng ngày tới hết ngày xét đặt, theo giả định quan sát đầy đủ nhu cầu.
- Giữ tồn và hàng đang về liên tục qua toàn bộ 168 ngày, không đặt lại
  trạng thái kho tại các mốc học mô hình.

Các lựa chọn vận hành và lưới là **giả định thí nghiệm**, không phải
tham số do Walmart cung cấp. Kết luận tiếp tục có điều kiện trên tập
con đã chọn bằng thông tin toàn giai đoạn như đã ghi từ tuần 1–4.

## Cùng trạng thái kho đầu

Mỗi chuỗi có một trạng thái đầu chung cho mọi cấu hình của ba cách.
Đọc 56 ngày train gần nhất kết thúc tại d_1605, tính trung bình nhu cầu
ngày và độ lệch chuẩn mẫu các tổng L ngày theo công thức mục 4:

```text
tồn đầu = ceil(mean_daily_train * (L + 7) + 2 * std_L_train)
đơn đang về đầu kỳ = rỗng
```

Đây là **quy tắc khởi tạo tự chọn**, chưa tối ưu, không đọc doanh số
validation để chọn tồn đầu. Nó thay các số 4 hoặc 7 của ví dụ minh họa.
Tồn đầu khác nhau theo chuỗi, nhưng cùng một chuỗi thì giống nhau ở
mọi cách và cấu hình. Ảnh hưởng của trạng thái đầu là giới hạn cần xét
trong phân tích độ nhạy, nhất là với sản phẩm bán thưa.

## Lưới ứng viên: 36 cho mỗi cách

### Cách 1 — Ngưỡng và lượng đặt cố định

Lưới W = 28/56/112 ngày, k = 0/1/2/4, số ngày bù c = 1/3/7.
Từ lịch sử **trước validation**:

```text
r = ceil(mean_L_train(W) + k * std_L_train(W))
Q = max(1, ceil(mean_daily_train(W) * c))
```

Giữ r,Q cố định suốt kỳ, xét một lần cuối mỗi ngày mở cửa. Như vậy
baseline cũng được hiệu chỉnh trên validation và có cơ sở dữ liệu
train, không dùng một cặp r,Q tùy tiện cho cả tập con.

### Cách 2 — (s,S) từ lịch sử cập nhật

Cùng 36 tổ hợp W/k/c như cách 1. Cuối ngày t, dùng W ngày gần nhất kết
thúc ở t để tính s và S theo mục 4. Tham số W/k/c giữ nguyên cho một
ứng viên trong kỳ, nhưng các thống kê và ngưỡng cập nhật theo ngày.

### Cách 3 — Phân vị tổng nhu cầu và hệ số điều khiển

Lưới mức phân vị tau = 0,50/0,90/0,95; số ngày bù c = 1/3/7; hệ số
ngưỡng m = 0,50/1/1,50/2. Tổng cộng 36 tổ hợp:

```text
s_t = ceil(m * Q_tau(t,L))
S_t = max(s_t + 1, ceil(m * Q_tau(t,L+c)))
```

`threshold_scale` là hệ số điều khiển bổ sung từ mục 7, mặc định 1 khi
dùng chính sách mục 5 riêng lẻ. Nhân dự báo với m để tạo ngưỡng **không
có nghĩa** giá trị đã nhân vẫn là phân vị tau hay trở thành phân vị
`m * tau`. Dự báo gốc vẫn được giữ; hệ số được chọn bằng mức đáp ứng và
chi phí đạt thực tế. Cả ba cách đều được tìm trong lưới, không gán q95
là tự đạt mục tiêu 95%.

Mô hình tổng được học cho các độ dài 3/4/6/10 ngày để hỗ trợ toàn bộ c.
Vẫn giữ ba mức phân vị và cấu hình 500 cây, seed 29, origin stride 28
của mục 5. Mô hình gộp nhiều độ dài nên mở rộng tập độ dài làm thay đổi
tập train; không yêu cầu ngưỡng ngày đầu giống preview chỉ học 3/10 ngày
ở mục 5. Không chọn số cây hoặc đổi đặc trưng sau khi xem chi phí này.

Lưới 36 là số tổ hợp tham số, không bảo đảm 36 đường đi khác nhau sau
khi làm tròn về đơn vị nguyên. Các bản trùng hành vi vẫn được lưu;
thứ tự phá hòa cố định giúp tái tạo lựa chọn.

## Chọn cấu hình và giữ trường hợp không đạt

Tính mức đáp ứng bằng tổng lượng trên toàn 168 ngày cho từng chuỗi.
Trong mỗi cặp chuỗi–cách đặt:

1. Chỉ các ứng viên có unit fill rate >= 0,95 được coi là khả thi.
2. Chọn chi phí thấp nhất trong tập khả thi.
3. Nếu bằng chi phí chính xác, chọn mức đáp ứng thực tế thấp hơn nhưng
   vẫn đạt; sau đó ít lần đặt hơn; cuối cùng theo mã ứng viên.

Lựa chọn là tốt nhất **trong lưới đã thử**, chưa chứng minh tối ưu toàn
cục. Trường hợp không có ứng viên đạt giữ dòng `no_feasible_candidate`,
chi phí cấu hình được chọn để trống, kèm mức đáp ứng tốt nhất đã quan
sát. Không lấy ứng viên thất bại rẻ nhất rồi gọi là đạt.

Nếu cả kỳ không có nhu cầu, giữ trạng thái `no_demand`, mức đáp ứng và
trạng thái đạt mục tiêu không xác định. Để vẫn báo lượng giữ hàng và
chi phí, lưu ứng viên chi phí nhỏ nhất của nhóm này, nhưng không tính
nó vào số chuỗi đạt hoặc nhóm so sánh cùng khả thi.

Không bỏ chuỗi khó và không tự nới lưới sau khi xem kết quả. Nếu muốn
mở rộng tìm kiếm sau này, phải lưu thành thí nghiệm mới với giao thức
và ngân sách rõ ràng, vẫn giữ test cho đánh giá cuối.

## Tính nhanh nhưng kiểm tra bằng simulator gốc

[calibration.py](../src/simulation/calibration.py) tính các thống kê
cửa sổ bằng mảng và chạy nhiều cấu hình song song. Thứ tự nhận, bán,
ghi thiếu, đặt và lịch giao giữ đúng simulator tuần 5. Bộ đệm đơn đến
hạn không bị xóa tại mốc học lại mô hình.

Các tests đối chiếu phép tính theo lô với simulator gốc trên dữ liệu
tự đặt, có L = 1, L = 3, L dài hơn kỳ chạy, nhận vào ngày đóng cửa và
đơn về sau kỳ. Thống kê vector hóa được đối chiếu với `fit_historical_ss`.

Sau khi chọn, mọi cấu hình được lưu (gồm nhóm không có nhu cầu) đều
được chạy lại bằng `simulate_inventory` và `evaluate_inventory`, kiểm
tra khớp các tổng lượng, số ngày thiếu, tồn, pipeline, chi phí và trạng
thái đạt mục tiêu. Nhánh phân vị dùng chính hàm chính sách mục 5 với hệ
số ngưỡng đã chọn để đối chiếu độc lập với phép tính theo lô.

## Dự báo theo ngày và cache

[predict_cumulative_batch](../src/forecast/cumulative_quantiles.py)
tính nhiều mốc với cùng mô hình. Tests kiểm tra đầu vào ở từng mốc
khớp cách tạo từng ngày ban đầu và việc đổi dữ liệu sau một mốc không
đổi đầu vào của mốc đó. Không dùng quan sát của ngày sau làm đầu vào
quyết định ngày trước dù xử lý theo lô.

[inventory_validation.py](../src/forecast/inventory_validation.py)
lưu cache trong `data/processed/inventory_validation/<hash>/`. Khóa phụ
thuộc dữ liệu, code tạo dự báo, phiên bản thư viện, mốc chia, đặc trưng,
tham số mô hình và độ dài dự báo. Kiểm tra SHA-256 của tệp cache trước
khi dùng lại. Đổi điều kiện liên quan thì tạo cache mới, không dùng dự
báo cũ mà không kiểm tra.

Sáu lần fit kết thúc d_1605, d_1633, d_1661, d_1689, d_1717, d_1745.
Mỗi lần tạo dự báo cuối ngày của khối 28 ngày tiếp theo. Mô hình học
nhãn tới đúng mốc fit; đầu vào tại ngày quyết định chỉ dùng lịch sử
tới ngày đó và lịch tương lai giả định biết trước.

Cache có 199.584 dòng = 297 chuỗi × 168 ngày × 4 độ dài. Mô hình và
provenance lưu trong MLflow. Cache và MLflow được Git bỏ qua; cần giữ
các thư mục này khi sao lưu để không phải học lại mô hình.

## Kết quả cục bộ đã đối chiếu

Lần chạy đầy đủ là `68854edd7dbf47369ec6095d15b041af`; lần chạy lại dùng
cache là `4945f6a2f95b4e43b40085fd7983886f`. Cả hai FINISHED, cùng nguồn
dự báo `5dd90c9771d04ec29807af99957d1e57`. Bảng mọi ứng viên, bảng chọn,
nhật ký ngày và chẩn đoán dự báo của hai lần khớp nhau.

- 108 cấu hình, 32.076 lượt cấu hình–chuỗi, 891 dòng chọn/giữ trạng thái.
- Có 291 chuỗi nhu cầu dương và 6 chuỗi không có nhu cầu validation.
- Cách cố định tìm được ứng viên đạt cho 270 chuỗi; 21 chuỗi chưa có
  ứng viên đạt trong lưới; 6 chuỗi không có nhu cầu.
- Cách lịch sử: 279 đạt, 12 chưa có ứng viên đạt, 6 không có nhu cầu.
- Cách phân vị: 291 đạt, 0 chưa có ứng viên đạt, 6 không có nhu cầu.
- 858 đường đi đã chạy lại bằng simulator gốc và khớp, gồm 840 cấu
  hình đạt và 18 cấu hình chỉ dùng báo chi phí ở nhóm không nhu cầu.
- Có 270 chuỗi cùng có cấu hình đạt ở cả ba cách.

**Chưa trả lời được câu hỏi ở cùng mức đáp ứng đạt thực tế chỉ từ việc
cùng vượt 95%.** Trên nhóm 270 chuỗi chung, mức đáp ứng trung bình là
khoảng 96,77% / 96,52% / 96,63% theo thứ tự cố định / lịch sử / phân vị.
Chênh giữa mức cao nhất và thấp nhất trong mỗi chuỗi trung bình khoảng
1,53 điểm phần trăm, lớn nhất khoảng 4,88 điểm phần trăm.

Chi phí trung bình mỗi chuỗi cho **cả kỳ 168 ngày** trên nhóm chung
lần lượt khoảng 2,374788 / 2,448050 / 2,600599 USD, theo mô hình lưu kho
đã giả định. Kết quả sơ bộ này **chưa cho thấy cách phân vị rẻ hơn**.
Không đổi lưới để ép phương pháp mới thắng. Cần đọc cùng mức đáp ứng
thực tế, phân tích theo chuỗi và kiểm tra ở các bước sau; đây còn là
validation đã dùng lựa chọn tham số, chưa phải đánh giá ngoài mẫu cuối.

`cumulative_forecast_diagnostics.csv` ghi pinball và tỷ lệ quan sát <=
phân vị theo từng độ dài, tách raw và sau xử lý. Chỉ chấm các tổng kết
thúc trong validation; 6.831 dòng có đích vượt ranh giới không dùng
nhãn test để chấm. Tỷ lệ <= q95 sau xử lý khoảng 94,45% cho ba ngày và
92,53% cho mười ngày; việc sửa thứ tự không tự hiệu chỉnh đúng xác suất.
Các tổng chồng lấn và các chuỗi có thể liên quan, chưa suy ra khoảng
tin cậy hoặc kiểm định từ các tỷ lệ mô tả này.

## Chạy lại và xem tệp

Từ gốc repo, `.venv` đã kích hoạt:

```powershell
python -m src.simulation.run_calibration
python -m pytest tests/test_inventory_calibration.py tests/test_cumulative_quantiles.py tests/test_quantile_policy.py -q
python -m pytest
```

Lần đầu có sáu lần học ba mô hình nên có thể mất vài phút. Lần sau
thấy dòng `Forecast cache hit` nếu dữ liệu và code dự báo vẫn khớp.
Mỗi lần hiệu chỉnh vẫn mô phỏng/chọn/đối chiếu lại từ đầu và tạo thư
mục run mới; không lấy một bảng lựa chọn cũ để giả làm chạy lại.

Thư mục `reports/simulation/week6_calibration/<run_id>/` chứa:

- `protocol.json`: các lựa chọn được ghi trước khi tính kết quả ứng viên.
- `candidate_grid.csv`: lưới 108 cấu hình.
- `candidates_valid.csv`: đủ 32.076 dòng, kể cả cấu hình không đạt.
- `selected_valid.csv`: đủ 891 dòng, có trạng thái, tham số và số ứng
  viên khả thi; không bỏ các chuỗi không đạt hoặc không có nhu cầu.
- `selected_daily.parquet`: 144.144 dòng nhật ký của 858 cấu hình đã
  đối chiếu; nối với bảng chọn qua id và policy để đọc trạng thái.
- `cumulative_forecast_diagnostics.csv`: chỉ số dự báo tổng trên validation.
- `run_info.json`: nguồn dự báo, kết quả, số ca đối chiếu và cờ test chưa chạy.

Người thực hiện gửi run `6be854e71682474087dd3a4cb24f825b` FINISHED;
đã đối chiếu toàn bộ bảng ứng viên, bảng chọn, nhật ký, chẩn đoán và
metadata với tham chiếu: khớp, chỉ mã run khác. Kiểm thử người thực hiện:
**48 passed, 1 warning in 9.58s**, toàn repo **360 passed, 1 warning in
27.93s**. Cảnh báo deprecation MLflow không làm sai kết quả. Ruff cục bộ đạt.
Mục 7 đã xác nhận; mục 8 kiểm tra quan hệ mục tiêu–chi phí. Mục 9 sẽ chốt
bảng sơ bộ và phần diễn giải thay vì coi các file trung gian này là kết luận cuối.
