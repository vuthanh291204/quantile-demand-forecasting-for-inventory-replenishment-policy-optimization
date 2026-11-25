# Kết quả và phân tích độ nhạy — Tuần 9

**Đồ án 3:** Dự báo nhu cầu theo khoảng và tối ưu cách đặt hàng tồn
kho trên dữ liệu bán lẻ M5. **Ngày tổng hợp: 25/11/2026.**

Trên validation, cách đặt hàng dùng phân vị tổng **chưa có ưu thế
chi phí đồng nhất so với thống kê lịch sử**. Ở cơ sở, phân vị tốn
hơn **5,47%** khi hai cách đáp ứng đúng cùng lượng trong từng chuỗi.
Khi phí đặt bằng 0, kết quả tổng nhóm vẫn đắt hơn lịch sử trong cả
27 kịch bản. Khi thêm phí đặt giả định, phân vị có thể rẻ hơn ở một
số điều kiện: với mức 1 USD/lần, rẻ hơn trong **17/27** kịch bản,
đắt hơn trong **10/27**. Vì vậy hiệu quả phụ thuộc giả định vận hành,
lưới ứng viên và cách ghép mức đáp ứng đang dùng.

Đây là đối chiếu hậu kiểm trên validation đã dùng phát triển, chưa
là hiệu quả test tồn kho độc lập hoặc tiền tiết kiệm trong kho thật.
Mọi tỷ lệ lưu kho, thời gian chờ và phí đặt dưới đây là **giả định
tự chọn**, không phải số đo chi phí của Walmart hay chuẩn ngành.

## 1. Dữ liệu, chính sách và điều kiện so sánh

Dùng 297 chuỗi sản phẩm–cửa hàng thuộc FOODS tại CA_3, TX_2, WI_1,
mỗi cửa hàng 99 chuỗi. Train kết thúc d_1605; validation gồm 168 ngày
d_1606–d_1773. Doanh số M5 được coi là nhu cầu. Mô phỏng giả định
quan sát đủ nhu cầu, kể cả phần không đáp ứng được khi thiếu hàng.

Ba cách đặt hàng cùng dùng nhu cầu, tồn đầu và hàng đang về ban đầu
như nhau trong từng chuỗi và thời gian chờ:

- **Cố định r/Q:** vị thế kho không vượt r thì đặt lô Q cố định.
  Cả r và Q lấy từ train và giữ nguyên trong kỳ. Vị thế kho là hàng
  sẵn có cộng hàng đang về.
- **Lịch sử s/S:** dùng thống kê nhu cầu đã quan sát để tính ngưỡng;
  cập nhật theo cửa sổ lịch sử mỗi ngày. Khi vị thế không vượt s
  thì đặt bù lên S.
- **Phân vị tổng s/S:** LightGBM dự báo phân vị của tổng nhu cầu
  trong L ngày và L cộng số ngày bù hàng để tính s, S. Không cộng
  phân vị dự báo từng ngày thành phân vị của tổng.

Mỗi cách giữ 36 ứng viên đã khai báo. Phân vị tổng dùng q50/q90/q95,
hệ số 0,5/1/1,5/2 và bù 1/3/7 ngày. LightGBM dùng 500 cây, seed 29,
học lại mỗi 28 ngày; mỗi quyết định chỉ dùng thông tin có tới mốc.
Nhân hệ số hoặc chọn q95 không tự bảo đảm mức đáp ứng 95%.
Cố định và lịch sử cùng khảo sát cửa sổ 28/56/112 ngày, hệ số an
toàn 0/1/2/4 và bù 1/3/7 ngày; cấu hình chi tiết giữ ở giao thức nguồn.

Hàng đặt cuối ngày t về đầu t+L, giao đủ và đúng lịch. Không đáp ứng
được thì ghi mất bán, không dồn sang ngày sau. Tồn kho chạy liên tục
qua 168 ngày; tồn đầu tính từ train56 theo cùng công thức phụ thuộc
L, hàng đang về đầu kỳ bằng 0. **Giá trị tồn đầu thay đổi khi L đổi.**

