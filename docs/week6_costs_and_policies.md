# Tuần 6 — Chi phí và các cách đặt hàng

Nguồn thứ tự công việc: phần tuần 6 của `do_an_3_tien_do.md` do người
thực hiện cung cấp ngày 17/11/2026. Tuần 5 đã hoàn tất; lần kiểm tra trước
khi bắt đầu tuần 6 đạt 190 tests. Đã có bảng chi phí validation sơ bộ
ở mục 9; chưa kết luận ở cùng mức đáp ứng thực tế hoặc trên test tồn kho.

Thực hiện từng đầu mục. Với mục có code: kiểm tra cục bộ, bàn giao lệnh
chạy, chờ người thực hiện gửi output và xác nhận đạt rồi mới commit bằng
tiếng Anh và sang mục tiếp theo.

## Tiến độ theo file kế hoạch

- [x] 1. Chi phí lưu kho theo tỷ lệ giá trị hàng mỗi năm, có nguồn tham khảo.
  Người thực hiện gửi output khớp tham chiếu, 20 test mới và 210 test
  toàn repo đạt; đã xác nhận mục 1.
- [x] 2. Cố định mức đáp ứng mục tiêu thay vì đoán chi phí thiếu hàng.
  Người thực hiện gửi cấu hình đúng và xác nhận mục tiêu chính 95%,
  lưới độ nhạy 90%, 95%, 98% theo lượng hàng.
- [x] 3. Cách 1: điểm đặt hàng cố định.
  Người thực hiện gửi demo khớp đáp án, 23 tests mới và 233 tests toàn
  repo đạt; đã xác nhận mục 3.
- [x] 4. Cách 2: (s,S), tồn kho an toàn từ thống kê lịch sử.
  Người thực hiện gửi hai demo khớp tham chiếu, 38 tests mới và 271 tests
  toàn repo đạt; đã xác nhận phần triển khai mục 4.
- [x] 5. Cách 3: đặt hàng dựa trên dự báo theo khoảng.
  Người thực hiện gửi demo khớp, run M5 hoàn tất và 304 tests đạt;
  đã xác nhận phần triển khai, chưa hiệu chỉnh mức đáp ứng.
- [x] 6. Hàm tính tổng chi phí, chi phí lưu kho, tỷ lệ hết hàng và mức đáp ứng.
  Người thực hiện gửi hai ví dụ khớp, 41 tests mới và 345 tests toàn
  repo đạt; đã đối chiếu CSV/JSON, hoàn tất phần hàm đo.
- [x] 7. Chạy trên nhiều sản phẩm và hiệu chỉnh tham số bằng validation.
  Run người thực hiện `6be854e71682474087dd3a4cb24f825b` khớp toàn bộ bảng
  và nhật ký tham chiếu; 48 tests liên quan, 360 tests toàn repo đạt.
  Đã xác nhận 36 cấu hình mỗi cách trên 297 chuỗi; chi tiết ở tài liệu mục 7.
- [x] 8. Kiểm tra quan hệ giữa mức đáp ứng và chi phí.
  Run người thực hiện `5802ea6a56ff4eecbd0e2cae9226889b` khớp toàn bộ
  tham chiếu, không có vi phạm; 20 tests mới và 380 tests toàn repo đạt.
- [x] 9. Lưu bảng chi phí sơ bộ.
  Run người thực hiện `158ddb0fe0bf4fe4b95afde4552c232a` khớp toàn bộ
  CSV, HTML, PNG và metadata tham chiếu; 17 tests mục 9 và 397 tests
  toàn repo đạt. Tuần 6 hoàn tất; xem `reports/week6_inventory_costs.md`.

Lưu ý khi đến mục 8: hạ **ràng buộc mức đáp ứng** mở rộng tập lựa chọn,
nên chi phí tối ưu trên cùng tập ứng viên có thể giảm hoặc giữ nguyên.
Một lần mô phỏng bất kỳ không bảo đảm chi phí giảm nghiêm ngặt. Sẽ kiểm
tra theo cách chọn chính sách thực tế, không sửa số liệu để ép xu hướng.

### Khi nào mới hiệu chỉnh và kết luận tham số đã tốt?

Việc xác nhận mục 3–5 chỉ chốt rằng code thực hiện đúng quy tắc đã ghi,
được kiểm tra bằng tính tay và tests; chưa xác nhận tham số tối ưu hoặc
đạt 95% trên M5. Các cấu hình khởi đầu vẫn có nhãn giả định/chưa hiệu chỉnh.

Ngay trong tuần 6, sau khi có đủ ba chính sách và hàm đo ở mục 6, mục
7–9 phải thử tập ứng viên tham số trên validation, đo chi phí cùng mức
đáp ứng, chọn cấu hình đạt mục tiêu với chi phí thấp nhất trong phạm vi
đã thử và lưu cả trường hợp không đạt. Cần chốt lưới ứng viên, cách xử
lý trạng thái đầu và quy tắc lựa chọn trước khi chạy so sánh. Không coi
tuần 6 hoàn tất chỉ vì tests của các chính sách đều đạt.

Tham số cần hiệu chỉnh gồm r,Q của cách 1; độ dài lịch sử, hệ số dự phòng,
khoảng bù của cách 2; các tham số điều khiển cách 3. Tỷ lệ lưu kho 20%
và thời gian chờ là giả định vận hành, không học được từ doanh số M5;
không đổi chúng chỉ để làm một phương pháp thắng. Tuần 9 khảo sát các
kịch bản vận hành này. Tuần 8 mở rộng/kiểm tra so sánh với dự báo và mức
đáp ứng đạt thực tế gần nhau. Cấu hình chọn trên validation được giữ
khi đánh giá test; đạt mục tiêu trên validation chưa bảo đảm đạt trên test.

## Mục 1 — Giá trị hàng và chi phí lưu kho

Chi phí lưu kho là chi phí do giữ hàng trong kho theo thời gian. Ví dụ,
tiền bị giữ trong hàng tồn hoặc chi phí chỗ chứa hàng có thể được gộp
vào một tỷ lệ hằng năm. Đồ án dùng một hệ số tổng hợp để mô phỏng,
không có số liệu chi phí vận hành thật của Walmart.

### Nguồn công thức và phần tự giả định

Oracle mô tả chi phí giữ một đơn vị hàng trong một năm bằng tỷ lệ carrying
cost nhân với standard cost của đơn vị hàng. Tài liệu Inventory cũng
giải thích tỷ lệ này là phần chi phí nội bộ để giữ một đơn vị trong một
năm. Hai nguồn hỗ trợ **cách lập mô hình theo tỷ lệ giá trị hàng**.

