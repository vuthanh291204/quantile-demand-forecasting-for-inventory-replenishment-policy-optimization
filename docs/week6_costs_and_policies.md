# Tuần 6 — Chi phí và các cách đặt hàng

Nguồn thứ tự công việc: phần tuần 6 của `do_an_3_tien_do.md` do người
thực hiện cung cấp ngày 17/11/2026. Tuần 5 đã hoàn tất; lần kiểm tra trước
khi bắt đầu tuần 6 đạt 190 tests. Chưa có kết luận so sánh chi phí.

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
- [ ] 4. Cách 2: (s,S), tồn kho an toàn từ thống kê lịch sử.
- [ ] 5. Cách 3: đặt hàng dựa trên dự báo theo khoảng.
- [ ] 6. Hàm tính tổng chi phí, chi phí lưu kho, tỷ lệ hết hàng và mức đáp ứng.
- [ ] 7. Chạy trên nhiều sản phẩm.
- [ ] 8. Kiểm tra quan hệ giữa mức đáp ứng và chi phí.
- [ ] 9. Lưu bảng chi phí sơ bộ.

Lưu ý khi đến mục 8: hạ **ràng buộc mức đáp ứng** mở rộng tập lựa chọn,
nên chi phí tối ưu trên cùng tập ứng viên có thể giảm hoặc giữ nguyên.
Một lần mô phỏng bất kỳ không bảo đảm chi phí giảm nghiêm ngặt. Sẽ kiểm
tra theo cách chọn chính sách thực tế, không sửa số liệu để ép xu hướng.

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