Mức đáp ứng theo lượng = tổng lượng đáp ứng / tổng nhu cầu. Phần
chính chỉ so các cấu hình có **đúng cùng lượng đáp ứng trong từng
chuỗi** giữa cả ba cách và đạt ít nhất mục tiêu. Quy tắc lấy mức
đáp ứng chung thấp nhất đạt mục tiêu, rồi chọn chi phí thấp nhất
trong mức/cửa sổ đó; không nội suy. Đây chưa phải cực tiểu chi phí
trên mọi mức đáp ứng chung có thể đạt hoặc mọi chính sách tồn kho.
Việc chọn/ghép trên cả validation là hậu kiểm; các quyết định ngày
của từng ứng viên vẫn tuân thủ thông tin tại thời điểm đặt.

## 2. Lưới giả định và phạm vi chi phí

| Tham số giả định | Các mức khảo sát |
|---|---|
| Tỷ lệ lưu kho mỗi năm | 10%, 20%, 30% |
| Thời gian chờ L, ngày lịch | 3, 7, 14 |
| Mục tiêu đáp ứng theo lượng | 90%, 95%, 98% |
| Phí mỗi lần đặt dương, USD/SKU–cửa hàng | 0; 0,10; 1 |

Có **81 kịch bản** là tích đầy đủ bốn tham số. Ghép đúng là phần
chính; ghép dung sai tối đa 0,5 điểm phần trăm là phần bổ sung, tạo
162 lượt ghép. Mỗi kịch bản được chấm và chọn lại từ toàn bộ ứng
viên, không chỉ tính lại tiền trên cấu hình được chọn ở cơ sở.

Chi phí cả kỳ được tính bằng:

```text
C = H * p * a / 365 + N * K
```

H là tổng tồn cuối ngày, đơn vị “hàng × ngày”; p là giá bán M5 tại
d_1605 dùng làm giá trị hàng đại diện; a là tỷ lệ lưu kho năm; N là
số ngày có đặt dương; K là phí mỗi lần. Giữ một đơn vị hàng thêm một
ngày làm tăng H một đơn vị. Phí đặt tính riêng từng SKU–cửa hàng,
chưa gộp đơn nhà cung cấp nhiều SKU. Không tính giá mua, lợi nhuận,
phạt thiếu, lưu kho hàng đang về hoặc thanh lý cuối kỳ.

## 3. Kết quả cơ sở được tái tạo

Cơ sở: **L=3, lưu kho 20%/năm, phí đặt 0, mục tiêu 95%**. Ghép
đúng được **264/297 chuỗi**. Ba cách cùng đáp ứng 106.414/107.489
đơn vị trên nhóm này. Tỷ lệ gộp theo lượng là **98,999898%**;
trung bình đều tỷ lệ của từng chuỗi là **97,783363%**. Hai phép
tổng hợp khác trọng số, không phải hai định nghĩa mâu thuẫn.

| Cách đặt hàng | Chi phí trung bình, USD/chuỗi/168 ngày | Tổng chi phí 264 chuỗi, USD |
|---|---:|---:|
| Cố định | 3,363218 | 887,889507 |
| Lịch sử | 3,498021 | 923,477595 |
| Phân vị tổng | 3,689457 | 974,016778 |

Phân vị cao hơn lịch sử **50,539184 USD**, tương đương **5,472703%**
theo tổng nhóm; cao hơn cố định **9,700224%**. So với lịch sử, phân
vị rẻ hơn ở **124** chuỗi, bằng ở **3**, đắt hơn ở **137**. Tổng tiền
chịu ảnh hưởng quy mô/giá trị hàng của chuỗi; số chuỗi thắng không
được dùng thay tỷ lệ giảm tổng chi phí.