- [Oracle Replenishment Planning, How EOQ Is Calculated](https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/25c/faurp/how-eoq-is-calculated-in-oracle-replenishment-planning.html).
- [Oracle Inventory User's Guide, General Planning Attribute Group, Cost](https://docs.oracle.com/cd/E26401_01/doc.122/e48820/T291651T427992.htm).

Đọc và đối chiếu nguồn ngày 17/11/2026. Các nguồn này **không xác nhận
20%/năm cho Walmart** và không cung cấp giá vốn của tập con M5.

Các lựa chọn khởi đầu của đồ án:

- **Giả định:** tỷ lệ lưu kho `annual_holding_rate = 0.20`, nghĩa là
  20% giá trị hàng mỗi năm. Đây là mức minh họa để bắt đầu thực nghiệm,
  chọn một số tròn để dễ đối chiếu phép tính, chưa được ước lượng từ
  dữ liệu hoặc xác nhận với doanh nghiệp. Lưu
  trong cấu hình để thay đổi khi phân tích độ nhạy ở tuần 9.
- **Giả định định giá:** dùng `sell_price` của M5 làm giá trị một đơn vị
  hàng, đơn vị USD. M5 cung cấp giá bán, không cung cấp giá nhập/giá vốn.
  Vì vậy chi phí tính ra là chi phí mô phỏng theo giá bán đại diện,
  không phải chi phí lưu kho thực tế của Walmart. Không tự đoán biên lợi
  nhuận để suy ra giá vốn.
- **Quy ước thời gian:** một năm quy đổi bằng 365 ngày lịch cố định,
  kể cả khi giai đoạn đánh giá có ngày nhuận. Đây là xấp xỉ tự chọn.
- **Quy tắc tránh nhìn trước:** lấy giá của chính chuỗi tại ngày mốc
  trước kỳ mô phỏng rồi giữ cố định suốt kỳ đó, giống nhau cho mọi chính
  sách. Chạy validation dùng giá tại d_1605. Nếu sau này đánh giá test,
  dùng giá đã biết tại d_1773, không dùng giá tương lai của test.
  Thiếu, trùng hoặc giá không hợp lệ tại mốc sẽ báo lỗi; không lấy giá
  tương lai để bù và không lấy giá của chuỗi khác.

Gọi `v` là giá trị một đơn vị, `r` là tỷ lệ năm, `D` là số ngày quy đổi:

```text
h_nam  = v * r       (USD / đơn vị hàng / năm)
h_ngay = v * r / D   (USD / đơn vị hàng / ngày lịch)
```

Ví dụ **hoàn toàn giả định**: một đơn vị có giá trị 10 USD, tỷ lệ 20%,
D = 365. Giữ một đơn vị cả năm tốn 2 USD trong mô hình; mỗi ngày tốn
`2 / 365`, khoảng 0,00547945 USD. Giữ 5 đơn vị trong 73 ngày tốn 2 USD.
Không phải giữ hàng là mất ngay 20% giá trị mỗi ngày.

### Quy ước ghép với nhật ký ở mục 6

Mục 1 mới tạo hệ số chi phí cho một đơn vị mỗi ngày. Khi tính chi phí
của nhật ký mô phỏng ở mục 6, sẽ dùng quy ước sau:

```text
chi_phi_luu_kho_ngay_t = closing_stock_t * h_ngay
chi_phi_luu_kho_ky    = tổng chi phí lưu kho của các ngày trong kỳ
```

**Giả định đo tồn:** lấy tồn cuối ngày đại diện lượng giữ của ngày đó.
Do chưa có thời điểm bán trong ngày, đây là phép xấp xỉ; hàng nhận rồi
bán hết trong ngày không bị tính phí theo quy ước này. Hàng đang về
không được tính vào lượng tồn chịu phí. Ngày đóng cửa vẫn phát sinh phí
nếu có tồn cuối ngày, vì hàng vẫn nằm trong kho. Tồn cuối ngày cuối kỳ
được tính một ngày; không cộng thêm chi phí của các ngày ngoài kỳ.

Không làm tròn hệ số hằng ngày về cent, vì hàng giá thấp có thể bị làm
tròn thành 0. Giữ số thực trong tính toán, chỉ định dạng khi trình bày.
Đây mới là thành phần lưu kho; định nghĩa tổng chi phí và các thành phần
được bao gồm sẽ được ghi rõ tại mục 6.

### Code và cách kiểm tra mục 1

- [Cấu hình](../configs/inventory_costs.toml) lưu tỷ lệ và quy ước số ngày.
- [Module](../src/simulation/holding_cost.py) đọc cấu hình, lấy giá đúng
  chuỗi/ngày mốc và quy đổi hệ số ngày.
- [Test](../tests/test_holding_cost.py) đối chiếu phép tính tay, tỷ lệ 0,
  giá không hợp lệ, giá thiếu/trùng và việc giá tương lai không ảnh hưởng
  định giá tại mốc.

Tại gốc repo, với `.venv` đã kích hoạt:

```powershell
python -m src.simulation.holding_cost
python -m pytest tests/test_holding_cost.py -q
python -m pytest
```

Lần chạy cục bộ dùng lại chuỗi minh họa tuần 5:

```text
Annual holding rate: 20.00%
Days per year: 365
Series: FOODS_2_148_WI_1_evaluation
Price origin: d_1605 (training cutoff)
M5 sell_price used as fixed unit value: 2.680000 USD/unit
Annual unit holding cost: 0.536000000000 USD/unit/year
Daily unit holding cost: 0.001468493151 USD/unit/day
```

Giá 2,68 USD đọc từ M5 tại d_1605. Hai hệ số chi phí là kết quả tính
theo các **giả định** ở trên. Chưa tính chi phí của cả kỳ, chưa hiệu chỉnh
mức đáp ứng và chưa so sánh ba chính sách. Kiểm tra cục bộ đạt 20 tests
mới, toàn repo đạt `210 passed, 2 warnings in 17.71s`, Ruff đạt trên module
và test mới. Hai cảnh báo là deprecation SQLAlchemy trong MLflow và quyền
ghi cache pytest của tài khoản sandbox, đã gặp trước khi làm mục này.

Người thực hiện đã gửi output của ba lệnh trên: các hệ số khớp tham
chiếu, `20 passed in 0.16s` và `210 passed, 1 warning in 23.66s`.
Cảnh báo còn lại là deprecation SQLAlchemy trong MLflow; không có cảnh
báo cache trong lần chạy của người thực hiện. Mục 1 đã được đối chiếu đạt.

Mục 1 đã commit `fa1c570`, `Add configurable holding costs with origin-only
M5 valuation`.

## Mục 2 — Mức đáp ứng mục tiêu theo lượng hàng

### Đếm đơn vị hàng, không đếm lượt khách

Trong đồ án, thuật ngữ chính xác là **unit fill rate**, tỷ lệ lượng nhu
cầu được đáp ứng ngay bằng hàng có sẵn. Giáo trình của Manuel D. Rossetti
phân biệt thước đo này với tỷ lệ giao đủ từng giao dịch và tỷ lệ thời
gian có hàng. [Analysis of Inventory Systems, mục 1.6.2.2](https://rossetti.github.io/RossettiInventoryBook/01-Chapter1.html#fill-rates)
(đọc ngày 17/11/2026).

M5 chỉ có tổng số bán mỗi sản phẩm mỗi ngày trong đầu vào đang dùng,
không có từng giỏ hàng hoặc từng khách mua. Vì vậy không suy ra tỷ lệ
khách/đơn hàng được phục vụ đầy đủ từ tỷ lệ này.

```text
unit_fill_rate = tổng fulfilled / tổng demand
              = 1 - tổng lost_sales / tổng demand
```

Hai cách tính tương đương khi tổng nhu cầu dương theo quy tắc lost sales.
Các tổng lấy trên cùng một chuỗi, cùng kỳ đánh giá. Ví dụ **tự đặt để
minh họa**: nhu cầu ba ngày là `[2, 3, 5]`, đáp ứng `[2, 3, 4]`, bán mất
`[0, 0, 1]`. Mức đáp ứng theo lượng là `9 / 10 = 90%`. Có hai ngày được
đáp ứng đủ, nhưng `2 / 3` là một tỷ lệ khác, không thay cho unit fill rate.

Cách nói cũ "100 lượt muốn mua thì 95 lượt có hàng" trong bản khái niệm
ban đầu chưa đủ chính xác. Cách diễn giải được dùng từ bước này là:
**tổng nhu cầu 100 đơn vị hàng, kho đáp ứng được 95 đơn vị thì unit fill
rate bằng 95%**.

### Cấu hình khởi đầu

[Cấu hình mức đáp ứng](../configs/inventory_service.toml) ghi:

- `metric = "unit_fill_rate"`.
- `primary_target = 0.95`: mục tiêu chính là ít nhất 95% lượng nhu cầu.
- `sensitivity_targets = [0.90, 0.95, 0.98]`: các mức mục tiêu để xem khi
  yêu cầu đáp ứng thay đổi thì kết quả thay đổi thế nào.

**Giả định/lựa chọn thí nghiệm:** các mức 90%, 95%, 98% do đồ án tự chọn,
không phải cam kết dịch vụ đo được của Walmart hoặc mức bắt buộc của
ngành. Chọn 95% làm mốc chính trước khi chạy so sánh chính sách, dùng
90% và 98% để khảo sát yêu cầu thấp hơn/cao hơn. Chưa có mức nào được
khẳng định đạt trên toàn tập con.

### Quy tắc đánh giá dùng cho các bước tiếp theo

- Tính tỷ lệ bằng **tổng lượng**, không lấy trung bình tỷ lệ hằng ngày.
  Ngày không có nhu cầu không làm tăng tử số hoặc mẫu số. Ngày đóng cửa
  dùng nhu cầu 0 theo quy tắc tuần 5. Nếu cả kỳ có tổng nhu cầu 0 thì tỷ
  lệ không xác định (`NaN`/`null`), không tự gán 100%; vẫn báo chi phí.
- Mục tiêu áp dụng riêng cho mỗi cặp sản phẩm–cửa hàng trên cả kỳ đánh
  giá. Kỳ validation dự kiến gồm đủ 168 ngày. Chẩn đoán theo cửa sổ 28
  ngày được báo riêng; không lấy trung bình đều sáu tỷ lệ cửa sổ thay
  cho tỷ lệ tổng lượng cả kỳ. Cách gộp này dành cho vận hành kho, khác
  quy tắc gộp thước đo dự báo ở tuần 2–4.
- Báo kết quả từng chuỗi và tỷ lệ chuỗi đạt mục tiêu. Khi gộp, phân biệt
  trung bình đều tỷ lệ từng chuỗi với tỷ lệ tổng lượng qua mọi chuỗi;
  chỉ nhìn tỷ lệ gộp có thể để chuỗi bán nhiều che chuỗi không đạt.
- Chọn tham số chính sách trên validation, với cùng mục tiêu và quy
  tắc cho các cách đặt hàng. Không chọn lại tham số bằng test. Nếu tập
  ứng viên của một cách không đạt mục tiêu cho một chuỗi, ghi rõ không
  có cấu hình đạt trong phạm vi thử; không âm thầm loại chuỗi đó.
- Dùng điều kiện **mức đạt thực tế >= mục tiêu**, kiểm tra trước khi
  làm tròn để trình bày. Trong ví dụ M5 tuần 5 có tổng nhu cầu 19,
  `18 / 19 = 94,7368...%` chưa đạt 95%, còn `19 / 19 = 100%` thì đạt.
  Không phải mọi tỷ lệ mục tiêu đều đạt được chính xác với lượng nguyên.
- Cùng đạt ngưỡng 95% chưa đồng nghĩa cùng mức đạt thực tế: một cách
  có thể đạt 95%, cách khác đạt 99%. Luôn báo tỷ lệ thực tế cạnh chi phí;
  không gọi hai mức đó là "cùng mức đáp ứng đạt được". Việc so sánh ở
  mức thực tế gần nhau cần được xử lý khi hiệu chỉnh và ghép mô phỏng.

**Không đồng nhất với phân vị:** q95 là một ngưỡng dự báo theo xác suất;
coverage đếm quan sát nằm trong khoảng dự báo. Unit fill rate đếm lượng
hàng đáp ứng trong mô phỏng, còn chịu ảnh hưởng của tồn ban đầu, hàng
đang về, thời gian chờ và quyết định đặt. Chọn q95 chưa bảo đảm unit
fill rate đạt 95%.

### Vì sao chưa đặt chi phí thiếu hàng?

Dự án không biết lợi nhuận mất, chi phí khách bỏ đi hay tác động mua
lại của khách. Thay vì gán một khoản tiền phạt tùy đoán cho mỗi đơn vị
thiếu, sẽ tìm cấu hình chi phí thấp trong những cấu hình đạt mục tiêu
đáp ứng. Lượng bán mất vẫn được báo, không coi thiếu hàng là không có
hậu quả. Dạng tối ưu có ràng buộc dịch vụ được trình bày ở
[Rossetti, mục 1.6.3](https://rossetti.github.io/RossettiInventoryBook/01-Chapter1.html#the-problem-the-rest-of-the-book-solves).

Mục này cố định định nghĩa và mức mục tiêu trong TOML. Hàm tính chỉ số
và đọc cấu hình khi chạy so sánh sẽ được ghép ở các mục triển khai tiếp
theo; chưa thêm một hàm đo chỉ số khác với mục 6. Đã kiểm tra TOML đọc
được bằng `tomllib`. Người thực hiện đã gửi output:

```text
{'metric': 'unit_fill_rate', 'primary_target': 0.95, 'sensitivity_targets': [0.9, 0.95, 0.98]}
```

Output khớp cấu hình; người thực hiện xác nhận và yêu cầu chuyển tiếp.
Mục 2 hoàn tất. Đây là mức mục tiêu đã chốt cho thực nghiệm, chưa phải
mức đạt được từ mô phỏng.

Mục 2 đã commit `18257a7`, `Define unit fill rate targets and service
evaluation rules`.

## Mục 3 — Cách 1: điểm đặt hàng cố định

### Khi nào đặt và đặt bao nhiêu?

Dùng hai tham số giữ cố định trong một lần chạy cho một chuỗi:

- `reorder_point`, ký hiệu **r**: ngưỡng xét đặt, theo đơn vị hàng.
- `order_quantity`, ký hiệu **Q**: số đơn vị đặt mỗi lần.

Ý tưởng điểm đặt hàng kết hợp lượng đặt cố định được mô tả trong
[Oracle Replenishment Planning, Policy Assignment Sets, dòng ROP and order quantity](https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/25c/faurp/policy-assignment-sets.html)
(đọc ngày 17/11/2026). Nguồn dùng vị thế tồn kho gồm hàng có sẵn và hàng
đang về để xét chạm ngưỡng; lượng đặt là lượng cố định đã khai báo.

**Quy ước triển khai của đồ án:** xét một lần vào cuối mỗi ngày mở cửa,
sau nhận và bán theo bộ mô phỏng tuần 5. Đây là biến thể **xét hằng
ngày** của cách (r,Q), không mô phỏng xét liên tục sau từng lượt mua.

```text
vị thế trước đặt = tồn cuối ngày + hàng đang về trước đơn mới

nếu hôm nay đóng cửa:         đặt 0
nếu vị thế trước đặt <= r:    đặt Q
nếu vị thế trước đặt > r:     đặt 0
```

Ngay cả khi vị thế thấp hơn r nhiều, một lần xét vẫn chỉ đặt một lô Q.
Không lặp đặt nhiều lô cho tới khi vị thế vượt r trong cùng ngày. Khi
thử tham số ở các mục sau, cần giữ quy tắc này và ghi rõ nếu Q quá nhỏ
khiến chính sách không đáp ứng mục tiêu. `r` được phép bằng 0, `Q` phải
là số nguyên dương; cả hai đều tính bằng đơn vị hàng.

Ví dụ **giả định r = 4, Q = 6**: vị thế bằng 4 hoặc 3 đều đặt 6. Vị thế
bằng 5 thì không đặt. Đây khác demo tuần 5 đặt bù lên một mức cố định:
demo đó với mức đặt tới 4 và vị thế 3 chỉ đặt 1; cách (r,Q) đặt cả lô 6.
Ngưỡng r quyết định lúc đặt, không phải lượng hàng cần có sau khi đặt.

Nếu kho không còn hàng nhưng đang chờ 6 đơn vị về, vị thế bằng 6. Với
r = 4 sẽ không đặt thêm. Nhờ vậy không bỏ qua các đơn đã đặt. Hàng đang
về chưa bán được hôm nay, nên quy tắc này vẫn có thể gặp thiếu hàng;
chất lượng của r,Q cần được đo bằng mô phỏng, không suy ra từ công thức.

### Code và quy tắc ngày đóng cửa

[FixedReorderPolicy](../src/simulation/policies.py) là một đối tượng
gọi được bằng `policy(state)`, dùng trực tiếp với giao diện tuần 5:

```python
from src.simulation.inventory import simulate_inventory
from src.simulation.policies import FixedReorderPolicy

policy = FixedReorderPolicy(reorder_point=4, order_quantity=6)
result = simulate_inventory(
    [3, 4, 2, 7, 3], initial_stock=7, lead_time_days=2, policy=policy,
)
```

Chính sách giữ r,Q bất biến, không tự cập nhật từ `demand_history` và
không đọc dữ liệu tương lai. Có thể dùng lại cùng đối tượng qua các lần
mô phỏng vì nó không giữ trạng thái đặt hàng của lần chạy trước.

Tham số `closed_days` nhận các chỉ số ngày tuyệt đối của simulator, ví
dụ `frozenset({1792})` ứng với 25/12/2015 trong M5. Chính sách trả 0
vào ngày này; lớp nối dữ liệu vẫn phải đặt nhu cầu ngày đóng cửa về 0
theo tuần 5. Simulator tiếp tục nhận đơn đến hạn và đếm ngày lịch.
Không tự suy ra cửa hàng đóng cửa từ việc nhu cầu của một ngày bằng 0.

### Ví dụ năm ngày có đáp án tính tay

**Toàn bộ các số ở ví dụ này là tự đặt**, không phải kết quả từ M5:
nhu cầu `[3, 4, 2, 7, 3]`, tồn ban đầu 7, L = 2 ngày, r = 4, Q = 6,
không có đơn đang về lúc đầu, không có ngày đóng cửa.

1. Ngày 1 bán 3 từ 7, còn 4. Vị thế 4 chạm r nên đặt 6, đến ngày 3.
2. Ngày 2 bán 4, còn 0; đang chờ 6 nên vị thế 6 > r, không đặt.
3. Ngày 3 nhận 6, bán 2, còn 4; đặt 6, đến ngày 5.
4. Ngày 4 có 4 nhưng nhu cầu 7: đáp ứng 4, bán mất 3. Vị thế gồm 6
   đang về nên không đặt thêm.
5. Ngày 5 nhận 6, bán 3, còn 3. Đặt 6, đến ngày 7, sau cuối ví dụ.

Kết quả cần khớp:

```text
Demand=19, fulfilled=16, lost sales=3, ending stock=3
Orders by day: [6, 0, 6, 0, 6]
Pending orders (arrival day -> quantity): {7: 6}
```

Kiểm tra bảo toàn hàng: `7 ban đầu + 12 nhận trong kỳ - 16 bán = 3 tồn
cuối`; 18 đã đặt trừ 12 đã nhận còn 6 đang về. Mức đáp ứng của ví dụ là
`16 / 19`, khoảng 84,21%, chưa đạt mục tiêu chính 95%. Mục đích là kiểm
tra nhánh đặt/không đặt và thiếu hàng bằng số tính tay; r,Q chưa được
hiệu chỉnh để đạt mục tiêu và chưa dùng để kết luận so sánh chi phí.

### Lệnh chạy và kiểm thử

Tại gốc repo, với `.venv` đã kích hoạt:

```powershell
python -m src.simulation.fixed_reorder_demo
python -m pytest tests/test_fixed_reorder_policy.py -q
python -m pytest
```

[Module demo](../src/simulation/fixed_reorder_demo.py) in toàn bộ nhật ký
và tổng lượng trên. [23 tests mới](../tests/test_fixed_reorder_policy.py)
đạt cục bộ: đối chiếu nhật ký tính tay, dấu <= ở ngưỡng, hàng đang về,
một lô mỗi ngày, ngày đóng cửa, ngưỡng 0, tham số không hợp lệ và việc
dùng lại chính sách. Ruff đạt trên module chính sách, demo và test mới.
Toàn repo đạt `233 passed, 2 warnings in 66.92s` trong lần kiểm tra cục
bộ. Hai cảnh báo vẫn là deprecation SQLAlchemy trong MLflow và quyền ghi
cache pytest của tài khoản sandbox, đã ghi từ trước.

Khi đến bước chạy nhiều sản phẩm, r,Q sẽ được chọn riêng cho từng chuỗi
theo cùng quy tắc validation, rồi giữ cố định trong kỳ; không áp nguyên
r = 4, Q = 6 cho cả tập con. Cấu hình trạng thái đầu dùng để so sánh
cũng cần được chốt chung giữa các cách, thay vì lấy tồn 7 của ví dụ này.
Người thực hiện đã gửi output demo khớp toàn bộ nhật ký và tổng lượng,
`23 passed in 0.06s` và `233 passed, 1 warning in 28.09s`. Cảnh báo còn
lại là deprecation SQLAlchemy trong MLflow. Người thực hiện xác nhận
"ok nhé"; mục 3 đã đối chiếu đạt.

Mục 3 đã commit `c031816`, `Add daily fixed reorder point policy and
hand-checked demo`.

## Mục 4 — Cách 2: (s,S) theo thống kê lịch sử

### Hai ngưỡng có vai trò khác nhau

**s** là ngưỡng kích hoạt đặt hàng; **S** là mức vị thế muốn đạt sau
khi đặt. Xét một lần cuối mỗi ngày mở cửa:

```text
IP = tồn có sẵn + hàng đang về, trước đơn mới hôm nay
nếu IP <= s:  đặt S - IP
nếu IP > s:   đặt 0
```

Ngày đóng cửa dừng đặt mới, vẫn nhận hàng đến hạn. Code yêu cầu s >= 0
và S > s, theo đơn vị nguyên. Ví dụ s = 6, S = 12: vị thế 4 thì đặt 8,
vị thế 6 thì đặt 6, vị thế 7 thì không đặt. Lượng đặt thay đổi, khác
cách (r,Q) luôn đặt Q khi chạm ngưỡng.

Quy tắc đặt tới mức trên khi chạm mức dưới có trong
[Oracle Replenishment Planning, Min-Max Planning](https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/25c/faurp/examples-of-replenishment-orders-for-different-policy-types.html).
Khái niệm tồn an toàn là phần ngưỡng đặt vượt nhu cầu kỳ vọng trong
thời gian chờ được trình bày bởi
[Paul A. Jensen, Stochastic Inventory System](https://utw11041.utweb.utexas.edu/ORMM/omie/computation/unit/invent_add/stochastic.html).
Đọc các nguồn ngày 17/11/2026. Các nguồn hỗ trợ khái niệm và quy tắc;
cách ước lượng s,S dưới đây là **quy tắc thử nghiệm của đồ án**, chưa
phải công thức tối ưu đã được chứng minh cho kho lost sales này.

### Lấy phần dự phòng từ dao động của lịch sử

Tại một mốc đã biết, lấy W ngày lịch gần nhất của chính chuỗi, kết thúc
ở mốc đó. Không dùng ngày sau mốc. L là thời gian chờ giả định. Tạo tổng
nhu cầu của từng đoạn L ngày liên tiếp trong W ngày này.

Ví dụ **tự đặt**: lịch sử `[1, 1, 3, 3]`, L = 2. Ba tổng hai ngày là
`[2, 4, 6]`, trung bình bằng 4, độ lệch chuẩn mẫu bằng 2. Độ lệch chuẩn
cho biết các tổng lịch sử dao động quanh trung bình mạnh đến mức nào.

Quy tắc khởi đầu:

```text
mu_L    = trung bình các tổng L ngày trong lịch sử
sigma_L = độ lệch chuẩn mẫu của các tổng đó (ddof = 1)
du_phong_truoc_lam_tron = k * sigma_L
s = ceil(mu_L + k * sigma_L)

gap = max(1, ceil(trung bình nhu cầu ngày * order_cover_days))
S = s + gap
```

`ceil` làm tròn lên để đặt theo đơn vị nguyên. Chỉ làm tròn sau khi
cộng trung bình và phần dự phòng; không làm tròn riêng từng thành phần.
Do làm tròn, chênh lệch thực tế `s - mu_L` có thể lớn hơn `k * sigma_L`.
`gap` chỉ là khoảng cách S - s, không phải tồn kho trung bình đo được.

**Lựa chọn khởi đầu** trong
[inventory_historical.toml](../configs/inventory_historical.toml):

- W = 56 ngày, tức tám tuần lịch để bắt đầu ước lượng.
- k = 1, hệ số nhân độ dao động; có thể thay khi hiệu chỉnh.
- `order_cover_days = 7`: lấy một tuần nhu cầu trung bình làm khoảng
  cách ban đầu giữa hai ngưỡng.
- Khoảng cách tối thiểu là 1 đơn vị, kể cả khi toàn bộ lịch sử gần đây
  bằng 0, để giữ S > s. Đây là quy ước tự chọn, không phải nhu cầu dự báo
  dương đã quan sát. Chi phí của lượng này vẫn phải được tính khi đánh giá.

Các mức 56/1/7 là **giả định thí nghiệm chưa tối ưu**, không lấy từ
tham số vận hành thật của Walmart. k không phải tỷ lệ đáp ứng, cũng
không được tự gán bằng phân vị chuẩn ứng với 95%. Công thức này không
bảo đảm unit fill rate 95%; phải chạy mô phỏng và hiệu chỉnh trên
validation theo mục 2.

Ước lượng trực tiếp từ tổng L ngày tránh phải suy độ lệch chuẩn tổng
bằng công thức `sigma_ngay * sqrt(L)` với giả định các ngày độc lập.
Tuy nhiên, các đoạn lịch sử chồng lấn nên không phải các mẫu độc lập.
Ở bước này chỉ dùng thống kê mô tả, không suy ra khoảng tin cậy hoặc
xác suất bảo đảm từ số đoạn. Cũng chưa xử lý riêng mùa vụ theo thứ;
giả định mức nhu cầu gần đây còn hữu ích cho kỳ sắp tới cần được kiểm tra.

### Ngày lịch, mốc dữ liệu và cập nhật tham số

[fit_historical_ss](../src/simulation/historical_policy.py) kiểm tra đủ
mỗi ngày trong cửa sổ lịch sử, không trùng ngày, ngày nối tiếp, lượng
nguyên không âm và chuỗi đã bắt đầu bán trước hoặc tại đầu cửa sổ.
Cần W >= L + 1 để có ít nhất hai tổng L ngày cho độ lệch chuẩn mẫu.

Ngày đóng cửa trong lịch sử được đặt nhu cầu 0 và giữ lại trong trục
ngày lịch; không xóa ngày đó khỏi các đoạn L ngày. Trung bình nhu cầu
ngày ở công thức gap cũng tính trên trục lịch này, khác trung bình
ngày mở cửa dùng riêng trong demo tuần 5. Quy tắc này phù hợp với L tính
theo ngày lịch và được lưu trong mô tả thực nghiệm.

Hàm chỉ ước lượng từ dữ liệu đến `origin_day`; giá trị trả về gồm một
[SSPolicy](../src/simulation/policies.py) bất biến và các thống kê để
đối chiếu. Ngưỡng giữ nguyên cho tới khi người gọi fit lại. Đổi L cần
ước lượng lại vì các tổng L ngày thay đổi. Khi ghép chạy nhiều sản phẩm,
cần phân biệt lịch học lại mô hình 28 ngày và cập nhật thông tin mỗi ngày:
thống kê cách 2 và đầu vào dự báo cách 3 sẽ cùng được cập nhật bằng nhu
cầu đã biết đến ngày quyết định. Không làm mới tồn và các đơn đang về
mỗi khi tính lại ngưỡng. Mục 4 chưa triển khai runner
toàn kỳ hoặc chọn tham số bằng validation.

### Hai lần chạy để đối chiếu

Lần đầu dùng **dữ liệu hoàn toàn giả lập**. Lịch sử d_1–d_4 là
`[1,1,3,3]`, L = 2, k = 1, số ngày bù = 3. Trung bình ngày 2, trung
bình tổng L ngày 4, độ lệch chuẩn mẫu 2, nên s = 6, gap = 6, S = 12.

Mô phỏng d_5–d_9 với nhu cầu `[3,4,2,7,3]`, tồn đầu 7 và không có đơn
đầu kỳ. Các số này là minh họa, không dùng cấu hình 56/1/7 của M5.

1. d_5 bán 3, còn 4; đặt `12 - 4 = 8`, về d_7.
2. d_6 bán 4, còn 0; có 8 đang về, vị thế 8 > s nên không đặt.
3. d_7 nhận 8, bán 2, còn 6; chạm s, đặt 6 về d_9.
4. d_8 có 6, nhu cầu 7: bán mất 1. Vị thế bằng 6 đang về, chạm s,
   đặt thêm 6 về d_10. Có hàng đang về vẫn có thể đặt nếu vị thế <= s.
5. d_9 nhận 6, bán 3, còn 3; đang chờ 6 nên vị thế 9 > s, không đặt.

```text
s=6, S=12, gap=6
Demand=19, fulfilled=18, lost sales=1, ending stock=3
Orders by day: [8, 0, 6, 6, 0]
Pending orders (arrival day -> quantity): {10: 6}
```

Bảo toàn hàng: `7 + 14 nhận - 18 đáp ứng = 3 còn`; tổng đặt 20 trừ
14 đã nhận còn 6 đang về. Mức đáp ứng `18/19` xấp xỉ 94,74%, **chưa đạt
95%**. Không dùng ví dụ này để khẳng định tốt hơn cách 1; các ngưỡng và
lượng đặt đang là số minh họa, chưa so chi phí ở cùng mức đáp ứng.

Lần thứ hai chỉ **tính ngưỡng bằng train M5**, không mô phỏng đánh giá:
chuỗi `FOODS_2_148_WI_1_evaluation`, mốc d_1605, L = 3 và cấu hình
56/1/7. Cửa sổ d_1550–d_1605 có 0 ngày đóng cửa và 54 tổng ba ngày.

```text
Daily mean=0.964286; lead windows=54
Lead-sum mean=2.851852, std=2.301824, safety stock before rounding=2.301824
s=6, S=13, gap=7
```

Các thống kê trên đọc từ M5, các ngưỡng suy ra theo công thức và tham số
giả định. Lệnh không chấm validation/test, không hiệu chỉnh để đạt 95%
và không kết luận chi phí. Có thể đổi tham số bằng `--config` ở chế độ
`--m5`; ví dụ giả lập mặc định luôn giữ cấu hình riêng để đối chiếu tính tay.

Tại gốc repo, với `.venv` đã kích hoạt:

```powershell
python -m src.simulation.historical_policy
python -m src.simulation.historical_policy --m5
python -m pytest tests/test_historical_policy.py -q
python -m pytest
```

[38 tests mới](../tests/test_historical_policy.py) kiểm tra thống kê và
nhật ký tính tay, dấu <=, đặt đúng S - IP, hàng đang về, đóng cửa, làm
tròn, lịch sử toàn 0 sau khi đã bán, đầu vào sai, cửa sổ thiếu dữ liệu
và việc thay doanh số/ngày tương lai hoặc chuỗi khác không đổi ngưỡng.
Đã kiểm tra lại 23 tests của cách 1 sau khi dùng chung bước kiểm tra
danh sách ngày đóng cửa. Toàn repo đạt `271 passed, 2 warnings in 43.19s`;
Ruff đạt trên chính sách, module lịch sử và tests mới. Hai cảnh báo vẫn
là deprecation SQLAlchemy trong MLflow và quyền ghi cache pytest của
tài khoản sandbox đã có từ trước.

Người thực hiện đã gửi hai lần chạy khớp thống kê và lượng tham chiếu,
`38 passed in 0.27s` và `271 passed, 1 warning in 20.69s`. Cảnh báo còn
lại là deprecation SQLAlchemy trong MLflow. Người thực hiện xác nhận
"ok thì tiếp nhé" và yêu cầu làm rõ bước hiệu chỉnh; lịch hiệu chỉnh đã
được ghi ở đầu tài liệu. Mục 4 hoàn tất phần triển khai và kiểm tra;
cấu hình 56/1/7 tiếp tục là khởi đầu chưa hiệu chỉnh.

Mục 4 đã commit `c8f5519`, `Add historical s-S inventory policy and
clarify validation calibration`.

## Mục 5 — Cách 3: đặt theo phân vị tổng nhu cầu

### Vì sao cần thêm mô hình cho tổng nhu cầu?

Kết quả tuần 4 là phân vị từng ngày. Phân vị của tổng nhiều ngày không
mặc định bằng tổng các phân vị từng ngày. Ví dụ **hoàn toàn giả định**:
hai khả năng `(ngày 1, ngày 2)` là `(0,1)` và `(1,0)`, mỗi khả năng xác
suất 50%. q95 mỗi ngày đều bằng 1, tổng hai q95 bằng 2; nhưng tổng nhu
cầu luôn bằng 1 nên q95 của tổng bằng 1.

Vì vậy mục 5 thêm đích học **tổng nhu cầu**. Mỗi dòng train có mốc o,
độ dài h và nhãn bằng tổng nhu cầu từ o+1 đến o+h. Nhãn phải kết thúc
trước hoặc tại mốc fit. Ngày đóng cửa góp 0 nhưng vẫn giữ ngày lịch.
Đặc trưng chỉ dùng lịch sử tại o và lịch/giá theo quy ước đã có; không
đưa tổng nhu cầu tương lai vào đặc trưng.

[LightGBM hỗ trợ objective quantile và tham số alpha](https://lightgbm.readthedocs.io/en/stable/Parameters.html).
Đồ án tái sử dụng 23 đặc trưng và hàm fit tuần 4, học các mức 0,50/0,90/0,95
cho **nhãn mới**. Mô hình gộp các độ dài h thành một đầu vào horizon.
Trong cấu hình khởi đầu, chỉ học h = 3 và h = 10. Đây là thí nghiệm mới,
lưu riêng trong MLflow, không coi điểm coverage của mô hình từng ngày
tuần 4 là điểm của mô hình tổng. Các đặc trưng lịch đích hiện mô tả ngày
cuối đoạn, chưa bổ sung thống kê sự kiện cho cả đoạn; đó là giới hạn
của cấu hình khởi đầu này.

### Quy tắc đặt và thông tin dùng mỗi ngày

[Cấu hình](../configs/inventory_quantile.toml) có L = 3, số ngày bù = 7,
phân vị chọn tau = 0,95. Đây là **giả định/chọn lựa thí nghiệm**, chưa
được chọn bằng kết quả chi phí hoặc mức đáp ứng trên validation.

Tại cuối ngày t, gọi dự báo của tổng nhu cầu h ngày tiếp theo là Q(t,h):

```text
s_t = ceil(Q(t, L))
S_t = max(s_t + 1, ceil(Q(t, L + số_ngày_bù)))

nếu vị thế trước đặt <= s_t: đặt S_t - vị thế
còn lại:                    đặt 0
```

Dùng cùng mức phân vị cho cả hai độ dài. Đây là quy tắc điều khiển thử
nghiệm dùng phân vị của tổng, chưa chứng minh tối ưu cho kho lost sales.
Thời điểm nhận vẫn là đầu t+L theo tuần 5. Phân vị 95% không đồng nghĩa
unit fill rate 95%; còn phải hiệu chỉnh, đo chi phí và kiểm tra mức thực
tế. Số ngày bù hoặc L đổi thì phải có dự báo đúng các độ dài tương ứng,
không dùng tùy tiện tệp đã học chỉ cho 3/10 ngày.

[make_quantile_ss_policy](../src/simulation/quantile_policy.py) yêu cầu:

- Dự báo mang nhãn `target = cumulative_demand`, có độ dài và mốc fit;
  tệp dự báo từng ngày của tuần 4 không được dùng thay thế.
- Quyết định ngày t chỉ dùng dự báo có `origin_day = t`, mốc fit <= t.
  Thiếu ngày hoặc thiếu một độ dài thì báo lỗi, không bù từ ngày tương lai.
- Có xét hàng đang về. Ngày đóng cửa dừng đặt nhưng vẫn nhận hàng.
- Nếu mô hình cho phân vị của đoạn dài thấp hơn đoạn ngắn, lưu cờ
  `horizon_crossing`. Việc tăng S tới ít nhất s+1 được ghi bằng cờ
  `minimum_gap_applied`; không che giấu bước điều chỉnh này.

Ngưỡng có thể đổi theo ngày. Trong bước chạy toàn kỳ, dự kiến học lại
mô hình mỗi 28 ngày, nhưng đầu vào dự báo ngày t được cập nhật tới t.
Thống kê lịch sử của cách 2 cũng cập nhật tới t để hai cách cùng có
thông tin quá khứ. Cách 1 giữ r,Q cố định theo định nghĩa. Các giá trị
tham số điều khiển được chọn bằng validation rồi khóa cho test.

Theo giả định quan sát đã chốt ở tuần 5, sau mỗi ngày được biết đầy đủ
nhu cầu đầu vào gốc, kể cả phần kho giả lập không đáp ứng được. Dự báo
không dùng lượng `fulfilled` bị thiếu như thể đó là toàn bộ nhu cầu.
Đây là giới hạn quan sát của thực nghiệm, cần giữ khi diễn giải ứng dụng.

### Xử lý phân vị sai thứ tự và lưu giá trị gốc

Các mô hình phân vị học riêng có thể cho q50 > q90 hoặc q90 > q95.
Lần kiểm tra đầu của mô hình tổng ghi nhận 100/594 dòng như vậy. Mục 5
áp dụng quy tắc trên lưới phân vị đang học: đặt dự báo âm về 0 rồi sắp
các giá trị theo thứ tự tăng dần. Giữ `q50_sum_raw`, `q90_sum_raw`,
`q95_sum_raw` và cờ `quantile_rearranged` để đối chiếu trước/sau.

Ý tưởng sắp lại để xử lý crossing được nghiên cứu trong
[Chernozhukov, Fernández-Val và Galichon, Quantile and Probability Curves Without Crossing](https://arxiv.org/abs/0704.3649).
Ở đây là quy tắc sắp trên ba mức rời rạc của đồ án; không suy ra bảo
đảm cải thiện chi phí hoặc đạt coverage từ định lý cho cả đường phân vị.
Các kết quả dự báo từng ngày đã chốt ở tuần 4 không bị tính lại bằng
quy tắc mới. Việc kiểm tra độ phủ và pinball của mô hình tổng vẫn phải
làm trên dự báo ngoài mẫu của chính mô hình tổng khi chạy thực nghiệm.

### Ví dụ giả lập để kiểm tra ghép chính sách

Giả định ở mỗi ngày d_5–d_9 có q95 của tổng hai ngày tiếp theo bằng 6,
của tổng năm ngày bằng 12. Các số này **tự đặt**, không lấy từ M5 và
không phải kết quả học mô hình. Dùng L = 2, số ngày bù = 3, tồn đầu 7,
nhu cầu `[3,4,2,7,3]`, không có đơn đầu kỳ. Mỗi ngày đều có s = 6, S = 12.

```text
Demand=19, fulfilled=18, lost sales=1, ending stock=3
Orders by day: [8, 0, 6, 6, 0]
Pending orders (arrival day -> quantity): {10: 6}
```

Kết quả giống ví dụ mục 4 vì cố ý chọn cùng ngưỡng để kiểm tra phần
ghép. Chưa có bằng chứng lợi thế giữa hai cách từ ví dụ này.

### Lần chạy M5 đầu tiên và phạm vi xác nhận

Lệnh `--m5` học qua d_1605, dự báo **tại cuối d_1606**, khi đã biết nhu
cầu của ngày d_1606 để xét đơn cuối ngày. Nhãn train vẫn chỉ đến d_1605;
doanh số và giá sau d_1606 bị xóa trước khi tạo đầu vào dự báo, lịch
được giả định biết trước. Không chấm điểm hoặc chọn tham số từ test.

Lần cục bộ sau bước sửa crossing là
`8b45a29fb4a04e17837cdcf78858e62b`, experiment
`week6-cumulative-demand-quantiles`, trạng thái `FINISHED`:

- 27.962 dòng train, 56 mốc lịch sử, ngày nhãn xa nhất d_1605.
- Ba mô hình phân vị, cấu hình 500 cây cho mỗi mô hình, seed 29.
- 594 dòng dự báo cho 297 chuỗi tại mốc d_1606, hai độ dài 3/10 ngày.
- Crossing giữa các mức phân vị: 100 dòng trước sắp, 0 sau sắp; giá trị
  gốc còn trong CSV. Đây là tính nhất quán theo cấu trúc, chưa là hiệu chỉnh
  xác suất hoặc mức đáp ứng kho.
- Chuỗi demo `FOODS_2_148_WI_1_evaluation`: sau xử lý, phân vị tổng ba
  ngày bằng 7,123869; tổng mười ngày bằng 16,516254; s = 8, S = 17.
  Đây là **số mô hình dự báo** và ngưỡng suy ra, chưa phải nhu cầu tương
  lai quan sát hoặc mức kho đã đạt 95%.

Mỗi lần chạy sinh mã và thư mục mới dưới
`reports/simulation/cumulative_quantiles/`, gồm `forecasts_cumulative.csv`,
`run_info.json`, `policy_levels_preview.csv`. Dự báo, cấu hình, code và
mô hình được lưu trong MLflow; file preview ngưỡng nằm ở thư mục kết quả.
Chế độ này mới xem ngưỡng tại ngày đầu cho chuỗi demo, chưa chạy kho M5
toàn kỳ. Lần cục bộ trước khi sửa crossing được giữ để đối chiếu, không
dùng làm đầu vào chính sách của phiên bản này.

### Lệnh chạy và tiêu chí hoàn tất

Tại gốc repo, với `.venv` đã kích hoạt:

```powershell
python -m src.simulation.quantile_policy
python -m src.simulation.quantile_policy --m5
python -m pytest tests/test_cumulative_quantiles.py tests/test_quantile_policy.py -q
python -m pytest
```

Lệnh M5 có huấn luyện ba mô hình; hãy chờ dòng `status: FINISHED` và
phần preview. Run ID/thư mục khác ví dụ là bình thường. Nếu chỉ sửa
công thức chính sách sau này, có thể dùng các dự báo đã lưu; không cần
học lại cho mọi thử nghiệm điều khiển dùng cùng các mức/độ dài.

[Tests nhãn tổng và lưu mô hình](../tests/test_cumulative_quantiles.py)
và [tests chính sách](../tests/test_quantile_policy.py) kiểm tra tổng
nhu cầu tính tay, ngày đóng cửa, ngăn nhãn tương lai vào đầu vào, nguồn
dự báo đúng ngày, mốc fit, xử lý crossing có lưu bản gốc và đơn đặt.
Có 33 tests mới đạt; toàn repo đạt `304 passed, 2 warnings in 27.45s`,
Ruff đạt trên hai module và hai file test mới. Hai cảnh báo vẫn là
deprecation SQLAlchemy trong MLflow và quyền cache pytest trong sandbox.
CSV của run cục bộ sau xử lý có 594 dòng, 14 cột, không trùng khóa;
đã đọc lại để xác nhận cờ sửa trên 100 dòng và không còn crossing.

Người thực hiện đã gửi hai demo khớp tham chiếu, `33 passed, 1 warning
in 9.28s` và `304 passed, 1 warning in 23.71s`, xác nhận chuyển tiếp.
Run M5 của người thực hiện là `9a25efd955564d1e84fe93fc31e68918`, trạng
thái FINISHED. Hai CSV dự báo/preview và JSON của run này đã đối chiếu
khớp run cục bộ sau sửa crossing. Nguồn người thực hiện được giữ tại
`reports/simulation/cumulative_quantiles/9a25efd955564d1e84fe93fc31e68918/`.

Mục 5 đã xác nhận phần triển khai. Mục 6 bổ sung hàm đo, rồi mục 7–9
phải thực hiện hiệu chỉnh validation như đã ghi ở đầu tài liệu; các
tham số hiện tại chưa được coi là đã tốt.

Mục 5 đã commit `f19e01a`, `Add cumulative quantile inventory policy and
preserve forecast diagnostics`.

## Mục 6 — Chi phí và các chỉ số đáp ứng từ nhật ký

### Phạm vi của tổng chi phí

[evaluate_inventory](../src/simulation/metrics.py) nhận nhật ký một chuỗi,
giá trị một đơn vị cố định trong kỳ, cấu hình chi phí và mục tiêu đáp
ứng. Hàm trả nhật ký kèm chi phí từng ngày và một bản tổng hợp.

```text
h_ngay = giá_trị_đơn_vị * tỷ_lệ_năm / số_ngày_quy_đổi_năm
chi_phí_lưu_kho = tổng tồn cuối từng ngày * h_ngay
chi_phí_đặt = số ngày có lượng đặt > 0 * phí_cố_định_mỗi_lần_đặt
tổng_chi_phí_mô_hình = chi_phí_lưu_kho + chi_phí_đặt
```

Nhật ký ngày dùng tồn cuối ngày như quy ước mục 1, tính cả ngày đóng
cửa khi còn hàng. Hàng đang về không chịu phí lưu kho. Phí đặt, nếu có,
tính khi đặt trong kỳ, kể cả đơn về sau cuối kỳ; đơn đặt trước kỳ rồi
nhận trong kỳ không bị tính thêm phí đặt. Không làm tròn tiền từng
ngày trước khi tính tổng. Tổng hợp dùng tổng đơn vị-ngày và số lần đặt
để các nhật ký có cùng hai lượng này cho cùng chi phí.

Oracle mô tả order cost là chi phí cố định của một lần đặt, không phụ
thuộc lượng đặt. [Oracle Inventory User's Guide, General Planning, Cost](https://docs.oracle.com/cd/E26401_01/doc.122/e48820/T291651T427992.htm)
(đọc ngày 17/11/2026). Nguồn hỗ trợ dạng mô hình, không cung cấp phí
đặt hàng thật của Walmart.

[Cấu hình chi phí](../configs/inventory_costs.toml) thêm
`ordering.fixed_cost_per_order = 0.0` USD. **Giả định phạm vi:** giá trị
0 nghĩa là chưa đưa khoản này vào trường hợp cơ sở, không phải đã đo
được đặt hàng miễn phí. Khi bằng 0, kết quả mang nhãn
`cost_scope = holding_only`; khi đặt một giá trị dương giả định cho
kịch bản, nhãn là `holding_plus_ordering`.

Một lần đặt ở đây là một lượng đặt dương của **một sản phẩm tại một
cửa hàng trong một ngày**. Nếu tính phí dương theo cách này, đó là giả
định tính theo dòng hàng; chưa mô hình hóa gộp nhiều sản phẩm trong cùng
một đơn mua nhà cung cấp. Không tự coi phí này là số liệu M5.

Tổng chi phí là tổng của các thành phần mô hình đang xét. Chưa gồm tiền
mua hàng, doanh thu/lợi nhuận bán mất hoặc mô hình hạn sử dụng riêng.
Không gán tiền phạt thiếu hàng: thay bằng ràng buộc mức đáp ứng đã chốt.
Các lượng bán mất vẫn được báo bên cạnh chi phí.

### Hạn chế cần nhớ khi phân tích độ nhạy chi phí

Nếu chỉ có lưu kho, giá và nhật ký giữ nguyên, đổi tỷ lệ năm chung từ
20% sang 40% làm mọi chi phí tăng gấp đôi. Với hệ số dương, thứ hạng và
cấu hình chi phí nhỏ nhất trong cùng tập ứng viên không đổi. Vì vậy
chỉ quét tỷ lệ lưu kho chung trong mô hình `holding_only` chưa phải
bằng chứng mạnh về độ bền của thứ hạng.

Khi đến tuần 9, cần nêu rõ tính chất này; có thể khảo sát phí đặt hàng
giả định dương để tạo đánh đổi giữa giữ hàng và đặt nhiều lần, cùng
kịch bản L và mục tiêu đáp ứng. Nếu dùng trọng số chi phí khác nhau theo
nhóm sản phẩm, cũng phải chốt đó là giả định. Không thay hệ số sau khi
xem kết quả chỉ nhằm làm phương pháp mới thắng.

### Tỷ lệ theo lượng và tỷ lệ theo ngày

Mức đáp ứng theo lượng vẫn theo mục 2 và khái niệm unit fill rate của
[Rossetti, mục 1.6.2.2](https://rossetti.github.io/RossettiInventoryBook/01-Chapter1.html#fill-rates).

```text
unit_fill_rate = tổng fulfilled / tổng demand
target_met = unit_fill_rate >= target_fill_rate, kiểm tra trước làm tròn
```

Nếu cả kỳ không có nhu cầu, `unit_fill_rate` và `target_met` không xác
định: lưu JSON `null`, không tự cho 100% hoặc đánh dấu đạt. Chi phí và
các số đếm vẫn được giữ để báo cáo.

Trong đồ án, cụm "tỷ lệ hết hàng" của kế hoạch được cụ thể hóa thành
**tỷ lệ ngày có thiếu hàng thực sự**, tên trường `stockout_day_rate`:

```text
stockout_days = số ngày có lost_sales > 0
stockout_day_rate = stockout_days / số ngày mở cửa
```

Đây là **định nghĩa đo của đồ án**, không phải xác suất kho trống tại
một thời điểm hoặc cycle service level. Ngày bán vừa hết nhưng đáp ứng
đủ không tính là ngày thiếu; ngày không ai mua cũng không tính là thiếu
chỉ vì tồn bằng 0. Ngày mở cửa có nhu cầu 0 vẫn nằm trong mẫu số ngày.

Báo thêm `stockout_demand_day_rate`, cùng tử số nhưng chỉ chia cho số
ngày có nhu cầu dương, để người đọc thấy khác biệt mẫu số. Nếu không có
ngày mở cửa thì tỷ lệ theo ngày mở cửa là null; nếu không có ngày nhu
cầu dương thì tỷ lệ điều kiện này là null. Ngày đóng cửa phải có nhu
cầu 0 và không đặt mới; vẫn nhận hàng và chịu phí lưu kho.

Ví dụ một ngày thiếu trên năm ngày mở cửa cho tỷ lệ ngày thiếu 20%.
Nếu chỉ bán mất một đơn vị trong tổng nhu cầu 19, mức đáp ứng theo
lượng lại là `18/19`, khoảng 94,74%; không lấy `1 - 20% = 80%` thay cho
unit fill rate.

### Kiểm tra nhật ký trước khi tính

Hàm kiểm tra đủ cột simulator, lượng nguyên không âm, duy nhất và liền
mạch theo ngày; chỉ một chuỗi. Nếu có ngày thực tế thì phải nối tiếp.
Nếu không có `is_closed`, người gọi đang cung cấp nhật ký coi tất cả
ngày là mở cửa; bộ nối dữ liệu M5 phải bổ sung cờ lịch chính xác.

Kiểm tra bảo toàn gồm hàng có sẵn, đáp ứng/bán mất, tồn chuyển ngày,
hàng đang về và vị thế sau đặt. Nhờ vậy không tính chi phí từ một CSV
bị thiếu dòng hoặc bị sửa mất cân bằng mà không báo lỗi. Sắp theo ngày
trên bản sao; không sửa bảng gốc. Chấm lại nhật ký đã thêm cột chi phí
sẽ tính lại các cột đó, không cộng chồng chi phí.

### Ví dụ tính tay và kết quả M5 đã có

Ví dụ **giả lập** dùng lại s = 6, S = 12, nhu cầu `[3,4,2,7,3]`, tồn
đầu 7, L = 2. Giá trị 10 USD/đơn vị cũng tự đặt. Cấu hình mặc định là
20%/năm, 365 ngày, phí đặt chưa đưa vào.

Tồn cuối `[4,0,6,0,3]` có tổng 13 đơn vị-ngày. Một đơn vị-ngày nghĩa
là giữ một đơn vị hàng trong một ngày theo quy ước đo tồn. Hệ số ngày
là `10 * 0,20 / 365 = 2/365` USD, nên chi phí bằng `26/365` USD.

```text
Demand=19, fulfilled=18, lost sales=1
Unit fill rate=0.947368421053; target=95.00%; target met=False
Stockout days=1/5 open days; stockout day rate=0.200000000000
Closing-stock unit-days=13; orders=3
Holding cost=0.071232876712 USD; ordering cost=0; total cost=0.071232876712 USD
Ending stock=3; ending on order=6
```

Test có thêm **ví dụ phí giả định 0,50 USD/lần đặt**: ba lần đặt tốn
1,50 USD, tổng bằng `1,50 + 26/365`, khoảng 1,571232876712 USD. Giá trị
0,50 này chỉ dùng tính tay trong test, không phải cấu hình cơ sở đã chọn.

Chế độ `--m5-demo` đọc lại nhật ký tuần 5 do người thực hiện đã xác nhận,
không học lại mô hình hoặc chạy lại chính sách. Chuỗi demo có giá tại
d_1605 là 2,68 USD, giữ cố định cho d_1606–d_1633. Chi phí là kết quả
theo giả định giá bán đại diện giá trị hàng và tỷ lệ 20%/năm:

```text
Demand=19, fulfilled=19, lost sales=0
Unit fill rate=1.000000000000; target=95.00%; target met=True
Stockout days=0/28 open days; stockout day rate=0.000000000000
Closing-stock unit-days=59; orders=14
Holding cost=0.086641095890 USD; ordering cost=0; total cost=0.086641095890 USD
Ending stock=1; ending on order=3
```

Chi phí nhỏ vì đây là phí lưu kho của một sản phẩm trong 28 ngày với
tồn ít và hệ số quy đổi từ tỷ lệ năm. Đây không phải tổng chi phí cửa
hàng hoặc bằng chứng ba cách đặt đã được so sánh công bằng. Demo tuần
5 có mức đặt tới riêng; chỉ dùng nhật ký đó để kiểm tra hàm đo.

### Lệnh chạy, lưu kết quả và điểm dừng

Tại gốc repo, với `.venv` đã kích hoạt:

```powershell
python -m src.simulation.metrics
python -m src.simulation.metrics --m5-demo
python -m pytest tests/test_inventory_metrics.py -q
python -m pytest
```

Mỗi lần chạy ghi một thư mục mới dưới `reports/simulation/week6_metrics/`,
có `daily_costs.csv` và `metrics.json`. JSON ghi nguồn, đơn vị, phạm vi
chi phí, các tham số hiệu lực, mẫu số, kết quả và trạng thái đạt mục tiêu.
`load_service_config` đọc mục tiêu/lưới từ cấu hình mục 2; mục 7 có thể
dùng cùng hàm đo cho từng mục tiêu, không phải sửa lại công thức.

[41 tests mới](../tests/test_inventory_metrics.py) đạt cục bộ: tính tay,
phí đặt khác 0, phí của đơn về sau cuối kỳ, ngày đóng cửa, mẫu số ngày,
nhu cầu bằng 0, ngưỡng 95%, cấu hình sai, CSV mất cân bằng và xuất JSON
với tỷ lệ không xác định. Toàn repo đạt `345 passed, 2 warnings in 49.91s`;
Ruff đạt. Hai cảnh báo vẫn là MLflow và quyền cache pytest của sandbox.

Người thực hiện đã gửi output khớp hai ví dụ, `41 passed in 0.28s` và
`345 passed, 1 warning in 24.12s`. Thư mục người thực hiện là
`bacac25fc85340c895b8cd99bc5ba3b3` (giả lập) và
`2c098df8c96844829c2a3d3692196ef6` (M5). CSV và JSON đều khớp tham chiếu.
Mục 6 đã hoàn tất phần hàm đo; mục 7 chốt lưới ứng viên, trạng thái đầu
và thực hiện hiệu chỉnh validation. Chưa dùng số demo làm tham số tốt
nhất cho toàn tập con.

Mục 6 đã commit `25db9c7`, `Add inventory cost and service metrics with
explicit cost scope`.

## Mục 7 — Hiệu chỉnh trên nhiều sản phẩm

Giao thức, lưới ứng viên, trạng thái đầu chung, cơ chế cache, kết quả
cục bộ và lệnh chạy được ghi riêng ở
[week6_calibration.md](week6_calibration.md) để dễ đọc.

Đã chạy cả 297 chuỗi trên 168 ngày validation, không chấm test. Có
32.076 lượt cấu hình–chuỗi. Số chuỗi có cấu hình đạt ít nhất 95% trong
lưới là 270/279/291 theo cách cố định/lịch sử/phân vị; sáu chuỗi không
có nhu cầu được giữ trạng thái riêng. 858 đường đi được lưu đã chạy
lại và khớp simulator gốc. Toàn repo đạt 360 tests.

Đây là bước chọn cấu hình thật bằng chi phí và mức đáp ứng; không coi
tham số demo là đã tốt. Cùng đạt ngưỡng chưa bảo đảm mức thực tế bằng
nhau, và chi phí sơ bộ của cách phân vị trên nhóm cùng khả thi chưa
thấp hơn hai cách còn lại. Output người thực hiện đã khớp và mục 7 đã
commit `8e55529`, `Calibrate inventory policies on validation with replay
verification`.

## Mục 8 — Quan hệ giữa ràng buộc đáp ứng và chi phí

Code [service_sanity.py](../src/simulation/service_sanity.py) dùng lại
**cùng 32.076 kết quả ứng viên** của mục 7, chọn cấu hình rẻ nhất cho
từng chuỗi/cách ở 90%, 95%, 98%. Không học lại, không đổi trạng thái đầu,
giá, chi phí, nhu cầu hay lưới; không dùng test.

Khi nâng yêu cầu từ 90% lên 95%, mọi cấu hình đủ điều kiện mới cũng đã
đủ điều kiện cũ, nhưng một số cấu hình cũ bị loại. Vì ít lựa chọn hơn,
chi phí nhỏ nhất không thể thấp hơn. Nhìn ngược lại, **hạ yêu cầu thì chi
phí nhỏ nhất giảm hoặc giữ nguyên**. Bước mục tiêu rời rạc có thể chọn lại
cùng cấu hình hoặc cấu hình khác cùng chi phí; không đòi giảm nghiêm ngặt.
Đây là kiểm tra tính hợp lý của chọn cấu hình trong lưới, không phải
khẳng định tồn kho của mọi cấu hình tùy ý đều biến đổi theo mục tiêu.

Đọc đúng các trường hợp:

- Cả hai mục tiêu có ứng viên đạt: kiểm tra chi phí thấp nhất ở mục
  tiêu thấp không vượt mục tiêu cao, so bằng số chưa làm tròn.
- Mục tiêu cao không còn ứng viên đạt: giữ `no_feasible_candidate`;
  không thay chi phí thiếu bằng 0 và không đưa vào bất đẳng thức chi phí.
- Không có nhu cầu: giữ `no_demand`, mức đáp ứng và trạng thái đạt là
  null. Vẫn lưu chi phí ứng viên rẻ nhất để truy vết, nhưng không xem là
  một ca kiểm tra quan hệ chi phí–đáp ứng.
- Mỗi lựa chọn được đối chiếu độc lập với phép tìm min và quy tắc phá
  hòa, số ứng viên khả thi phải đúng. Lựa chọn tại 95% phải khớp toàn bộ
  bảng đã xác nhận ở mục 7, không chỉ cùng chi phí trung bình.

Nguồn được ghim vào run người thực hiện `6be854e71682474087dd3a4cb24f825b`.
Kiểm tra đầy đủ khóa, lưới, đủ mọi chuỗi cho mỗi cấu hình, nhất quán nhu
cầu/trạng thái đầu/giá, tỷ lệ chưa làm tròn và công thức chi phí nguồn;
ghi SHA-256 các file nguồn để truy vết. Không tự lấy run mới nhất.

Chạy từ thư mục repo với `.venv` đang kích hoạt:

```powershell
python -m src.simulation.service_sanity
python -m pytest tests/test_service_sanity.py -q
python -m pytest
```

Có thể chỉ rõ cùng nguồn bằng `--source-run 6be854e71682474087dd3a4cb24f825b`.
Mỗi lần tạo thư mục mới trong `reports/simulation/week6_service_sanity/`,
gồm `selected_by_target.csv` (2.673 dòng), `adjacent_target_checks.csv`
(1.782 dòng), `feasibility_counts.csv` và `run_info.json`. MLflow ghi run
mới cùng mã nguồn mục 7, checksum, code, cấu hình và cờ test chưa chạy.
Không chạy lại simulator ở mục này; các đường đi được chọn ở 95% đã
đối chiếu ở mục 7, phép tính theo lô của mọi ứng viên đã được kiểm thử.

Kết quả cục bộ run `ed746ccca8654e1abd7990837ed99f64` FINISHED:

- 1.782 cặp mục tiêu liền kề = 297 chuỗi × 3 cách × 2 khoảng mục tiêu.
- 1.669 cặp có ứng viên đạt cả hai phía: 1.445 tăng chi phí khi nâng
  mục tiêu, 224 giữ nguyên, **0 vi phạm**.
- 18 cặp mất tính khả thi khi nâng mục tiêu; 59 cặp chưa có ứng viên
  đạt ở cả hai phía; 36 cặp không có nhu cầu. Các nhóm này không tính
  là bất đẳng thức chi phí đã kiểm chứng.
- Số chuỗi có ứng viên đạt ở 90% / 95% / 98%: cố định 272 / 270 / 265;
  lịch sử 284 / 279 / 274; phân vị 291 / 291 / 290. Mỗi cách luôn giữ
  sáu chuỗi không nhu cầu. Không tự mở rộng lưới để xóa ca không đạt.
- Bảng 95% khớp nguyên bảng nguồn. Kiểm tra độc lập các CSV đã lưu đạt.

20 tests mới gồm đường chi phí tăng, giữ nguyên, mất khả thi, không nhu
cầu; cố tình chọn cấu hình sai/tạo chi phí giảm để bảo đảm audit bắt được;
kiểm tra tỷ lệ hiển thị 95,00% nhưng chưa đủ 95%, nguồn thiếu dòng hoặc
đổi chi phí, quy tắc phá hòa và vòng lưu/đọc CSV. Ruff đạt. Toàn repo
`380 passed, 2 warnings in 34.50s`; hai cảnh báo là deprecation MLflow
và quyền ghi cache pytest trong sandbox, như các mục trước.

Người thực hiện gửi run `5802ea6a56ff4eecbd0e2cae9226889b` FINISHED,
mọi bảng và metadata khớp tham chiếu (chỉ khác mã run). Kiểm thử:
`20 passed in 3.78s`, `380 passed, 1 warning in 28.00s`. Mục 8 đã
xác nhận, chuyển mục 9. Kết quả này chỉ là validation trong cùng lưới,
cùng giả định lưu kho 20%/năm,
L = 3 ngày, định giá bằng giá bán tại d_1605 và chưa tính phí đặt. Nó
không xác nhận so sánh ở mức đáp ứng **thực tế bằng nhau**, không thay
phần đánh giá test hoặc độ nhạy chi phí/thời gian chờ của các tuần sau.

Mục 8 đã commit `04390f1`, `Audit inventory costs across service targets
on a fixed validation grid`.

## Mục 9 — Bảng chi phí sơ bộ và bàn giao tuần 6

[Báo cáo tuần 6](../reports/week6_inventory_costs.md) tập hợp kết quả,
giới hạn và các file có thể đưa vào báo cáo đồ án. Code tái tạo là
[report_costs.py](../src/simulation/report_costs.py). Không huấn luyện,
mô phỏng hoặc chấm test mới ở bước tổng hợp này.

Nguồn ghim vào hai run đã xác nhận: calibration mục 7
`6be854e71682474087dd3a4cb24f825b`, sanity mục 8
`5802ea6a56ff4eecbd0e2cae9226889b`. Kiểm tra checksum nguồn, chọn min
độc lập và bảng 95% trước khi xuất. Không tự chọn run mới nhất.

Quy tắc tổng hợp:

- Bảng chính: cùng 270 chuỗi có cấu hình đạt ở cả ba cách tại 95%.
  Tính chi phí cả 168 ngày rồi trung bình đều qua chuỗi; không so trung
  bình trên nhóm thành công riêng của từng cách.
- Bảng theo mục tiêu: cùng 263 chuỗi có cấu hình đạt ở cả ba cách và
  cả ba mục tiêu. Giữ nguyên nhóm để thay đổi thành phần mẫu không làm
  sai xu hướng trung bình. Nhóm này khác nhóm 270 chuỗi của bảng chính.
- Giữ đủ 891 dòng trạng thái tại 95%, kể cả không đạt/không nhu cầu;
  gắn cờ nhóm chung. Bảng bao phủ có đủ 297 chuỗi cho mỗi cách/mục tiêu.
- Báo cả trung bình đều unit fill rate và tỷ lệ gộp theo lượng. Tỷ lệ
  gộp là tổng fulfilled/tổng demand, nên chuỗi bán nhiều có trọng số cao
  hơn; không nhầm hai phép tổng hợp này.
- So ghép cặp từng chuỗi, ghi chênh chi phí và chênh đáp ứng thực tế.
  Chênh tỷ lệ chi phí = (phân vị - đối chiếu)/đối chiếu; mẫu số 0 thì
  null, không xuất vô cực. Số chuỗi phân vị rẻ hơn không thay kết luận
  về tổng/trung bình chi phí. Không làm kiểm định ý nghĩa thống kê.
- Nếu không có nhóm chung, chi phí/đáp ứng so sánh là null, không gán 0
  và không vẽ biểu đồ nhóm rỗng. CSV giữ số chưa làm tròn.

Chạy để xác nhận mục 9:

```powershell
python -m src.simulation.report_costs
python -m pytest tests/test_inventory_cost_report.py -q
python -m pytest
```

Mỗi lần tạo một run dưới `reports/simulation/week6_cost_report/`, có:

- `costs_primary.csv`: ba dòng chi phí và đáp ứng trên nhóm chung ở 95%.
- `coverage_by_target.csv`: chín dòng số chuỗi đạt/chưa đạt/không nhu cầu.
- `costs_by_target_fixed_cohort.csv`: chín dòng trên nhóm 263 chuỗi cố định.
- `selected_policies_primary.csv`: 891 dòng cấu hình/trạng thái và cờ nhóm.
- `paired_costs_primary.csv`: 540 dòng so phân vị với từng cách đối chiếu.
- `primary_costs_and_service.png/.svg`, `cost_by_service_target.png/.svg`:
  hình có đơn vị, thời gian, số chuỗi, nguồn và giả định; dùng trong báo cáo.
- `report.html`: bảng dễ đọc, hình, diễn giải và giới hạn, mở bằng trình duyệt.
- `run_info.json`: nguồn/checksum, giả định gốc, số dòng và kết quả; MLflow
  lưu cùng artifact và code tái tạo.

Run tham chiếu hiện tại `27b210e26fd24127955650a2965fac60` FINISHED.
Chi phí trung bình / chuỗi / 168 ngày: cố định 2,374788 USD, lịch sử
2,448050 USD, phân vị 2,600599 USD. Đáp ứng trung bình đều tương ứng
96,769873% / 96,521918% / 96,633852%. Phân vị cao hơn lịch sử 6,23% và
cố định 9,51% về tổng chi phí trên cùng nhóm. Chưa cho thấy ưu thế chi
phí phân vị trong thiết lập này; chưa được kết luận ở cùng mức thực tế.

17 tests mới đạt; toàn repo `397 passed, 2 warnings in 29.33s`, Ruff đạt.
Các tổng lượng, chi phí, trung bình đáp ứng, tỷ lệ gộp và tồn trung bình
của bảng chính đã đối chiếu độc lập với 136.080 dòng nhật ký gốc
(270 × 3 × 168). PNG đã kiểm tra bằng mắt, nhãn tiếng Việt và bố cục rõ.

Người thực hiện gửi run `158ddb0fe0bf4fe4b95afde4552c232a` FINISHED:
năm bảng CSV, HTML, hai PNG và metadata khớp tham chiếu (chỉ khác mã run).
Kiểm thử người thực hiện: `17 passed in 6.26s`, toàn repo
`397 passed, 1 warning in 31.05s`; cảnh báo deprecation MLflow đã biết.
Đã xác nhận mục 9, **tuần 6 hoàn tất ngày 18/11/2026**.

Các phần chưa thuộc kết luận tuần 6: mức đáp ứng thực tế gần nhau và đánh giá test
tồn kho (tuần 8), độ nhạy chi phí/thời gian chờ (tuần 9). PyTorch tuần 7
vẫn tùy chọn, không cần sửa kết quả tuần 6 để phương pháp mới thắng.