Giữ đủ 33 chuỗi ngoài nhóm so: 21 chuỗi chưa đủ cả ba cách đạt mục
tiêu trong lưới, 6 chuỗi chưa ghép được mức đáp ứng chung, 6 chuỗi
không có nhu cầu. Không gán chi phí so sánh bằng 0 cho các chuỗi này.
Các số cơ sở khớp kết quả tuần 8 đã lưu.

## 4. Kết quả khi thay đổi giả định

Tỷ lệ chênh trong phần này là `(C_phân_vị − C_baseline) / C_baseline`;
dương là phân vị tốn hơn. Bảng tổng quan dùng nhóm ghép riêng trong
từng kịch bản. Các đường cong dùng **giao định danh chuỗi qua các
giá trị đang so** trước tính trung bình. Cùng nhóm chuỗi chưa bảo
đảm service thực tế giống nhau giữa các giá trị tham số.

### 4.1. Đổi tỷ lệ lưu kho khi phí đặt bằng 0

Giữ L=3 và mục tiêu 95%, trên cùng 264 chuỗi, chi phí trung bình
phân vị là **1,844729 / 3,689457 / 5,534186 USD/chuỗi/168 ngày**
ứng với lưu kho 10%/20%/30%. Phần chênh so lịch sử đều **5,472703%**;
service vẫn là 97,783363% trung bình đều.

Khi K=0, nhân a với một số dương chỉ nhân chi phí mọi ứng viên với
cùng hệ số. Vì vậy phép đổi tỷ lệ chung này không làm thay thứ hạng
chi phí về mặt toán học. Cả **27 kiểm tra tái tỷ lệ** của batch đạt;
đây là kiểm tra nhất quán công thức, chưa là thử thách độc lập đủ
mạnh cho kết luận hiệu quả. Với K dương, hai thành phần chi phí có
thể đánh đổi nên thay a có thể làm đổi lựa chọn/thứ hạng.

[Hình chi phí theo tỷ lệ lưu kho](simulation/week9_sensitivity_plots/f238d1c7d22a4a5594b750916e954935/cost_by_holding_rate.png).

### 4.2. Phí đặt làm thay đổi đánh đổi giữ hàng và số lần đặt

Mỗi mức phí có 27 kịch bản của ba tỷ lệ lưu kho × ba L × ba mục tiêu:

| Phí đặt, USD/lần | Phân vị rẻ hơn lịch sử | Đắt hơn lịch sử | Rẻ hơn cố định | Đắt hơn cố định |
|---|---:|---:|---:|---:|
| 0 | 0 | 27 | 0 | 27 |
| 0,10 | 5 | 22 | 16 | 11 |
| 1 | 17 | 10 | 27 | 0 |

Không có kịch bản hòa tổng chi phí trong bảng. Trên toàn lưới,
phân vị rẻ hơn lịch sử ở **22/81**, đắt hơn ở **59/81**; so cố định
là **43/81** rẻ hơn và **38/81** đắt hơn. Đây là số ô của lưới tự
chọn, **không phải xác suất thắng ngoài thực tế**. Các kịch bản lặp
lại cùng dữ liệu; ba mức lưu kho khi phí 0 còn có tính chất tái tỷ lệ.

Riêng L=3, lưu kho 20%, mục tiêu 95%, giữ cùng **264 chuỗi** và cùng
service 97,783363% trung bình đều, chi phí USD/chuỗi/168 ngày là:

| Phí đặt, USD/lần | Cố định | Lịch sử | Phân vị tổng | Chênh phân vị/lịch sử |
|---|---:|---:|---:|---:|
| 0 | 3,363218 | 3,498021 | 3,689457 | +5,472703% |
| 0,10 | 7,308832 | 6,723990 | 7,091801 | +5,470127% |
| 1 | 39,628973 | 30,882632 | 33,870382 | +9,674535% |

Phí đặt cao tạo lợi thế cho phân vị trong nhiều ô so với cố định,
nhưng trong lát cắt trên lịch sử vẫn rẻ hơn phân vị. Không thể suy
“phí đặt cao thì luôn chọn phân vị”. Toàn 81 ô, chênh so lịch sử trải
từ **−15,085517%** (L=14, lưu kho 10%, phí 1, mục tiêu 98%, 239 chuỗi)
đến **+10,578366%** (L=3, lưu kho 20%, phí 1, mục tiêu 90%, 266 chuỗi).
Hai cực là hai điều kiện/nhóm khác nhau, không đo tác động riêng của L.

[Hình chi phí theo phí đặt](simulation/week9_sensitivity_plots/f238d1c7d22a4a5594b750916e954935/cost_by_order_fee.png)
và [bản đồ đủ 81 ô](simulation/week9_sensitivity_plots/f238d1c7d22a4a5594b750916e954935/cost_gap_all_scenarios.png).

### 4.3. Thời gian chờ dài đi kèm tồn và mức đáp ứng khác

Giữ lưu kho 20%, phí đặt 0, mục tiêu 95%. Giao nhóm qua L=3/7/14
có **242 chuỗi**. Chi phí dưới đây đều USD/chuỗi/168 ngày; service
là trung bình đều, giống nhau giữa ba cách trong từng dòng:

| L, ngày | Cố định | Lịch sử | Phân vị tổng | Service thực tế |
|---|---:|---:|---:|---:|
| 3 | 3,360109 | 3,467447 | 3,649716 | 97,740240% |
| 7 | 4,733622 | 5,485201 | 5,592294 | 98,211749% |
| 14 | 6,707781 | 8,224579 | 8,743087 | 98,414793% |

Trong lát cắt này, chi phí và service quan sát cùng tăng khi L tăng;
phân vị vẫn đắt hơn lịch sử. Tuy nhiên tồn đầu cũng tăng theo công
thức chuẩn bị hàng phụ thuộc L, ứng viên được chọn lại và service
thực tế thay đổi. Do đó bảng so các kịch bản vận hành, chưa tách riêng
tác động thuần của thời gian chờ. Không so dòng L=3 ở đây với bảng cơ
sở 264 chuỗi để suy tác động tham số, vì nhóm chuỗi khác nhau.

[Chi phí theo L](simulation/week9_sensitivity_plots/f238d1c7d22a4a5594b750916e954935/cost_by_lead_time.png)
và [service đi kèm](simulation/week9_sensitivity_plots/f238d1c7d22a4a5594b750916e954935/service_by_lead_time.png).

### 4.4. Mục tiêu cao làm thay đổi cấu hình và phạm vi so được

Giữ L=3, lưu kho 20%, phí đặt 0. Giao nhóm qua ba mục tiêu có **259
chuỗi**. Đơn vị chi phí như trên; service thực tế giống nhau giữa
ba cách trong từng dòng:

| Mục tiêu | Cố định | Lịch sử | Phân vị tổng | Service thực tế |
|---|---:|---:|---:|---:|
| 90% | 3,199663 | 3,313742 | 3,509262 | 96,105220% |
| 95% | 3,368106 | 3,499821 | 3,686281 | 97,818087% |
| 98% | 3,541709 | 3,706889 | 3,963490 | 99,193908% |

Service có thể vượt mục tiêu đáng kể do lưới hữu hạn và yêu cầu ghép
chung. Trong lát cắt này chi phí tăng theo mục tiêu; quy tắc ghép
tại cận service chung không bảo đảm mọi đường cong khác đều đơn
điệu. Không được thay bằng khẳng định đã tìm cực tiểu toàn cục.

[Chi phí theo mục tiêu](simulation/week9_sensitivity_plots/f238d1c7d22a4a5594b750916e954935/cost_by_service_target.png)
và [service đi kèm](simulation/week9_sensitivity_plots/f238d1c7d22a4a5594b750916e954935/service_by_service_target.png).

## 5. Độ bao phủ và kiểm tra dung sai ghép

Số trạng thái theo L/mục tiêu không đổi qua các mức chi phí trong
lưới. Bảng giữ đủ **297 chuỗi** ở mỗi dòng; cột cuối thuộc phân tích
bổ sung, không cộng với các cột trạng thái của phần ghép đúng:

| L | Mục tiêu | Ghép đúng | Chưa đủ ba cách đạt | Chưa cùng service | Không nhu cầu | Ghép dung sai 0,5 điểm % |
|---|---|---:|---:|---:|---:|---:|
| 3 | 90% | 266 | 19 | 6 | 6 | 272 |
| 3 | 95% | 264 | 21 | 6 | 6 | 269 |
| 3 | 98% | 259 | 28 | 4 | 6 | 260 |
| 7 | 90% | 263 | 19 | 9 | 6 | 267 |
| 7 | 95% | 258 | 26 | 7 | 6 | 262 |
| 7 | 98% | 250 | 33 | 8 | 6 | 254 |
| 14 | 90% | 252 | 23 | 16 | 6 | 260 |
| 14 | 95% | 246 | 32 | 13 | 6 | 254 |
| 14 | 98% | 239 | 47 | 5 | 6 | 241 |

“Chưa đủ ba cách đạt” nghĩa ít nhất một cách không có ứng viên đạt
trong lưới, chưa chứng minh SKU đó không thể phục vụ được. Sáu chuỗi
không có nhu cầu có service không xác định. Giữ các trường hợp này
để tránh kết luận chi phí chỉ trên các chuỗi dễ so rồi áp cho tất cả.

Với dung sai bổ sung, phân vị rẻ hơn lịch sử ở **17/81** kịch bản,
đắt hơn ở **64/81**; so cố định là **45/81** và **36/81**. Cơ sở ghép
được 269 chuỗi, phân vị cao hơn lịch sử **4,137645%**. Nới dung sai
làm đổi nhóm, cấu hình được chọn và service giữa các cách; các số
này không đo tác động riêng của dung sai trên một phép so giữ nguyên
mọi yếu tố. Giữ ghép đúng làm kết quả chính; kết luận từng ô có thể
đổi khi thay giao thức ghép.

[Hình độ bao phủ và dung sai](simulation/week9_sensitivity_plots/f238d1c7d22a4a5594b750916e954935/coverage_and_tolerance.png).

## 6. Vì sao có những ca phân vị tốn hơn?

Phân rã chi phí từng cặp theo `ΔC = ΔH*p*a/365 + ΔN*K` được đối
chiếu với tồn/số lần đặt của nhật ký đã lưu. Có **83.448 cặp** qua
hai dung sai, khớp **324 dòng tổng hợp** kịch bản–dung sai–baseline.
Sáu ca minh họa được chọn hậu kiểm theo chênh USD tuyệt đối lớn nhất
trong hướng/kịch bản đã khai báo, không là mẫu đại diện.

Ở cơ sở, `FOODS_3_090_CA_3_evaluation` đáp ứng đủ 19.783 đơn vị ở
cả phân vị và lịch sử. Tồn trung bình lần lượt **681 / 405,179** đơn
vị, khiến phân vị tốn thêm **37,578214 USD**. Vì phí đặt 0 nên toàn
bộ phần tăng là lưu kho. Ứng viên phân vị được chọn dùng q50, hệ số
1,5 và bù 1 ngày; mức tồn chưa tự chứng minh lỗi dự báo.

Ở L=3, lưu kho 20%, phí đặt 1 USD, mục tiêu 95%, ca
`FOODS_2_299_CA_3_evaluation` cùng đáp ứng **623/645** đơn vị. Phân
vị tiết kiệm **1,487123 USD** lưu kho nhưng đặt **103** lần so với
**18** lần của lịch sử: phí đặt thêm **85 USD**, tổng đắt hơn
**83,512877 USD**. Cùng thiếu 22 đơn vị nhưng xảy ra trong 11 ngày
so với 6 ngày; ghép tỷ lệ lượng không bảo đảm cùng số ngày thiếu.

Ngược lại, ở L=14, lưu kho 20%, phí 1, mục tiêu 98%, ca
`FOODS_3_441_CA_3_evaluation` cùng đáp ứng đủ 831 đơn vị nhưng phân
vị giảm cả lưu kho và số lần đặt, tổng thấp hơn **93,0888 USD**.
Chuỗi có 103/168 ngày nhu cầu 0; một ca thắng chưa cho phép khuyến
nghị chung cho mọi sản phẩm ngắt quãng.

Sổ kho cho biết phần chênh đến từ đâu, chưa tách được nguyên nhân
gốc giữa dự báo, hệ số/bù hàng và ràng buộc chọn/ghép. Ngưỡng và
quyết định được kiểm tra theo đúng mốc; tổng nhu cầu về sau chỉ dùng
xem lại trong validation. Phần vượt d_1773 để trống. Ngày hàng về
dự kiến có thể sau d_1773, không có nghĩa đã mô phỏng nhu cầu test.

[Báo cáo đủ sáu ca và hình/nhật ký](simulation/week9_loss_analysis/db79ffdd998e49bf942c19e4bd86c232/report.html).

## 7. Giới hạn khi diễn giải kết quả

- **Dữ liệu và chọn mẫu:** chỉ 297 chuỗi FOODS ở ba cửa hàng bán
  mạnh, có lịch sử dài. Việc chọn tập con dựa toàn giai đoạn đã được
  công bố; chưa là mô phỏng quy trình chọn SKU trước kỳ. Doanh số
  M5 có thể thiếu nhu cầu đã mất lúc hết hàng ngoài thực tế.
- **Giá và vận hành:** p là giá bán đại diện giá trị hàng, không có
  giá vốn thực; a/K/L tự giả định. Giao hàng chắc chắn, mất bán,
  quan sát đủ nhu cầu và không gộp đơn nhà cung cấp đều đơn giản hóa
  nghiệp vụ. Kết luận số tiền phụ thuộc các lựa chọn này.
- **Đầu/cuối kỳ:** chưa có warm-up; tồn đầu thay theo L, không có
  pipeline đầu, không tính lưu kho pipeline hay thanh lý cuối kỳ.
  Tồn và đơn chưa về cuối kỳ có thể ảnh hưởng đánh đổi chi phí.
- **Chọn cấu hình và service:** 36 ứng viên mỗi cách, cận service
  chung nhỏ nhất và ghép hậu kiểm trên validation giới hạn kết luận.
  Nhóm so thay theo L/mục tiêu; cùng định danh qua tham số vẫn có
  service khác. Dung sai không đồng nghĩa bằng nhau tuyệt đối.
- **Độ chắc chắn:** 81 ô không phải 81 mẫu độc lập hoặc phân bố xác
  suất của điều kiện vận hành. Chưa có khoảng tin cậy/kiểm định cho
  chênh chi phí; không gọi chênh nhỏ là lợi ích đã được chứng minh
  có ý nghĩa thống kê. Chưa đo tác động đầy đủ của các giá trị chi
  phí ngoài lưới hoặc nhu cầu ở giai đoạn khác.
- **Đánh giá và sản phẩm:** tuần 9 không dùng nhãn test; đây vẫn
  là validation phát triển. Một số test dự báo ở tuần trước đã được
  xem riêng; test tồn kho chính theo kế hoạch sau đóng băng tuần 10.
  Demo hiện chỉ hỗ trợ L=3, chưa đưa L=7/14 vào giao diện hay có
  quy tắc tự chọn chính sách đã được kiểm chứng trước kỳ.

## 8. Hàm ý cho sản phẩm và bước kiểm chứng tiếp theo

Sản phẩm cần hiển thị riêng chi phí lưu kho, số lần đặt và phí đặt
theo giả định, cùng service thực tế và trạng thái chưa so được.
Các ca phí đặt dương cho thấy cần kiểm tra tần suất đặt, thay vì
chỉ nhìn tồn trung bình. Kết quả lịch sử được giữ làm mốc đối chiếu;
chưa lấy cách rẻ nhất sau khi biết nhu cầu làm khuyến nghị đầu kỳ.

Ở tuần 10, ưu tiên thử có đo lường từng thay đổi ngưỡng/hệ số/bù hàng
và quy tắc chọn hoặc dự phòng trên validation. Đánh giá thêm theo
thời gian, nhóm SKU và nhật ký lỗi để xem quy tắc có dùng được tại
thời điểm quyết định; validation đã xem không trở thành test độc lập.
Giữ kết quả nguồn, đóng băng cấu hình/quy tắc được chọn trước đánh
giá test tồn kho chính và không chọn tiếp tham số bằng kết quả test.

PyTorch tiếp tục là ứng viên cải thiện. GRU ngày của tuần 7 chưa có
phân vị tổng và đánh giá kho tương ứng; cải thiện chỉ số dự báo ngày
chưa đủ để thay backend đặt hàng. Việc tích hợp cần lợi ích đo được,
thời gian học/suy luận và khả năng vận hành phù hợp, đồng thời giữ
ưu tiên hoàn thiện/đóng gói sản phẩm tuần 11.

## 9. Nguồn số liệu và bằng chứng kiểm tra

Các bảng tiền làm tròn sáu chữ số để đọc; so sánh và phân loại dùng
số gốc. Không cộng tiền của các kịch bản thành một chi phí kinh doanh.
[Bảng truy vết số liệu](week9_sensitivity_evidence.json) giữ số chưa
làm tròn, nhóm của các lát cắt và hash nguồn.

- Batch đã xác nhận: [giao thức](simulation/week9_sensitivity/3e40465ccffa4361b773822d313f623e/protocol.json),
  [chi phí](simulation/week9_sensitivity/3e40465ccffa4361b773822d313f623e/cost_summary.csv),
  [so sánh cặp](simulation/week9_sensitivity/3e40465ccffa4361b773822d313f623e/paired_summary.csv),
  [coverage](simulation/week9_sensitivity/3e40465ccffa4361b773822d313f623e/coverage.csv).
- Hình đã xác nhận: [HTML đủ tám hình](simulation/week9_sensitivity_plots/f238d1c7d22a4a5594b750916e954935/report.html),
  [điểm đường cong trên giao nhóm](simulation/week9_sensitivity_plots/f238d1c7d22a4a5594b750916e954935/plot_points.csv),
  [định danh giao nhóm](simulation/week9_sensitivity_plots/f238d1c7d22a4a5594b750916e954935/plot_cohorts.csv).
- Chẩn đoán đã xác nhận: [phân rã chi phí](simulation/week9_loss_analysis/db79ffdd998e49bf942c19e4bd86c232/scenario_decomposition.csv),
  [quy tắc/ca được chọn](simulation/week9_loss_analysis/db79ffdd998e49bf942c19e4bd86c232/case_manifest.csv).

Batch chạy đủ 81 kịch bản, 96.228 đường chuỗi–ứng viên; 9.771
đường được chọn không lặp đã kiểm chứng lại bằng simulator gốc.
Cơ sở tái tạo và 27 kiểm tra nhân tỷ lệ lưu kho đạt. Sinh viên đã
xác nhận output/báo cáo các mục 1–4. Bộ kiểm thử gần nhất sinh viên
chạy là **708 passed**, một cảnh báo SQLAlchemy/MLflow cũ. Kiểm thử
hỗ trợ độ tin cậy triển khai, không thay bằng chứng hiệu quả kinh tế.

Phần tổng hợp này chỉ đọc kết quả đã xác nhận; 137 artifact của ba
nguồn được kiểm tra checksum. Hướng dẫn và phạm vi nghiệm thu ở
[mục 5](../docs/week9_results.md). Báo cáo được chuẩn bị để sinh viên
sử dụng; chưa ghi nhận việc gửi/trình bày hoặc phản hồi giảng viên.
