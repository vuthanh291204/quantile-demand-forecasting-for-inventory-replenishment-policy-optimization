# Giả định và quyết định — Đồ án 3 (cập nhật Tuần 11, hoàn thiện demo)

Định hướng cập nhật ngày 18/11/2026: **ưu tiên sản phẩm hỗ trợ bổ sung
hàng chạy ổn và có hiệu quả được kiểm chứng**. Vai trò PyTorch và ưu tiên
kế hoạch 12 tuần nằm trong [project_objectives.md](project_objectives.md);
đọc file đó trước khi lập kế hoạch phần tiếp theo.

Cách đọc các nhãn trong file này:
- [Đã kiểm chứng]: đã chạy code trên dữ liệu và thấy đúng (ghi rõ ở notebook nào).
- [Giả định]: tự chọn hoặc tự đoán, chưa có nguồn xác nhận.
- [Chưa biết]: chưa có thông tin, cần tìm nguồn hoặc quyết định sau.
- [Chờ xác nhận]: đề xuất tạm, quyết định sau.

---

## 1. Dữ liệu

| Mục | Nội dung | Nhãn |
|---|---|---|
| Nguồn | Cuộc thi "M5 Forecasting - Accuracy" trên Kaggle (dữ liệu bán lẻ của Walmart ở Mỹ). Giấy phép ghi trên trang: "Subject to Competition Rules". Đã đồng ý điều khoản bằng nút "Late Submission". | Đã kiểm chứng (trang Kaggle) |
| Dung lượng | Khoảng 450 MB khi nén, 5 file | Đã kiểm chứng (trang Kaggle) |
| File dùng | `sales_train_evaluation.csv`, `calendar.csv`, `sell_prices.csv` | Quyết định |
| File không dùng | `sample_submission.csv` (chỉ để nộp bài thi); `sales_train_validation.csv` (là phần đầu của bản evaluation) | Đã kiểm chứng (notebook 01) |
| Khoảng thời gian | d_1 đến d_1941, tức 2011-01-29 đến 2016-05-22. Năm 2016 chỉ có 143 ngày. | Đã kiểm chứng (notebook 01, 02) |
| Số chuỗi | 30.490 chuỗi = 3.049 sản phẩm × 10 cửa hàng; 3 bang (CA, TX, WI); 3 nhóm hàng (FOODS, HOBBIES, HOUSEHOLD); 7 bộ phận | Đã kiểm chứng (notebook 01) |
| Cách nối bảng | Cột ngày `d_x` của doanh số ↔ cột `d` của lịch. Lịch có `wm_yr_wk` (mã tuần) nối với bảng giá theo `store_id + item_id + wm_yr_wk`; khóa này không bị trùng. | Đã kiểm chứng (notebook 01) |
| Bảng lịch có 1.969 dòng, nhiều hơn 1.941 ngày doanh số 28 dòng | 28 ngày cuối của giai đoạn cần dự báo trong cuộc thi, chưa có doanh số | Đã kiểm chứng (trang Kaggle) |
| Ý nghĩa `snap_CA/TX/WI` | Cờ 0/1: ngày bang đó cho dùng trợ cấp thực phẩm SNAP của chính phủ Mỹ | Đã kiểm chứng (trang Kaggle) |
| Ý nghĩa `wday` | Số thứ tự của thứ trong tuần, bắt đầu từ thứ Bảy | Đã kiểm chứng (đối chiếu từ cột `weekday`) |
| Đơn vị tiền của `sell_price` | Đô la Mỹ (USD) | Đã kiểm chứng |

---

## 2. Tập con dùng cho Đồ án 3

| Tham số | Giá trị | Lý do |
|---|---|---|
| Nhóm hàng | FOODS | Có số bán trung bình cao nhất và tỉ lệ ngày bán 0 thấp nhất trong 3 nhóm (trung vị trên các chuỗi của nhóm: 0,71 đơn vị/ngày (tính cả ngày chưa bán); 54% ngày bán 0 (tính từ lần bán đầu tiên)) |
| Cửa hàng | CA_3, TX_2, WI_1 | Mỗi bang một cửa hàng, là cửa hàng có số bán trung bình cao nhất trong bang. Số này tính trên cả 3 nhóm hàng, không riêng FOODS. |
| Ngưỡng lịch sử | Chuỗi phải có ít nhất 1.000 ngày kể từ lần bán đầu tiên | Giả định: cần đủ ngày để chia train/validation/test và thấy mùa vụ. Còn lại 3.584 trong 4.311 chuỗi FOODS ở 3 cửa hàng (ngưỡng 500: 4.236; 1.500: 2.472; 1.800: 2.056). |
| Số chuỗi | 297 = 3 cửa hàng × 3 mức bán × 33 chuỗi | Nằm trong khoảng 100–500 của kế hoạch; đủ nhỏ để chạy mô phỏng nhiều lần |
| Cách chọn | Chia 3 mức bán (thấp/vừa/cao) riêng trong từng cửa hàng, lấy ngẫu nhiên 33 chuỗi mỗi nhóm | Để tập con có đủ loại chuỗi, không lệch về hàng bán chạy |
| Mức bán dùng để chia | Trung bình số bán mỗi ngày kể từ lần bán đầu tiên | Tránh coi sản phẩm mới ra mắt là bán ít |
| SEED | 29 | Số bất kỳ, chọn một lần và giữ nguyên để chạy lại ra đúng kết quả |

File danh sách chuỗi: `configs/subset_ids.csv` (đưa lên Git). Dữ liệu đã lọc nằm trong `data/processed/` (không đưa lên Git); tạo lại bằng notebook `01_explore_tables.ipynb` rồi `02_explore_tables.ipynb`.

Lưu ý: nhóm mức bán 0/1/2 là tương đối trong từng cửa hàng, nên "nhóm 2" của hai cửa hàng khác nhau không bán nhiều bằng nhau.

Hạn chế của tập con:
- Chỉ gồm cửa hàng bán mạnh; kết luận chưa chắc đúng cho cửa hàng bán chậm.
- Chỉ gồm sản phẩm đã bán ít nhất 1.000 ngày, nên chưa chắc đại diện cho sản phẩm mới ra mắt.
- Chỉ một nhóm hàng (FOODS).
- Dữ liệu của Walmart ở Mỹ, giai đoạn 2011–2016; hành vi mua sắm hiện nay có thể khác.

---

## 3. Định nghĩa "chuỗi đang bán" (`live`)

- Một chuỗi coi là đang bán từ ngày có doanh số lớn hơn 0 đầu tiên. Các ngày trước đó không tính là "nhu cầu bằng 0".
- Cơ sở [Đã kiểm chứng, notebook 02]:
  - Trong 499.718 dòng "đang bán", không có dòng nào thiếu giá.
  - Trong 76.759 dòng "chưa bán", 76.125 dòng thiếu giá (chỉ 634 dòng đã có giá). Vậy thiếu giá nghĩa là sản phẩm chưa được bán.
  - Giá xuất hiện sớm hơn lần bán đầu tiên từ 0 đến 6 ngày (trung bình 2,1 ngày); giá ghi theo tuần nên khoảng này là bình thường.
  - WI_1 thiếu giá nhiều hơn (22,2%, so với 9,2% ở CA_3 và 8,2% ở TX_2), khớp với tỉ lệ ngày chưa bán của cửa hàng này (22,4%).
- Hệ quả: tỉ lệ ngày bán 0 ở mục 4 chỉ tính từ lần bán đầu tiên.

---

## 4. Quan sát dữ liệu (tập con 297 chuỗi, notebook 02)

Tất cả con số dưới đây là [Đã kiểm chứng] trên tập con này; các nhận định về nguyên nhân được ghi rõ là [Giả định].

Ngày bán 0 và quy mô
- Tỉ lệ ngày bán 0 chung: 47,5%. Từng chuỗi khác nhau nhiều: từ 4% đến 93%.
- Theo mức bán (thấp/vừa/cao) ở CA_3, TX_2, WI_1: nhóm thấp 65–77% ngày bán 0, nhóm cao 20–31%.
- Khi có bán, trung vị là 2 đơn vị, 75% trường hợp không quá 5. Tính cả ngày bán 0: 90% ngày không quá 6 đơn vị, 99% không quá 31.
- Có một chuỗi bán rất nhiều: `FOODS_3_090_CA_3` (trung bình 130,8 đơn vị/ngày, lớn nhất 763). Đây là chuỗi duy nhất có trung bình trên 50.

Xu hướng
- Số bán trung bình mỗi chuỗi giảm từ 3,7 (2012) xuống 2,2 (2015), nhưng số chuỗi đang bán tăng từ 179 lên 297 nên con số này lẫn hiệu ứng chuỗi mới vào.
- Chỉ xét 94 chuỗi bán từ ngày đầu tiên: tăng từ 4,8 (2011) lên 6,1 (2012), rồi giảm xuống 3,7 (2015). Năm 2016 (3,9) chỉ có 143 ngày nên chưa so sánh công bằng.
- Nguyên nhân của đợt giảm: [Chưa biết].

Mùa vụ theo tuần (mức bán so với trung bình của chính chuỗi, 1,0 = trung bình)
- Thứ Bảy và Chủ Nhật cao nhất (khoảng 1,11–1,24); thứ Ba đến thứ Năm thấp nhất (khoảng 0,86–0,94). Hình dạng giống nhau ở cả 3 cửa hàng.

Mùa vụ theo tháng (đã tách xu hướng theo năm, chỉ dùng 2012–2015)
- Tháng 1–2 cao hơn trung bình (khoảng 1,10–1,12); các tháng khác khoảng 0,95–1,03 và không ổn định giữa các năm.
- [Giả định]: mùa vụ theo tháng yếu hơn nhiều so với mùa vụ theo tuần; phần cao ở đầu năm có thể lẫn với xu hướng giảm ngay trong từng năm, chưa tách được.

Sự kiện và SNAP
- Ngày SNAP bán cao hơn khoảng 13% (1,086 so với 0,958), đúng chiều ở cả 3 cửa hàng.
- Giáng sinh (25/12): doanh số bằng 0 ở mọi chuỗi trong các năm 2012–2015, năm 2011 chỉ có 1 đơn vị. [Giả định]: cửa hàng đóng cửa. Nếu đúng thì đây không phải nhu cầu bằng 0.
- Các ngày lễ khác lệch rõ so với trung bình (ví dụ Lễ Tạ ơn thấp, Super Bowl cao), nhưng mỗi sự kiện chỉ có vài ngày thật nên mức trung bình từng sự kiện chưa chắc chắn.

Giá
- Giá đổi ít: 15% chuỗi không bao giờ đổi giá; trung vị mỗi chuỗi có 4 mức giá và 4 lần đổi giá. Mỗi lần đổi, trung vị khoảng 10%, 75% lần đổi không quá 19%.
- Giá thường lệ tăng nhẹ theo năm (tỉ lệ so với trung vị của chuỗi: 0,97 năm 2011 lên 1,02 năm 2015).
- Khi giá cao hơn thường lệ 5–20%, doanh số thấp hơn so với khi giá bình thường, đúng ở cả 6 năm. Khi giá thấp hơn 5–20%, kết quả không nhất quán giữa các năm. Các nhóm giá lệch rất mạnh có ít quan sát và kết quả thất thường. Đây chỉ là mối liên hệ (giảm giá thường đi kèm khuyến mãi, sự kiện), chưa phải tác động của giá.

---

## 5. Điểm bất thường và việc cần quyết định

| Điểm | Hiện trạng | Quyết định tạm | Nhãn |
|---|---|---|---|
| `FOODS_3_090_CA_3` bán rất nhiều (nhiều ngày 600–760 đơn vị) | Lặp lại ở nhiều ngày nên không giống một lỗi nhập đơn lẻ | Giữ trong tập con, gắn cờ; khi đánh giá phải tính thước đo từng chuỗi rồi mới lấy trung bình, tránh một chuỗi lấn át | Đã quyết (tạm) |
| `FOODS_2_281_TX_2` có giá 0,33 trong một tuần (2014-03-01) giữa các mức 5,97–7,98 | Làm `max_over_min` = 24 và một lần đổi giá +1709% | Giữ; xem lại khi làm đặc trưng giá ở Tuần 3 (có thể coi là ngoại lệ) | Đã quyết (tạm) |
| Giá thấp 0,15–0,25 (`FOODS_3_547_WI_1`) | Chưa biết là mặt hàng rẻ hay dữ liệu lạ | Giữ | Chưa biết |
| Ngày Giáng sinh | Doanh số bằng 0 ở mọi chuỗi trong 2012–2015, và 1 đơn vị tổng cộng năm 2011 (đã kiểm chứng lại ở Tuần 2) | Coi là ngày cửa hàng đóng cửa; loại khỏi MAE, RMSE, sMAPE và ghi số ngày bị loại. Mô phỏng dùng nhu cầu 0, dừng đặt hàng hôm đó, tiếp tục nhận hàng và đếm ngày lịch, xem mục 30 | Đã quyết (tạm); nguyên nhân đóng cửa và vận hành mô phỏng là Giả định |
| Mốc chia train / validation / test | Đã chốt ở Tuần 2, xem mục 9 | Chia theo thời gian, cùng một mốc cho mọi chuỗi | Đã quyết |

---

## 6. Hệ quả dự kiến cho các tuần sau (cần kiểm tra, chưa phải kết luận)

- Thước đo (Tuần 2): nhiều ngày bán 0 và quy mô chuỗi rất khác nhau, nên cần thước đo không phụ thuộc quy mô và tính riêng từng chuỗi; sMAPE cần xử lý ngày bán 0.
- Chia dữ liệu và kiểm tra: nhu cầu không đứng yên theo thời gian, nên chia theo thời gian và kiểm tra lại trên nhiều giai đoạn.
- Đặc trưng (Tuần 3): thứ trong tuần là tín hiệu mạnh nhất quan sát được; thêm cờ sự kiện và SNAP. Giá có thể đưa vào như một đặc trưng nhưng bằng chứng hiện tại là yếu.
- Dự báo phân vị (Tuần 4): số bán nhỏ và nhiều ngày bằng 0 nên nhiều mức phân vị có thể trùng nhau (cùng là 0 hoặc 1). Cần kiểm tra khi huấn luyện.
- Mô phỏng kho (Tuần 5): quy ước ngày Giáng sinh được ghi ở mục 30.

---

## 7. Tham số vận hành (chi phí lưu kho, thời gian chờ hàng, ...)

Các tham số này không có trong dữ liệu M5. Mỗi lựa chọn cần ghi rõ là giả định và kèm nguồn hoặc lý do chọn. Trạng thái cập nhật đến Tuần 6, mục 7 như sau.
- Chi phí lưu kho: cấu hình khởi đầu 20% giá trị hàng mỗi năm là **giả
  định minh họa**, đã xác nhận mục 1 tuần 6. Nguồn công thức, cách dùng
  giá bán M5 đại diện giá trị hàng và quy đổi ngày ở mục 32.
- Thời gian chờ hàng: dự kiến thử vài mức như 3, 7, 14 ngày (Tuần 9).
- Mức đáp ứng mục tiêu: cấu hình khởi đầu là 95% **theo lượng hàng**, lưới
  độ nhạy gồm 90%, 95%, 98%; đây là lựa chọn thí nghiệm của đồ án, đã xác
  nhận mục 2 tuần 6. Định nghĩa, mẫu số và quy tắc đối chiếu ở mục 33.
- Hàng thiếu dùng **lost sales**, đã được người thực hiện chọn ngày 17/11/2026.
  Phần nhu cầu chưa đáp ứng được ghi là lượng bán mất trong ngày. Mỗi ngày
  tiếp theo xử lý nhu cầu mới. Chi tiết giả định và lý do ở mục 28.

---

## 8. Môi trường và khả năng chạy lại

- Python 3.12.10, Windows + PowerShell, VS Code. Thư viện: `requirements.txt` (tên thư viện) và `requirements-lock.txt` (kèm số phiên bản).
- Seed ngẫu nhiên: 29, đã ghi cùng với cách chọn tập con.
- Thứ tự chạy lại: tải dữ liệu vào `data/raw/` → notebook `01_explore_tables.ipynb` → notebook `02_explore_tables.ipynb`.

## 9. Chia dữ liệu theo thời gian

Mốc chia lưu ở `configs/split.toml`, code ở `src/data/split.py`, test ở `tests/test_split.py`.

| Tập | Ngày dữ liệu | Từ | Đến | Số ngày |
|---|---|---|---|---|
| Train | d_1 – d_1605 | 2011-01-29 (thứ Bảy) | 2015-06-21 (Chủ Nhật) | 1.605 |
| Validation | d_1606 – d_1773 | 2015-06-22 (thứ Hai) | 2015-12-06 (Chủ Nhật) | 168 |
| Test | d_1774 – d_1941 | 2015-12-07 (thứ Hai) | 2016-05-22 (Chủ Nhật) | 168 |

- Validation và test mỗi tập chia thành 6 cửa sổ liên tiếp, mỗi cửa sổ 28 ngày.
- Độ dài mỗi lần dự báo (28 ngày).
- Mỗi cửa sổ dài 28 ngày nên mỗi thứ trong tuần xuất hiện đúng 4 lần. Tuần của dữ liệu M5 (`wday`, `wm_yr_wk`) chạy từ thứ Bảy đến thứ Sáu, còn cửa sổ của ta chạy từ thứ Hai đến Chủ Nhật; điều này không ảnh hưởng mùa vụ tuần. Ở Tuần 3, khi tạo đặc trưng theo tuần, chỉ dùng dữ liệu đến hết ngày cắt.
- Cả 297 chuỗi đều đã bán trước khi validation bắt đầu. Số ngày lịch sử trong train kể từ lần bán đầu tiên: nhỏ nhất 669, trung vị 1.541. [Đã kiểm chứng]
- Ngày 25/12: train có 4 ngày (2011–2014), validation không có, test có 1 ngày (d_1792).

Hạn chế:
- Validation (tháng 6–12/2015) và test (tháng 12/2015–5/2016) rơi vào các mùa khác nhau. Mùa vụ tháng yếu nên chắc ảnh hưởng nhỏ, nhưng chưa kiểm chứng.
- Test chỉ dài 168 ngày, thuộc một giai đoạn duy nhất.
- [Giả định] Doanh số được coi là nhu cầu. M5 không có số tồn kho, nên ngày bán 0 có thể là do không ai mua hoặc do hết hàng, ta không phân biệt được. Hệ quả: nhu cầu thật có thể cao hơn doanh số quan sát.

## 10. Thước đo dự báo (Tuần 2)

Code ở `src/evaluation/metrics.py`, test ở `tests/test_metrics.py`.

- Thước đo chính, không phụ thuộc quy mô: **RMSSE** (root mean squared scaled error) tính riêng từng chuỗi. Đây là thành phần từng chuỗi của WRMSSE, thước đo chính của cuộc thi M5 (nguồn: bài báo The M5 Accuracy competition: Results, findings and conclusions). Cách tính: sai số bình phương trung bình của dự báo trên cửa sổ đánh giá, chia cho trung bình bình phương mức thay đổi từ ngày này sang ngày kế tiếp trong lịch sử của chính chuỗi, rồi lấy căn. Phần lịch sử bắt đầu từ ngày bán đầu tiên của chuỗi.
- **Không dùng WRMSSE đầy đủ.** WRMSSE gộp nhiều mức tổng hợp của toàn bộ 30.490 chuỗi và có trọng số theo doanh thu; tập con 297 chuỗi và bài toán đặt hàng theo từng sản phẩm × cửa hàng không khớp với cách đó. Hệ quả: điểm RMSSE của đồ án **không so được** với bảng xếp hạng M5. Chưa dùng trọng số doanh thu. [Quyết định, xem lại nếu cần]
- Thước đo đọc theo đơn vị: **MAE**, **RMSE** (số lượng bán mỗi ngày). Thước phụ: **sMAPE** (phần trăm, 0 đến 200).
- Mỗi thước đo tính **riêng từng chuỗi** trên cửa sổ đánh giá, sau đó báo trung bình và trung vị qua các chuỗi (và theo nhóm mức bán khi cần). Lý do: quy mô chuỗi rất khác nhau, có một chuỗi bán rất lớn (`FOODS_3_090_CA_3`).
- Ngày 25/12 bị loại khỏi mọi thước đo (tham số `mask`); số ngày bị loại được ghi cùng kết quả.
- sMAPE: ngày thật = 0 và dự báo = 0 tính là 0 (dự báo đúng). [Giả định], đây là quy ước tự chọn. Ngày thật = 0 mà dự báo > 0 luôn nhận điểm xấu nhất (200%).
- Hạn chế:
  - sMAPE và MAE có xu hướng ưa dự báo gần 0 với chuỗi nhiều ngày bán 0. Đã kiểm chứng trên validation (mục 11): ở nhóm bán thấp và vừa, dự báo toàn số 0 có MAE trung vị thấp hơn cả naive và seasonal naive; ở nhóm bán thấp sMAPE cũng vậy. Vì vậy sMAPE chỉ là thước phụ, không dùng một mình để chọn mô hình.
  - Mẫu số của RMSSE có chứa các ngày 25/12 trong lịch sử (doanh số 0 rồi tăng lại), làm nó hơi lớn hơn thực tế. [Giả định] ảnh hưởng nhỏ vì chỉ 4 ngày trong hơn 1.600 ngày; chưa kiểm chứng.

## 11. Baseline 1: naive và seasonal naive (Tuần 2)

Code ở `src/forecast/baselines.py` và `src/evaluation/backtest.py`; chạy bằng `python -m src.evaluation.backtest --split valid`. Test ở `tests/test_baselines.py`.

Cách chạy:
- Naive: mọi ngày tương lai bằng số bán của ngày cuối cùng đã biết. Seasonal naive (chu kỳ 7 ngày): lặp lại 7 ngày cuối. Thêm một dòng tham chiếu "toàn số 0" (không phải baseline trong kế hoạch).
- Dự báo lùi theo cửa sổ (rolling-origin): mốc dự báo là cuối ngày ngay trước mỗi cửa sổ 28 ngày; chỉ dùng số bán thật đến mốc đó. 6 cửa sổ cho validation. Mỗi thước đo tính cho từng chuỗi trên từng cửa sổ, rồi lấy trung bình các cửa sổ, rồi báo trung bình và trung vị qua 297 chuỗi.
- [Giả định] Dự báo mỗi 28 ngày một lần. Mô phỏng kho (Tuần 5–9) có thể cần cập nhật dự báo thường xuyên hơn; khi đó mở rộng.
- Validation không có ngày 25/12 (0 ngày bị loại). Với các mốc dự báo hiện tại, 7 ngày cuối của lịch sử không chứa 25/12 nên seasonal naive không bị ảnh hưởng; trung bình trượt (mục 5) thì có thể.
- Chưa chạy trên test. Các baseline có tham số (trung bình trượt) được chọn trên validation; test chạy một lần ở mục 7.

Kết quả trên validation (trung bình / trung vị qua 297 chuỗi):

| Cách | MAE | RMSE | sMAPE (%) | RMSSE |
|---|---|---|---|---|
| Toàn số 0 (tham chiếu) | 2,268 / 1,024 | 2,937 / 1,567 | 100,585 / 100,000 | 0,880 / 0,836 |
| Naive | 1,980 / 1,226 | 2,486 / 1,601 | 85,504 / 92,653 | 0,892 / 0,831 |
| Seasonal naive (7) | 1,770 / 1,179 | 2,426 / 1,672 | 83,920 / 92,191 | 0,882 / 0,876 |

MAE trung vị theo nhóm mức bán (0 = thấp, 2 = cao; nhóm là tương đối trong từng cửa hàng):

| Cách | Nhóm 0 | Nhóm 1 | Nhóm 2 |
|---|---|---|---|
| Toàn số 0 | 0,423 | 1,042 | 2,601 |
| Naive | 0,613 | 1,250 | 2,512 |
| Seasonal naive (7) | 0,619 | 1,214 | 2,393 |

Quan sát [Đã kiểm chứng trên validation]:
- Ở nhóm bán thấp và vừa, "toàn số 0" có MAE trung vị thấp hơn naive và seasonal naive; ở nhóm bán cao thì ngược lại. Mô hình sau này phải thắng cả "toàn số 0" ở các chuỗi thưa.
- sMAPE của "toàn số 0" bằng 200 × tỉ lệ ngày có bán; nhóm thấp khoảng 29% và nhóm cao khoảng 70% ngày có bán, cùng khoảng với quan sát ở Tuần 1.
- Seasonal naive chỉ dựa trên một tuần nên bị nhiễu ở chuỗi thưa: kết quả ở mục 12 phù hợp với giả định này (RMSSE trung bình giảm dần khi lấy trung bình theo thứ trên nhiều tuần hơn).
- Trung bình lớn hơn trung vị nhiều: một số chuỗi bán nhiều kéo trung bình lên.

Giải thích [Giả định, chưa kiểm chứng]:
- Seasonal naive chỉ dựa trên một tuần nên bị nhiễu ở chuỗi thưa; sẽ kiểm tra bằng trung bình trượt nhiều tuần (Mục 5).
- RMSSE nhỏ hơn 1 ở cả ba cách vì mẫu số (sai số của việc đoán "mai bằng hôm nay") lớn khi chuỗi nhiễu, nên RMSSE dưới 1 chưa có nghĩa là dự báo tốt.
- Chưa có cách đo độ chắc chắn của các chênh lệch nhỏ (297 chuỗi, 6 cửa sổ), nên không xếp hạng các cách có chênh lệch nhỏ.

## 12. Baseline 2: trung bình trượt (Tuần 2)

Code: `src/forecast/baselines.py` (`moving_average_forecast`, `seasonal_moving_average_forecast`) và `src/evaluation/run_baselines.py`. Test: `tests/test_moving_average.py`. Cấu hình đã chọn: `configs/baselines.toml`.

Cách làm:
- Trung bình trượt: mọi ngày trong 28 ngày tới bằng trung bình `k` ngày gần nhất; thử k = 7, 14, 28, 56, 112 (đều là bội của 7).
- Trung bình theo thứ (ngoài kế hoạch, thêm để kiểm tra giả định ở mục 11): mỗi thứ bằng trung bình của cùng thứ đó trong w tuần gần nhất; thử w = 2, 4, 8, 16 (w = 1 chính là seasonal naive).
- Ngày đóng cửa (25/12) bị bỏ khỏi phép trung bình. Validation không có ngày 25/12 nên chưa ảnh hưởng số liệu; mới kiểm tra bằng test với dữ liệu giả, và sẽ có tác dụng ở test (mốc d_1801 có 25/12 trong 28 ngày gần nhất).
- Quy tắc chọn (đặt trước khi chạy): trong mỗi nhóm, chọn cấu hình có RMSSE trung bình thấp nhất trên validation. Kết quả: trung bình trượt 28 ngày; trung bình theo thứ 16 tuần.
- Số của cấu hình đã chọn hơi lạc quan vì được chọn trên chính validation; số sạch là số trên test (Tuần 2 mục 7).

Kết quả trên validation (trung bình / trung vị qua 297 chuỗi):

| Cách | RMSSE | MAE | RMSE | sMAPE (%) |
|---|---|---|---|---|
| Toàn số 0 (tham chiếu) | 0,880 / 0,836 | 2,268 / 1,024 | 2,937 / 1,567 | 100,585 / 100,000 |
| Naive | 0,892 / 0,831 | 1,980 / 1,226 | 2,486 / 1,601 | 85,504 / 92,653 |
| Seasonal naive (7) | 0,882 / 0,876 | 1,770 / 1,179 | 2,426 / 1,672 | 83,920 / 92,191 |
| Trung bình trượt 7 ngày | 0,691 / 0,681 | 1,502 / 0,991 | 1,939 / 1,293 | 103,620 / 103,649 |
| Trung bình trượt 14 ngày | 0,678 / 0,671 | 1,504 / 0,980 | 1,927 / 1,278 | 109,443 / 106,375 |
| **Trung bình trượt 28 ngày (chọn)** | 0,678 / 0,682 | 1,534 / 0,976 | 1,955 / 1,272 | 113,564 / 110,419 |
| Trung bình trượt 56 ngày | 0,687 / 0,686 | 1,553 / 0,982 | 1,975 / 1,274 | 119,001 / 117,478 |
| Trung bình trượt 112 ngày | 0,698 / 0,684 | 1,587 / 1,019 | 2,011 / 1,309 | 123,601 / 122,627 |
| Trung bình theo thứ 2 tuần | 0,786 / 0,780 | 1,652 / 1,089 | 2,194 / 1,477 | 91,298 / 100,024 |
| Trung bình theo thứ 4 tuần | 0,733 / 0,736 | 1,589 / 1,036 | 2,069 / 1,380 | 101,591 / 107,016 |
| Trung bình theo thứ 8 tuần | 0,714 / 0,708 | 1,564 / 1,012 | 2,018 / 1,322 | 112,010 / 113,818 |
| **Trung bình theo thứ 16 tuần (chọn)** | 0,709 / 0,694 | 1,573 / 1,041 | 2,014 / 1,326 | 119,955 / 122,907 |

Quan sát [Đã kiểm chứng trên validation]:
- Mọi cấu hình trung bình đều có RMSSE, MAE trung bình và RMSE trung bình thấp hơn "toàn số 0", naive và seasonal naive. Cấu hình tốt nhất (28 ngày) có RMSSE trung bình 0,678, thấp hơn khoảng 23–24% so với "toàn số 0" và naive.
- RMSSE trung bình của trung bình theo thứ giảm đều khi tăng số tuần: 0,882 (1 tuần = seasonal naive), 0,786, 0,733, 0,714, 0,709. Tốt nhất ở đầu lưới (16 tuần), mức giảm từ 8 lên 16 tuần chỉ 0,005; chưa thử dài hơn.
- Trung bình phẳng 28 ngày có RMSSE thấp hơn trung bình theo thứ 16 tuần (0,678 so với 0,709); ở cùng độ dài lịch sử 112 ngày là 0,698 và 0,709 (gần như hòa).
- 14 ngày và 28 ngày hòa về RMSSE trung bình ở ba chữ số thập phân; chọn 28 ngày theo đúng quy tắc.
- sMAPE xếp hạng ngược với RMSSE, MAE, RMSE: trung bình trượt 28 ngày có sMAPE 113,6, cao hơn "toàn số 0" (100,6) và naive (85,5), vì dự báo trung bình hầu như không bao giờ đúng bằng 0 nên mọi ngày bán 0 bị điểm 200%. Xác nhận sMAPE không dùng để chọn mô hình.
- Theo nhóm mức bán (trung bình trượt 28 ngày, MAE trung vị): nhóm 0: 0,583 (cao hơn "toàn số 0": 0,423); nhóm 1: 0,992 (thấp hơn 1,042); nhóm 2: 1,918 (thấp hơn 2,601). RMSE trung vị thấp hơn "toàn số 0" ở cả ba nhóm. RMSSE trung bình theo nhóm gần như đều: 0,680; 0,668; 0,685.

Giải thích [Giả định, chưa kiểm chứng]:
- Trung bình theo thứ không hơn trung bình phẳng vì ước lượng 7 mức riêng cho từng chuỗi thưa từ ít dữ liệu quá nhiễu. Mô hình chung học từ nhiều chuỗi (Tuần 3) có thể khai thác mùa vụ tuần tốt hơn.

Quyết định: baseline điểm dự báo mạnh nhất để so sánh ở các tuần sau là trung bình trượt 28 ngày.

Hạn chế:
- Chưa có cách đo độ chắc chắn cho các chênh lệch nhỏ (297 chuỗi, 6 cửa sổ).
- Dự báo là một con số cho mỗi ngày, không phải khoảng, nên chưa dùng trực tiếp cho đặt hàng; đó là việc của Tuần 4.
- Cách bỏ ngày đóng cửa khỏi phép trung bình chỉ mới kiểm tra bằng dữ liệu giả.

## 13. Baseline 3: Croston SBA và ETS (Tuần 2)

Code: `src/forecast/statistical.py` (`croston_sba_forecast`, `ets_forecast`) và `src/evaluation/run_statistical.py`. Test: `tests/test_statistical.py`. Thư viện: `statsforecast` 2.1.1.

Cách làm:
- ETS: thư viện tự chọn kiểu sai số, xu hướng và mùa vụ cho từng chuỗi (`"ZZZ"`); chu kỳ mùa vụ 7 ngày [Giả định]; khớp lại từ đầu trên từng chuỗi ở từng cửa sổ.
- Croston (biến thể SBA): dự báo một mức phẳng bằng lượng bán trung bình mỗi lần có bán chia cho số ngày trung bình giữa hai lần bán. Thêm làm tham chiếu cho chuỗi thưa (ngoài kế hoạch).
- ARIMA không làm: dự kiến chạy chậm hơn ETS nhiều (chưa đo) [Quyết định].
- Mỗi chuỗi dùng lịch sử từ ngày bán đầu tiên; chuỗi chưa bán lần nào trước mốc dự báo thì dự báo bằng 0 (không có trường hợp này trên validation). Dự báo âm được đặt về 0 [Giả định].
- Thư viện có phương án dự phòng (trung bình toàn lịch sử) khi ETS lỗi trên một chuỗi; không đếm được số lần dùng.
- Chạy trên validation, 6 cửa sổ, cùng cách tính như mục 11. Thời gian trên máy tác giả: Croston khoảng 12 giây, ETS khoảng 233 giây.

Kết quả trên validation (trung bình / trung vị qua 297 chuỗi):

| Cách | RMSSE | MAE | RMSE | sMAPE (%) |
|---|---|---|---|---|
| Toàn số 0 (tham chiếu) | 0,880 / 0,836 | 2,268 / 1,024 | 2,937 / 1,567 | 100,585 / 100,000 |
| Naive | 0,892 / 0,831 | 1,980 / 1,226 | 2,486 / 1,601 | 85,504 / 92,653 |
| Seasonal naive (7) | 0,882 / 0,876 | 1,770 / 1,179 | 2,426 / 1,672 | 83,920 / 92,191 |
| Trung bình trượt 28 ngày | 0,678 / 0,682 | 1,534 / 0,976 | 1,955 / 1,272 | 113,564 / 110,419 |
| Trung bình theo thứ 16 tuần | 0,709 / 0,694 | 1,573 / 1,041 | 2,014 / 1,326 | 119,955 / 122,907 |
| Croston SBA | 0,725 / 0,702 | 1,680 / 1,084 | 2,088 / 1,338 | 130,504 / 128,667 |
| **ETS (ZZZ, chu kỳ 7)** | 0,674 / 0,659 | 1,453 / 0,962 | 1,879 / 1,266 | 119,041 / 112,666 |

RMSSE trung bình theo nhóm mức bán (0 = thấp, 2 = cao; nhóm là tương đối trong từng cửa hàng):

| Cách | Nhóm 0 | Nhóm 1 | Nhóm 2 |
|---|---|---|---|
| Trung bình trượt 28 ngày | 0,680 | 0,668 | 0,685 |
| Croston SBA | 0,712 | 0,698 | 0,765 |
| ETS | 0,679 | 0,669 | 0,674 |

Quan sát [Đã kiểm chứng trên validation]:
- ETS có RMSSE trung bình thấp nhất (0,674), gần như hòa với trung bình trượt 28 ngày (0,678). ETS có MAE trung bình thấp hơn khoảng 5% (1,453 so với 1,534) và RMSSE thấp hơn ở 57,2% số chuỗi (khoảng 170 trên 297).
- Lợi thế của ETS tập trung ở nhóm bán nhiều: nhóm 2 có RMSSE 0,674 so với 0,685 và MAE trung bình 2,744 so với 2,985; nhóm 0 và 1 hai cách hòa.
- Croston SBA kém trung bình trượt 28 ngày (RMSSE 0,725 so với 0,678), thắng ở 48,8% số chuỗi, và cũng không tốt hơn ở nhóm bán thấp (0,712 so với 0,680).
- ETS dự báo âm (đặt về 0) ở 3.490 trên 49.896 dự báo (6,99%).
- sMAPE xếp hạng ngược với RMSSE, MAE, RMSE (ETS 119,0; Croston 130,5; naive 85,5), vì dự báo trung bình hầu như không bao giờ đúng bằng 0.
- Chạy thử trên 30 chuỗi (mỗi 10 chuỗi lấy một) cho thứ hạng khác lần chạy đủ (ví dụ Croston 0,674 so với 0,725); 30 chuỗi quá ít để xếp hạng.

Giải thích [Giả định, chưa kiểm chứng]:
- Lợi thế của ETS ở nhóm bán nhiều có thể do chuỗi đó có đủ dữ liệu để ước lượng mùa vụ tuần; chuỗi thưa thì không.
- Chưa có giải thích đã kiểm chứng cho việc Croston không giúp ở chuỗi thưa.

Quyết định: hai mốc điểm dự báo mạnh nhất để so sánh ở các tuần sau là ETS và trung bình trượt 28 ngày (gần như hòa về RMSSE). Test chạy một lần ở mục 7 cho tất cả cách ở bảng trên.

Hạn chế:
- Chênh lệch giữa ETS và trung bình trượt nhỏ; chưa có cách đo độ chắc chắn (297 chuỗi, 6 cửa sổ, các chuỗi cùng cửa hàng và cùng ngày nên không độc lập).
- MAE trung bình của nhóm 2 bị kéo bởi một chuỗi rất lớn (`FOODS_3_090_CA_3`); đã kiểm tra ở mục 14.
- Dự báo âm của ETS tập trung ở một số chuỗi (xem mục 14); chưa biết phương án dự phòng của thư viện được dùng bao nhiêu lần.
- Dự báo vẫn là một con số mỗi ngày, chưa phải khoảng (Tuần 4).

## 14. Kết quả baseline cuối cùng trên validation và test (Tuần 2)

Code: `src/evaluation/run_final_baselines.py`. Kết quả lưu ở `reports/baselines/`: `summary.csv` (điểm theo tập, cách, nhóm mức bán), `per_series_valid.csv` và `per_series_test.csv` (điểm từng chuỗi), `run_info.json` (phiên bản thư viện, mốc ngày, cấu hình). Chạy lại: `python -m src.evaluation.run_final_baselines`.

Cách làm:
- 7 cách: toàn số 0 (tham chiếu), naive, seasonal naive, trung bình trượt 28 ngày, trung bình theo thứ 16 tuần, Croston SBA, ETS. Cấu hình lấy từ `configs/baselines.toml` (chọn trên validation).
- Test chạy một lần, cho cả 7 cách, không chỉnh cấu hình theo kết quả test. Script từ chối chạy lại nếu file kết quả test đã tồn tại (cần `--overwrite`).
- Từ nay, mô hình ở các tuần sau được chọn trên validation; test chỉ dùng khi chốt kết quả.
- Ngày 25/12 bị loại khỏi thước đo (test có 1 ngày, validation 0 ngày) và khỏi các phép trung bình. ETS và Croston vẫn thấy số 0 của ngày 25/12 trong lịch sử [Giả định: ảnh hưởng nhỏ, chưa kiểm chứng].

Kết quả trên test (trung bình / trung vị qua 297 chuỗi):

| Cách | RMSSE | MAE | RMSE | sMAPE (%) |
|---|---|---|---|---|
| Toàn số 0 (tham chiếu) | 0,963 / 0,924 | 2,378 / 1,131 | 3,072 / 1,731 | 109,726 / 112,522 |
| Naive | 0,954 / 0,916 | 2,086 / 1,384 | 2,621 / 1,784 | 89,521 / 96,516 |
| Seasonal naive (7) | 0,944 / 0,931 | 1,890 / 1,306 | 2,554 / 1,810 | 89,708 / 95,768 |
| Trung bình trượt 28 ngày | 0,728 / 0,698 | 1,644 / 1,059 | 2,082 / 1,366 | 112,626 / 111,467 |
| Trung bình theo thứ 16 tuần | 0,754 / 0,714 | 1,664 / 1,087 | 2,118 / 1,438 | 119,984 / 118,437 |
| Croston SBA | 0,761 / 0,723 | 1,734 / 1,111 | 2,166 / 1,413 | 124,709 / 121,738 |
| **ETS (ZZZ, chu kỳ 7)** | 0,721 / 0,691 | 1,557 / 1,047 | 1,997 / 1,369 | 117,872 / 113,745 |

RMSSE trung bình, validation so với test:

| Cách | Validation | Test |
|---|---|---|
| Toàn số 0 | 0,880 | 0,963 |
| Naive | 0,892 | 0,954 |
| Seasonal naive (7) | 0,882 | 0,944 |
| Trung bình trượt 28 ngày | 0,678 | 0,728 |
| Trung bình theo thứ 16 tuần | 0,709 | 0,754 |
| Croston SBA | 0,725 | 0,761 |
| ETS | 0,674 | 0,721 |

Quan sát [Đã kiểm chứng]:
- Thứ hạng bốn cách đầu theo RMSSE trung bình giống nhau ở validation và test: ETS, trung bình trượt 28 ngày, trung bình theo thứ 16 tuần, Croston. Ba cách còn lại kém hẳn (RMSSE 0,944 đến 0,963 trên test). Chạy lại validation cho đúng số của lần chạy trước.
- Mọi cách đều tệ hơn trên test: RMSSE trung bình tăng 0,036 đến 0,083, MAE trung bình tăng khoảng 0,05 đến 0,12. Các cách không chỉnh gì (toàn số 0, naive, seasonal naive) tệ đi bằng hoặc nhiều hơn các cách đã chọn cấu hình, nên phần lớn chênh lệch không đến từ việc chọn cấu hình trên validation.
- ETS so với trung bình trượt 28 ngày: RMSSE trung bình chênh 0,007 trên test (0,004 trên validation); MAE trung bình thấp hơn 5,3% ở cả hai tập.
- Chuỗi `FOODS_3_090_CA_3` bán trung bình 117,8 đơn vị/ngày (validation) và 89,5 (test). MAE của chuỗi này: toàn số 0 là 117,756 / 89,493; trung bình trượt 28 ngày là 46,381 / 50,471; ETS là 33,592 / 37,615 (validation / test). Chuỗi này đóng góp 0,390 vào MAE trung bình 2,268 của "toàn số 0" (validation). Bỏ nó ra thì lợi thế MAE trung bình của ETS so với trung bình trượt còn khoảng một nửa: 0,081 còn 0,039 (validation), 0,087 còn 0,043 (test), tức khoảng 2,8–2,9% thay vì 5,3%. RMSSE không bị ảnh hưởng theo cách này.
- Dự báo âm của ETS (đặt về 0): 72 trên 297 chuỗi (validation) và 62 trên 297 chuỗi (test) có ít nhất một dự báo âm. Tỉ lệ dự báo âm trung bình theo nhóm mức bán 0 / 1 / 2: 5,4% / 6,1% / 9,5% (validation), 4,5% / 3,9% / 5,9% (test). Có chuỗi bị âm ở 120 trên 168 ngày (validation), tối đa 144 trên 168 ngày (test).
- sMAPE xếp hạng ngược với RMSSE, MAE, RMSE (xem mục 11–13).

Giải thích [Giả định, chưa kiểm chứng]:
- Giai đoạn test (12/2015 đến 5/2016) khó dự báo hơn validation; chưa tìm nguyên nhân.
- 120 = 5 × 24 và 144 = 6 × 24 (mỗi thứ trong tuần xuất hiện 24 lần trong 168 ngày) gợi ý ETS đẩy một số thứ trong tuần xuống dưới 0 (mô hình mùa vụ dạng cộng).

Quyết định: hai mốc điểm dự báo mạnh nhất để so sánh ở các tuần sau là ETS và trung bình trượt 28 ngày; báo kết quả test lấy từ `reports/baselines/summary.csv`. Khi so sánh, nhìn RMSSE trước (không bị một chuỗi lớn kéo).

Hạn chế:
- Chênh lệch giữa ETS và trung bình trượt nhỏ; chưa có khoảng tin cậy. Các chuỗi cùng cửa hàng và cùng ngày nên không độc lập.
- Test chỉ có 6 cửa sổ 28 ngày trong một giai đoạn; mỗi lần dự báo 28 ngày một lần (mô phỏng kho có thể cần cập nhật dự báo thường xuyên hơn).
- Dự báo vẫn là một con số mỗi ngày, chưa phải khoảng (Tuần 4).
- Thời gian chạy ETS trên máy tác giả dao động: khoảng 233 giây (lần chạy riêng), 346 giây (validation) và 499 giây (test) trong lần chạy cuối.

## 15. Đặc trưng cho LightGBM (Tuần 3, mục 1)

Code: `src/data/features.py`; cấu hình: `configs/features.toml`; test:
`tests/test_features.py`. Giải thích và cách chạy: `docs/week3_features.md`.

- [Quyết định ban đầu] Lag 7/14/28 ngày, trung bình trượt 7/28 ngày chỉ nhìn
  đến ngày trước ngày cần dự báo; tính riêng từng chuỗi. Đây là lựa chọn
  thí nghiệm, chưa được tối ưu hoặc chứng minh tốt hơn lựa chọn khác.
- [Quyết định] Chỉ dùng dòng train sau đủ 28 ngày lịch sử kể từ lần bán dương
  đầu tiên. Không dùng các ngày trước đó như nhu cầu bằng 0.
- [Quyết định] Giữ nhãn 25/12 trong train, có cờ đóng cửa; loại 25/12 khỏi
  phép trung bình trượt. Raw lag vẫn giữ số bán quan sát của ngày đó.
  Quy tắc loại ngày này khỏi thước đo không thay đổi.
- [Giả định] Lịch sự kiện và lịch SNAP đã biết tại mốc dự báo; M5 không có
  thời điểm công bố lịch để kiểm chứng giả định này.
- [Quyết định ban đầu] Giá đầu vào là giá ngày trước; trong cửa sổ tương lai
  giữ mức cuối cùng quan sát tại mốc. Không dùng giá thật của ngày sau mốc.
  Giữ giá 0,33 đã phát hiện, vì chưa có bằng chứng là lỗi dữ liệu.
- [Quyết định ban đầu] Chuẩn bị cho dự báo đệ quy: sau mỗi ngày dùng dự báo
  làm lịch sử, không dùng số bán thật bên trong cùng cửa sổ 28 ngày.
  Đây chưa phải mô hình đã được huấn luyện hoặc đánh giá.
- [Quyết định] `volume_group`, `mean_live`, `live`, `first_date` và các thống
  kê EDA toàn giai đoạn không phải đặc trưng huấn luyện. Khi mã hóa phân loại
  ở bước mô hình, chỉ học danh sách giá trị từ train.
- [Đã kiểm chứng, notebook 01 và code] Quá trình chọn tập con và chia mức bán
  ban đầu dùng toàn bộ d_1–d_1941. Đây là hạn chế về chọn mẫu có nhìn giai đoạn
  validation/test. Giữ 297 chuỗi để so sánh nhất quán với baseline đã lưu;
  không coi đây là quá trình chọn mẫu chỉ dùng quá khứ.
- [Đã kiểm chứng, chạy `python -m src.data.features`, 14/11/2026] Có 391.610
  dòng train đến d_1605, đủ 297 chuỗi, 21 cột đầu vào và không có giá trị thiếu
  trong những dòng đủ lịch sử. Đầu vào validation đầu tiên đã xóa toàn bộ
  số bán tương lai; trước vòng lặp chỉ d_1606 đủ đặc trưng (297 dòng).

Chưa có điểm LightGBM. Các kiểm tra hiện tại ở cấp đặc trưng; kiểm tra thêm
vòng lặp dự báo và so sánh sáu cửa sổ validation khi làm các mục tiếp theo.

## 16. Kiểm tra rò rỉ dữ liệu (Tuần 3, mục 2)

Code: `src/evaluation/check_leakage.py`; kết quả:
`reports/leakage_checks.json`; tests ở `tests/test_features.py`.

- [Cách kiểm tra] Đổi doanh số và giá sau mốc train; bảng train phải giữ nguyên.
  Với mỗi mốc của sáu cửa sổ validation, đổi doanh số và giá sau mốc đó;
  đầu vào đã xóa đáp án phải giữ nguyên. Giá tương lai phải được giữ ở mức
  cuối cùng quan sát tại mốc, và ban đầu chỉ ngày đầu cửa sổ đủ đầu vào.
- [Cách kiểm tra] Điền dãy số giả thay dự báo, đối chiếu toàn bộ lag và trung
  bình trượt của 297 chuỗi × 28 ngày với phép tính độc lập chỉ dùng ngày trước
  ngày đích. Dãy giả này không được coi là dự báo hoặc kết quả thực nghiệm.
- [Phạm vi] Chỉ kiểm tra đặc trưng trên train và validation, không huấn luyện
  hoặc tính điểm test. Các bước mã hóa phân loại, fit mô hình và vòng lặp
  dự báo thực tế cần kiểm tra tiếp khi được triển khai.
- [Giả định giữ nguyên] Lịch sự kiện/SNAP biết trước tại mốc. Hạn chế chọn
  tập con bằng thống kê toàn giai đoạn vẫn còn; xem mục 15.
- [Đã kiểm chứng, chạy `python -m src.evaluation.check_leakage`] Bảng train
  391.610 dòng không đổi khi thay dữ liệu sau d_1605. Cả sáu cửa sổ validation
  vượt qua các kiểm tra, tổng cộng 49.896 dòng giả được đối chiếu lag và
  trung bình trượt. Chi tiết từng cửa sổ lưu trong file JSON nêu trên.

## 17. Ghi thí nghiệm với MLflow (Tuần 3, mục 3)

Code: `src/tracking.py`; cấu hình: `configs/tracking.toml`; hướng dẫn:
`docs/week3_mlflow.md`; tests: `tests/test_tracking.py`.

- [Quyết định] Chạy cục bộ: SQLite ở `mlruns/mlflow.db`, các file đính kèm ở
  `mlruns/artifacts/`. Thư mục này được Git bỏ qua; cấu hình và code được commit.
- [Quyết định] Experiment tên `week3-demand-forecasting`. Run kiểm tra
  `tracking-preflight` ghi các số đếm từ báo cáo kiểm tra rò rỉ đã lưu ở mục 2,
  cùng cấu hình, mã nguồn, phiên bản thư viện và thông tin Git.
- [Phạm vi] Số đếm kiểm tra không phải điểm dự báo. MAE/RMSSE sẽ ghi khi có
  mô hình và phép đo tương ứng. Mỗi lần chạy tạo run mới, giữ lịch sử cũ.
- [Đã kiểm chứng, chạy `python -m src.tracking`] Run được lưu với trạng thái
  `FINISHED`; đọc lại đúng 391.610 dòng train, 297 chuỗi, 21 đặc trưng,
  6 cửa sổ validation và 49.896 dòng dùng để kiểm tra bằng dãy giả.
- [Giới hạn] Lệnh ghi kiểm tra báo cáo có cấu hình khớp, không tự chạy lại
  phép kiểm tra rò rỉ. Nếu dữ liệu/code thay đổi phải tạo lại báo cáo trước.
- [Đã kiểm chứng, output và xác nhận của người thực hiện] Run
  `a569b14df9d649918fda5e430c9f2eba` có trạng thái `FINISHED`, đủ năm số đếm
  nêu trên và đã xuất hiện trong giao diện. Mục 3 hoàn thành.

## 18. Chuẩn bị đầu vào và cấu hình LightGBM (Tuần 3, mục 4)

Code do người thực hiện viết: `src/forecast/lightgbm_model.py`; tiến độ:
`docs/week3_lightgbm.md`.

- [Đã kiểm chứng, output của người thực hiện] Bước 4.1 tạo `X` có kích thước
  (391610, 21), `y` có kích thước (391610,), tám cột `category`, không còn cột
  `object`, không có giá trị thiếu và `sales` không nằm trong `X`.
- [Quyết định] Danh sách giá trị của tám cột phân loại lấy từ train đến
  d_1605 và giữ trong `category_levels`. Khi dự báo phải dùng lại danh sách
  này. Phần áp dụng và vòng lặp đã được kiểm tra ở bước 4.3.
- [Quyết định ban đầu] Bước 4.2 dùng một lần fit kiểm tra: regression L2,
  tối đa 100 cây, learning rate 0,05, tối đa 31 lá/cây, ít nhất 50 dòng/lá,
  random state 29, bốn luồng CPU. Đây là cấu hình khởi đầu đã fit thành công,
  chưa được chọn bằng độ chính xác validation; không phải cấu hình tối ưu
  hoặc tham số nghiệp vụ.
- [Đã kiểm chứng, output và xác nhận của người thực hiện] Run
  `97efae350d604f16b0b7418ae7cc27b4` có trạng thái `FINISHED`, 21 đặc trưng,
  100 vòng huấn luyện thực tế và đã xuất hiện trong giao diện MLflow.
- [Phạm vi] Regression L2 tối ưu lỗi bình phương trên từng dòng, khác với
  trung bình RMSSE tính từng chuỗi. Chưa có kết quả để kết luận ưu thế so
  với baseline. Dừng sớm bằng validation sẽ được triển khai sau lần fit
  kiểm tra và luồng dự báo 28 ngày; chưa đánh giá LightGBM trên test.
- [Quyết định ban đầu cho bước 4.3] Dự báo đệ quy giữ giá trị số
  thực, đặt dự báo âm về 0 giống baseline. Chỉ dùng danh sách nhóm học từ
  train; nhóm mới khi dự báo chuyển thành giá trị thiếu.
- [Đã kiểm chứng, output và xác nhận của người thực hiện] Run
  `a9ab59523715493da9a8415eb182ed5c` có trạng thái `FINISHED`, mô hình 100
  vòng học, dự báo 8.316 dòng × 4 cột cho 297 chuỗi, d_1606–d_1633;
  người thực hiện đã thấy kết quả trên MLflow. `tests/test_features.py`
  có 27 tests đạt; Ruff đạt sau khi sửa thụt lề/thứ tự import.
- [Phạm vi kiểm tra] Test vòng lặp dùng mô hình giả ghi lại đầu vào, kiểm tra
  ngày thứ 8 dùng dự báo ngày đầu làm lag 7; thay doanh số/giá sau mốc không
  đổi các đầu vào hoặc dự báo; dữ liệu gốc giữ nguyên.
- [Quyết định cho bước 4.4A] Chấm dự báo đã lưu bằng các hàm tuần 2,
  ghép đúng `id + day`, RMSSE chỉ dùng lịch sử đến mốc để tính mẫu số.
  Báo cả số chuỗi tính được RMSSE. Điểm một cửa sổ chưa được so trực tiếp với
  bảng baseline tổng hợp sáu cửa sổ; chưa dùng test hoặc chọn số vòng học.
- [Đã kiểm chứng, output của người thực hiện] Run chấm điểm
  `26e277e87f554fdca8ac6212ba943e3c`, nguồn dự báo
  `a9ab59523715493da9a8415eb182ed5c`, trạng thái `FINISHED`. Trên cửa sổ
  d_1606–d_1633 có đủ 297 chuỗi/RMSSE xác định: MAE trung bình/trung vị
  1,505456/0,998959; RMSE 1,889309/1,252549; sMAPE (%)
  124,540584/122,124075; RMSSE 0,714618/0,664843.
- [Lựa chọn ban đầu cho 4.4B] Học tối đa 500 vòng, chấm sau mỗi
  50 vòng, dừng sau 3 mốc không cải thiện RMSSE trung bình và giữ mô hình
  tốt nhất. Dùng cửa sổ validation đầu để lựa chọn; các số này chưa tối ưu.
  Điểm chọn mô hình có thể lạc quan; chưa thay thế đánh giá sáu cửa sổ/test.
- [Đã kiểm chứng, output người thực hiện và CSV lịch sử] Run lựa chọn
  `7f9a50c48080420ebd1eb805aa62249d` hoàn tất, đã kiểm tra 10 mốc 50–500 cây.
  RMSSE giảm ở mọi mốc; chọn 500 cây với RMSSE 0,696867361090941 trên cửa sổ
  đầu, lý do dừng `max_rounds`. Quy tắc chờ không cải thiện chưa kích hoạt.
- [Giới hạn] 500 tốt nhất trong phạm vi đã kiểm tra và nằm ở biên ngân sách;
  chưa kết luận tối ưu/hội tụ. Mục 4 hoàn thành ở phạm vi này, chưa đánh giá test.
- [Quyết định cho mục 5, chưa chạy] Giữ 500 cây và các tham số đã chọn;
  fit lại từ đầu trên lịch sử mở rộng tại mỗi mốc của sáu cửa sổ validation,
  cùng lịch refit như baseline. Chỉ dùng dữ liệu trước cửa sổ, học lại danh
  sách nhóm từ lịch sử được phép. Gộp điểm đúng thứ tự của tuần 2.


## 19. So sánh validation (Tuần 3, mục 5)

[Đã kiểm chứng, output người thực hiện] Run `08e87e3b435c4aa6a8cb5809d2ab07fb`: 6 cửa sổ, 49.896 dự báo, 8 cách; LightGBM refit RMSSE trung bình 0,694558, ETS 0,673912, moving average 28 ngày 0,677792. LightGBM xếp thứ ba theo thước chính. Chưa đánh giá test, chưa đo độ chắc chắn hoặc chi phí tồn kho. Cửa sổ đầu đã dùng lựa chọn số cây; điểm validation có thể lạc quan.

## 20. Importance (Tuần 3, mục 6)

[Đã kiểm chứng] Run `48344fac031d49f790ce767f5b20c8fe` phân tích sáu mô hình
của run so sánh, không huấn luyện lại. Gain chuẩn hóa riêng từng mô hình rồi
lấy trung bình đều; rolling mean 7 ngày đạt 84,9828%, giá trễ một ngày 2,6826%,
lag 14 ngày 2,4584%. Đây là importance trên train, không phải ảnh hưởng nhân quả
hoặc mức tăng độ chính xác. Độ lệch chuẩn qua sáu mô hình không phải khoảng
tin cậy. Mã, CSV, biểu đồ và các giới hạn xem `docs/week3_lightgbm.md`.

## 21. Dự báo phân vị (Tuần 4, mục 1–2)

- [Đã xác nhận] Người thực hiện trả lời đúng bài tập phân vị, pinball loss
  và coverage trong `docs/week4_quantiles.md`. Mục học khái niệm hoàn tất.
- [Lựa chọn kỹ thuật ban đầu] Học riêng q05/q50/q90/q95 bằng LightGBM
  quantile. Khoảng trung tâm có mức phủ danh nghĩa 90% dùng [q05, q95].
  Các mức này không phải mức đáp ứng đơn đã đạt từ mô phỏng.
- [Lựa chọn kỹ thuật ban đầu] Dự báo trực tiếp với một mô hình dùng chung
  các bước 1–28 cho mỗi phân vị. Có 23 đặc trưng: lịch sử/giá tại mốc,
  thông tin sản phẩm/cửa hàng, lịch của ngày đích và horizon. Không đưa
  dự báo hay nhãn thật sau mốc trở lại lịch sử trong một cửa sổ.
- [Lựa chọn giảm khối lượng tính toán] Mốc train cách nhau 28 ngày, lùi
  từ `train_end - horizon`; mỗi mốc chỉ dùng khi có đủ toàn bộ nhãn 28 ngày
  trước hoặc tại cutoff. Chưa thử khoảng cách khác. Lịch sử giữa mốc vẫn
  chồng lấn nên không coi mẫu độc lập.
- [Lựa chọn kỹ thuật ban đầu] 500 cây, learning rate 0,05, 31 lá, min child
  samples 50, seed 29, bốn luồng. Chưa tối ưu cho pinball loss hoặc dừng sớm.
- [Quy tắc xuất dự báo] Lưu cả giá trị gốc và giá trị đặt âm về 0, giữ số
  thực; chưa sửa đảo thứ tự phân vị. Giá tại mốc dùng cho mọi horizon.
- [Giới hạn] Cách tạo đầu vào/huấn luyện khác LightGBM điểm tuần 3, nên
  không quy mọi chênh lệch về sau cho riêng hàm mất mát phân vị.
- [Đã kiểm tra bảng đầu vào, chưa fit] Trên M5 có 387.856 dòng train,
  297 chuỗi, 56 mốc d_37–d_1577, 23 đặc trưng, không thiếu đầu vào train.
  Bảng dự báo đầu vào có 8.316 dòng cho d_1606–d_1633.
- [Đã xác nhận, output người thực hiện và artifact] Run
  `584609c2de6a466ba50a3c3c25329566` hoàn tất, đủ bốn mô hình, mỗi mô hình
  500 vòng, dự báo 8.316 dòng × 13 cột cho 297 chuỗi ở d_1606–d_1633.
  Người thực hiện thấy run trên UI. CSV cục bộ trùng artifact, không trùng
  khóa chuỗi/ngày. Run này chưa chấm validation hoặc dùng test.

## 22. Chấm phân vị cửa sổ đầu (Tuần 4, mục 3A)

- [Quy ước đánh giá] Chấm riêng raw và clipped; clipped là kết quả chính
  đã chọn từ trước. Không thêm hậu xử lý hoặc sắp xếp các phân vị.
- [Quy ước đánh giá] Coverage khoảng dùng q05 <= y <= q95. Đo riêng y <= q
  và y < q để nhìn ảnh hưởng giá trị trùng đầu mút. Tính riêng từng chuỗi
  rồi lấy trung bình đều/trung vị; lưu thêm kết quả theo horizon.
- [Quy ước đánh giá] Khoảng có q05 > q95 tính không phủ, vẫn nằm trong mẫu
  số coverage. Độ rộng chỉ tính trên khoảng có thứ tự đúng, ghi số khoảng
  và số chuỗi tính được; không thay độ rộng không xác định bằng 0.
- [Quy ước đánh giá] Đo crossing qua tất cả cặp phân vị kề nhau và riêng
  cặp đầu mút khoảng. Không xem coverage cao hơn 90% là tự động sai hoặc
  tự đặt một mức lệch đạt chuẩn; chưa suy ra tỷ lệ lượng hàng được đáp ứng.
- [Đã xác nhận, output và CSV/MLflow] Run chấm
  `1ad57f2967bc4c2f957c771f75c326e1` hoàn tất cho 8.316 quan sát. Clipped
  có coverage trung bình 95,658971%, độ rộng trung bình 6,075209 đơn vị,
  crossing 3,799904%, không có khoảng q05 > q95. Pinball trung bình
  q05/q50/q90/q95 lần lượt 0,116811 / 0,671014 / 0,434244 / 0,276341.
- [Đã kiểm tra file dự báo] q05 bằng 0 ở cả 8.316 dòng nên khoảng là
  [0, q95], coverage bằng coverage một phía q95. Không có quan sát dưới
  đầu dưới, 361 quan sát vượt đầu trên. Đây không phải bằng chứng q05 phù
  hợp mọi sản phẩm; 23/297 chuỗi có tỷ lệ y <= q05 dưới 5% trên 28 ngày.
- [Đã kiểm tra raw/clipped] Crossing giảm từ 530 xuống 316 quan sát khi
  đặt âm về 0; số khoảng sai đầu mút giảm 7 xuống 0. Bản raw có coverage
  95,574796%; quy tắc clipped đã chọn trước khi chấm.
- [Giới hạn] Mục 3A hoàn tất nhưng mới có một cửa sổ. Chưa có baseline
  phân vị hoặc kết quả phân vị trên đủ sáu cửa sổ/test; chưa suy ra lợi
  thế chi phí hay mức đáp ứng kho. Chi tiết ở `docs/week4_evaluation.md`.

## 23. Đánh giá sáu cửa sổ validation ở Tuần 4, mục 3B

- [Lựa chọn kỹ thuật] Dùng cấu hình hiệu lực đã lưu trong run mục 2 làm
  đầu vào cho 3B. Huấn luyện lại bốn phân vị ở cả sáu mốc, tổng cộng 24
  mô hình. Các mốc là d_1605, d_1633, d_1661, d_1689, d_1717, d_1745.
- [Quy tắc lịch sử] Mỗi lần fit dùng nhãn đã quan sát đến mốc. Lịch sử
  mở rộng sau mỗi cửa sổ và danh sách category được học lại tại mốc đó.
- [Quy ước gộp] Tính từng chuỗi/cửa sổ, lấy trung bình sáu cửa sổ cho
  từng chuỗi, sau đó lấy trung bình đều/trung vị qua các chuỗi. Ghi số
  cửa sổ xác định độ rộng và số chuỗi xác định từng thước đo gộp.
- [Đã xác nhận, output và CSV/MLflow] Run 3B
  `6677b9628294457fb1a3df04056875d1` hoàn tất, đủ 24 mô hình và 49.896
  dự báo. Coverage clipped trung bình 94,869328%, độ rộng 6,048985 đơn vị,
  crossing 4,753888%, q05 > q95 bằng 0%. Pinball trung bình q05/q50/q90/q95
  lần lượt 0,113422 / 0,704293 / 0,455200 / 0,295940.
- [Đã kiểm tra dự báo] q05 bằng 0 ở cả 49.896 dòng. Có 47.336 quan sát
  được phủ và 2.372 quan sát crossing trên validation.
- [Quy ước commit theo yêu cầu cập nhật] Commit bằng tiếng Anh khi hoàn
  thành mục lớn. Mục 3 gồm cả validation và test, với mốc commit sau 3C.

## 24. Biểu đồ dự báo ở Tuần 4, mục 4

- [Lựa chọn trình bày] Chọn ba chuỗi tại các vị trí gần 10%, 50%, 90%
  theo số bán trung bình trên train, tính từ lần bán đầu và loại ngày
  đóng cửa. Thêm chuỗi có độ phủ validation thấp nhất trong phần còn lại
  để chẩn đoán, ghi rõ căn cứ chọn sau khi xem kết quả.
- [Lựa chọn trình bày] Mỗi ảnh vẽ toàn bộ 168 ngày và phóng to cửa sổ đầu
  28 ngày, với số bán thật, q50, q90 và vùng q05–q95. Dùng các dự báo đã lưu.
- [Đã kiểm tra] Bốn ảnh xem thử trên M5 đã được kiểm tra trực quan. Run
  chính thức `acc89fc3c0174e42ab547c44f0bd7c9b` đã hoàn tất. Có đủ bốn
  PNG và hai CSV, output người thực hiện gửi đã được đối chiếu.

## 25. Đánh giá test ở Tuần 4, mục 3C

- [Chốt cấu hình] Dùng cấu hình hiệu lực của run validation
  `6677b9628294457fb1a3df04056875d1` cho test. Các tham số model, bộ đặc
  trưng, khoảng cách mốc và cách đặt âm về 0 được ghi lại trước khi fit.
- [Quy tắc lịch sử] Sáu mốc test là d_1773, d_1801, d_1829, d_1857,
  d_1885, d_1913. Lịch sử mở rộng theo các quan sát đã xảy ra, áp dụng
  cùng lịch refit của baseline và validation.
- [Quy ước ngày đóng cửa] Loại d_1792, tức 25/12/2015, khỏi thước đo theo
  giả định đã dùng. Dự kiến có 49.896 dự báo và 49.599 quan sát được chấm.
- [Quy ước gộp] Tính riêng từng chuỗi/cửa sổ rồi lấy trung bình sáu cửa
  sổ cho từng chuỗi. Giữ trọng số đều giữa cửa sổ 27 và 28 ngày được chấm.
- [Đã xác nhận, output và CSV/MLflow] Run test
  `6bb24de09d644f58bbaa63ab0a608ad2` hoàn tất, đủ 24 mô hình, 49.896 dự
  báo và 49.599 quan sát được chấm. Coverage clipped trung bình 94,285002%,
  độ rộng 6,146186 đơn vị, crossing 3,486585%, q05 > q95 bằng 0%.
  Pinball trung bình q05/q50/q90/q95 lần lượt 0,118901 / 0,751754 /
  0,481741 / 0,313974. q05 bằng 0 ở cả 49.896 dòng.
- [Tiến độ] Mục lớn 3 và 4 đã hoàn tất. Các số đã xác nhận được lưu cùng
  mã nguồn và hình để commit trước khi tiếp tục phân tích độ phủ ở mục 5.

## 26. Phân tích độ phủ ở Tuần 4, mục 5

- [Đã đo] Khoảng clipped q05–q95 có độ phủ macro 94,869328% validation,
  94,285002% test; chênh so với 90% là +4,869328 và +4,285002 điểm phần
  trăm. Có 15/297 và 27/297 chuỗi dưới 90% theo thứ tự hai tập.
- [Đã đo] Trên test có 46.764/49.599 quan sát được phủ. Tỷ lệ gộp trực
  tiếp 94,284159% khác nhẹ macro do cửa sổ đầu chấm 27 ngày, các cửa sổ
  khác 28 ngày. Báo cáo giữ cách gộp chính của mục 3.
- [Quy ước mô tả tự chọn] Chia ba nhóm bằng nhau, mỗi nhóm 99 chuỗi,
  theo số bán trung bình chỉ trên train; phá hòa bằng id. Trung bình
  dùng ngày mở cửa từ lần bán dương đầu. Không dùng thứ hạng toàn kỳ
  để chia nhóm trong phân tích này; không thay đổi tập con đã chọn.
- [Diễn giải] q05 clipped bằng 0 ở mọi dự báo, khiến độ phủ khoảng bằng
  tỷ lệ y <= q95. Số bán rời rạc và nhiều giá trị 0 giúp giải thích
  độ phủ khoảng vượt 90%; chưa chứng minh từng phân vị phù hợp.
- [Giới hạn] Chỉ mô tả dữ liệu đã lưu, không chỉnh cấu hình bằng test,
  không thêm ngưỡng “đạt chuẩn” tùy ý. Chưa có kết quả chi phí tồn kho
  hoặc mức đáp ứng lượng hàng. Xem `reports/week4_coverage.md`.

## 27. Tổng kết tuần 4 và Mốc 1

- [Đã xác nhận] Người thực hiện chạy lại phân tích độ phủ với hai run
  nguồn, gửi kết quả khớp và yêu cầu hoàn thành phần còn lại của tuần 4.
- [Đã chuẩn bị] `reports/week4_quantiles.md` tổng hợp thực nghiệm tuần 4;
  `reports/milestone1_summary.md` tổng hợp baseline, LightGBM và khoảng
  dự báo, kèm nội dung xin góp ý để người thực hiện gửi giảng viên.
- [Trạng thái bên ngoài] Chưa có xác nhận đã gửi hoặc nhận phản hồi của
  giảng viên. Không đánh dấu Mốc 1 đã gửi chỉ vì tài liệu đã chuẩn bị.
- [Giới hạn kết luận] Chưa có mô phỏng kho hay so sánh chi phí ở cùng
  mức đáp ứng; chưa tự chốt chi phí hoặc thời gian chờ cho tuần 5.

## 28. Mô phỏng một sản phẩm theo lost sales (Tuần 5, mục 2–3)

- [Đã xác nhận] Người thực hiện chọn **lost sales** ngày 17/11/2026.
  Phần nhu cầu chưa đáp ứng trong ngày được ghi là lượng bán mất của
  ngày đó. Nhu cầu của ngày tiếp theo là nhu cầu mới.
- [Giả định mô phỏng tự chọn] Phản ứng rời đi khi thiếu hàng là giả định
  của đồ án. Lý do chọn là có thể theo dõi lượng yêu cầu, lượng đáp ứng và
  lượng bán mất theo từng ngày trên dữ liệu doanh số M5 đã chọn.
- [Nguồn khái niệm] Lost sales và backorders được giải thích trong
  tài liệu của Paul A. Jensen. [Operations Research Models and Methods](https://utw11041.utweb.utexas.edu/ORMM/omie/computation/unit/invent_add/det_short.html)
- [Quy ước triển khai ban đầu] Mỗi phần tử đầu vào ứng với một ngày lịch
  liên tiếp. Đầu ngày nhận các đơn đến hạn, sau đó đáp ứng nhu cầu và
  ghi lượng bán mất. Cuối ngày đặt lượng hàng của ngày đó.
- [Giả định về thời gian] Đặt cuối ngày t, nhận đầu ngày t + L. L là số
  nguyên dương tính theo chênh lệch chỉ số ngày. Ví dụ L = 1 thì đơn đặt
  cuối ngày 1 nhận đầu ngày 2. Cách đếm này được chọn để biểu diễn rõ
  thời điểm nhận hàng trong mô hình tổng hợp theo ngày.
- [Giả định đơn vị] Nhu cầu, tồn kho, lượng đặt và lượng nhận là số
  nguyên không âm theo đơn vị hàng. Lượng đặt từ dự báo số thực sẽ cần
  quy tắc chuyển sang đơn vị nguyên khi xây chính sách đặt hàng.
- [Quy ước trạng thái ban đầu] Người gọi truyền tồn trước lần nhận hàng
  đầu tiên và các đơn đã đặt, theo ngày đến và tổng lượng đến ngày đó.
  Giá trị tồn và L cần truyền rõ trong mỗi lần chạy.
- [Quy ước cuối kỳ] Giữ các đơn về sau ngày cuối trong kết quả để kiểm
  tra và có thể tiếp tục mô phỏng. Các cột hàng đang về và vị thế tồn
  kho trong nhật ký được ghi sau quyết định đặt hàng cuối ngày.
- [Phạm vi mục 3] Lượng đặt được truyền dưới dạng lịch đặt sẵn để kiểm
  tra phép tính. Ví dụ chạy module dùng 5 ngày tự đặt, tồn ban đầu 5,
  L = 2 và các đơn giả định. Đây là dữ liệu minh họa để kiểm tra code.
  Xử lý lịch đóng cửa M5 được ghi ở mục 30. Giá trị L và tồn khởi đầu
  của lần chạy M5 được lưu trong `run_info.json`.

- [Đã kiểm tra cục bộ] Ví dụ tính tay cho tổng đáp ứng 18, bán mất 2,
  tồn cuối kỳ 3, còn đơn 4 đơn vị về ngày 6. Kiểm tra thêm 100 kịch bản
  số nguyên, 16 ca đầu vào sai và đầu vào từ 28 ngày validation của
  một chuỗi M5. Người thực hiện đã gửi output ví dụ khớp toàn bộ kết quả
  và xác nhận chuyển sang mục 4.

Code ở `src/simulation/inventory.py`. Hướng dẫn đầu vào, đầu ra và
trạng thái kiểm tra ở [tài liệu tuần 5](week5_simulation.md).

## 29. Giao diện chính sách đặt hàng (Tuần 5, mục 4)

- [Quy ước triển khai] Chính sách nhận trạng thái cuối ngày sau bán và
  trước đặt hàng, trả về lượng đặt nguyên không âm. Trạng thái chứa
  tồn hiện tại, các đơn đã đặt còn đang về, thời gian chờ và lịch sử
  nhu cầu đến hết ngày quyết định.
- [Giả định quan sát] Lịch sử nhu cầu dùng doanh số M5 gốc theo giả định
  doanh số đại diện nhu cầu. Chính sách được quan sát đầy đủ các lượng
  này sau từng ngày, kể cả phần vượt khả năng đáp ứng của kho mô phỏng.
  Quy ước này cần được giữ khi xây cách đặt theo thống kê lịch sử.
- [Quy ước trạng thái] Vị thế truyền cho chính sách được tính trước đơn
  mới hôm nay. Vị thế trong nhật ký ngày được ghi sau khi đặt đơn mới.
- [Ví dụ giả định] Hàm minh họa đặt `max(10 - inventory_position, 0)`.
  Mức 10 được tự chọn để kiểm tra giao diện gọi hàm, chưa được hiệu chỉnh
  theo mức đáp ứng hoặc chi phí. Các số đầu vào của demo vẫn là giả định.
- [Đã xác nhận] Output demo mục 4 do người thực hiện gửi khớp toàn bộ
  lượng đặt, tồn, bán mất và các đơn còn đang về. Người thực hiện yêu cầu
  commit mục 4 rồi chuyển sang mục 5.

## 30. Chạy một chuỗi M5 và vẽ tồn kho (Tuần 5, mục 6)

- [Lựa chọn minh họa] Dùng `FOODS_2_148_WI_1_evaluation`, chuỗi ở vị trí
  mức bán giữa theo train đã dùng trong biểu đồ tuần 4. Giữ lựa chọn đó
  trước khi chạy mô phỏng. Đây là ví dụ một chuỗi trong tập con đã cố định.
- [Phạm vi] Cửa sổ validation đầu d_1606–d_1633, ngày 22/06–19/07/2015.
  Tham số demo được chốt từ train đến d_1605.
- [Giả định vận hành] L = 3 ngày lịch, nhà cung cấp giao đủ lượng đã đặt,
  hàng nhận đầu ngày t + L. Đây là lựa chọn cho demo.
- [Quy tắc minh họa] Mức đặt tới cố định bằng
  `ceil(trung bình ngày mở cửa của 28 ngày train gần nhất * (L + 1))`.
  Cuối mỗi ngày mở cửa, đặt `max(mức đặt tới - vị thế tồn kho, 0)`.
  Công thức và cửa sổ 28 ngày là lựa chọn để chạy ví dụ, chưa được hiệu
  chỉnh theo mức đáp ứng hoặc chi phí.
- [Đã đo trên train] d_1578–d_1605 có 28 ngày mở cửa, số bán trung bình
  1 đơn vị/ngày, nên mức đặt tới của lần chạy này là 4 đơn vị.
- [Giả định trạng thái ban đầu] Tồn ban đầu bằng mức đặt tới, tức 4 đơn
  vị cho cấu hình mặc định, danh sách đơn đang về ban đầu rỗng.
- [Giả định ngày đóng cửa] Giữ đủ ngày lịch khi chạy, đặt nhu cầu bằng 0
  và dừng xét đặt thêm vào 25/12. Các đơn đến hạn vẫn nhận bình thường,
  thời gian chờ tiếp tục đếm theo ngày lịch. Đây là quy ước mô phỏng tự
  chọn. Cửa sổ mặc định của demo có 0 ngày đóng cửa.
- [Nguồn số liệu] `observed_sales` giữ số bán M5 gốc. Cột `demand` là nhu
  cầu được dùng trong mô phỏng sau quy tắc đóng cửa. Lượng đáp ứng, bán
  mất và tồn là kết quả mô phỏng theo các giả định.
- [Đã chạy cục bộ] Tổng nhu cầu 19, đáp ứng 19, bán mất 0, tồn cuối kỳ
  1 đơn vị, còn đơn 2 đơn vị đến d_1635 và 1 đơn vị đến d_1636.
  Kết quả này thuộc một chuỗi, một cửa sổ và cấu hình demo.
- [Tái tạo] Cấu hình ở `configs/inventory_demo.toml`, code ở
  `src/simulation/run_demo.py`. Mỗi lần chạy ghi thư mục riêng gồm
  `daily.csv`, `inventory.png`, `run_info.json`, lưu tham số và tổng lượng
  để đối chiếu.
- [Đã xác nhận] Người thực hiện gửi output của lần chạy
  `d38860b57d5740e3b2ad561ed53dd68f`, có số liệu khớp CSV/JSON và biểu
  đồ đã kiểm tra. Lệnh `python -m pytest` đạt 190 tests, cùng một cảnh
  báo deprecation MLflow đã có. Người thực hiện yêu cầu sang mục 7.

## 31. Tổng kết tuần 5

- [Đã xác nhận] Mục 6 đã đối chiếu output, CSV, JSON và biểu đồ của
  lần chạy người thực hiện. Commit mục 6 là `c4074e4`.
- [Đã hoàn thành] Báo cáo tuần 5 tổng hợp bộ mô phỏng, giả định, cấu
  hình và kết quả của lần chạy đã xác nhận. Cả bảy đầu mục tuần 5 hoàn
  tất theo yêu cầu người thực hiện.
- [Phạm vi diễn giải] Kết quả thuộc một chuỗi, một cửa sổ 28 ngày và
  cấu hình minh họa. Đánh giá chi phí, hiệu chỉnh mức đáp ứng và so sánh
  các cách đặt hàng được thực hiện trong các bước tiếp theo.

[Báo cáo tuần 5](../reports/week5_simulation.md)

## 32. Chi phí lưu kho theo tỷ lệ giá trị hàng (Tuần 6, mục 1)

- [Nguồn công thức] Oracle Replenishment Planning tính annual carrying
  cost bằng carrying cost percentage nhân standard cost. Nguồn hỗ trợ
  công thức, không xác nhận tỷ lệ chi phí của Walmart.
  [Tài liệu Oracle](https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/25c/faurp/how-eoq-is-calculated-in-oracle-replenishment-planning.html)
  (đọc ngày 17/11/2026).
- [Giả định khởi đầu] `annual_holding_rate = 0.20` (20%/năm). Mức tự chọn
  để bắt đầu, không phải thống kê ngành; thay đổi trong phân tích độ nhạy.
- [Giả định định giá] Dùng giá bán M5 `sell_price` (USD) đại diện giá trị
  một đơn vị tồn kho vì không có giá nhập. Không suy ra giá vốn bằng một
  biên lợi nhuận tự đoán. Chi phí kết quả là chi phí mô phỏng theo giá
  đại diện, không phải chi phí thật của doanh nghiệp.
- [Quy tắc giá] Mỗi chuỗi dùng đúng giá tại mốc trước kỳ mô phỏng, giữ
  cố định trong kỳ và dùng chung cho mọi chính sách. Validation dùng
  d_1605; test về sau dùng d_1773. Thiếu/trùng/giá không hợp lệ tại mốc
  thì báo lỗi, không bù bằng giá tương lai hoặc giá chuỗi khác.
- [Quy ước ngày] `days_per_year = 365`, tính theo ngày lịch cố định kể
  cả năm nhuận. Hệ số ngày bằng `unit_value * annual_holding_rate / 365`.
  Không làm tròn hệ số trước khi tính tổng.
- [Quy ước cho mục 6] Chi phí ngày bằng tồn cuối ngày nhân hệ số ngày;
  tính cả ngày đóng cửa khi còn tồn, không tính hàng đang về. Tồn cuối
  ngày là đại diện tự chọn vì không có thời điểm giao dịch trong ngày.
  Hàng nhận và bán hết cùng ngày không chịu phí theo xấp xỉ này.
- [Đã xác nhận bằng output người thực hiện] Chuỗi demo tuần 5 có giá tại
  d_1605 bằng 2,68 USD. Với cấu hình trên, hệ số năm bằng 0,536 USD/đơn
  vị/năm và hệ số ngày xấp xỉ 0,001468493151 USD/đơn vị/ngày.
- [Đã kiểm tra] Output người thực hiện khớp các hệ số tham chiếu, 20 tests
  mới đạt và toàn repo đạt `210 passed, 1 warning in 23.66s`. Cảnh báo
  deprecation từ SQLAlchemy trong MLflow đã có từ trước.
- [Phạm vi] Mục 1 bổ sung cấu hình, định giá tại mốc và hệ số ngày. Hàm
  tổng hợp chi phí/mức đáp ứng theo nhật ký thuộc mục 6 của tuần này.

[Hướng dẫn và tiến độ tuần 6](week6_costs_and_policies.md)

## 33. Mức đáp ứng theo lượng hàng (Tuần 6, mục 2)

- [Định nghĩa] Dùng unit fill rate bằng tổng lượng đáp ứng ngay chia tổng
  lượng nhu cầu. Với lost sales, bằng `1 - tổng lost_sales / tổng demand`
  khi mẫu số dương. Không diễn giải thành tỷ lệ lượt khách hoặc đơn hàng
  được giao đủ. [Nguồn khái niệm: Rossetti, mục 1.6.2.2](https://rossetti.github.io/RossettiInventoryBook/01-Chapter1.html#fill-rates)
  (đọc ngày 17/11/2026).
- [Lựa chọn thí nghiệm đã xác nhận] Mục tiêu chính 95%; lưới khảo sát
  90%, 95%, 98%. Các số này là tự chọn, không phải yêu cầu đo từ Walmart.
  Lưu ở `configs/inventory_service.toml`.
- [Đã đối chiếu] Người thực hiện gửi output `tomllib` khớp metric và ba
  mức cấu hình, xác nhận và yêu cầu chuyển sang mục 3. Chưa coi các mục
  tiêu này là mức thực tế đã đạt trên M5.
- [Quy tắc đánh giá] Tính riêng từng chuỗi trên toàn kỳ bằng tỷ lệ tổng
  lượng. Tổng nhu cầu 0 thì mức đáp ứng không xác định, không gán 100%.
  Không lấy trung bình tỷ lệ ngày/cửa sổ thay tỷ lệ tổng lượng.
- [Quy tắc lựa chọn] Chọn tham số bằng validation, điều kiện đạt là tỷ lệ
  thực tế >= mục tiêu trước làm tròn. Không có ứng viên đạt thì báo rõ,
  không tự bỏ chuỗi. Giữ cấu hình khi đánh giá test.
- [Giới hạn so sánh] Cùng vượt một ngưỡng mục tiêu chưa bảo đảm mức thực
  tế bằng nhau. Cần báo tỷ lệ thực tế cạnh chi phí và kiểm tra khi hiệu
  chỉnh chính sách. q95 và coverage không phải unit fill rate 95%.
- [Giả định mô hình chi phí] Dùng ràng buộc đáp ứng thay việc đoán tiền
  phạt thiếu hàng; vẫn báo lượng bán mất. Thành phần chi phí được bao
  gồm và hàm tổng hợp thuộc mục 6.

## 34. Điểm đặt hàng cố định, xét cuối ngày (Tuần 6, mục 3)

- [Nguồn khái niệm] Kết hợp điểm đặt hàng với lượng đặt cố định; xét vị
  thế gồm hàng có sẵn và hàng đang về. [Oracle, Policy Assignment Sets](https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/25c/faurp/policy-assignment-sets.html)
  (đọc ngày 17/11/2026).
- [Quy ước đồ án] Biến thể (r,Q) xét một lần cuối mỗi ngày mở cửa, đặt
  đúng Q nếu vị thế trước đặt <= r, còn lại đặt 0. Mỗi ngày chỉ một lô,
  kể cả khi sau đặt vị thế vẫn chưa vượt r. Không gọi đây là mô hình
  xét liên tục từng giao dịch. r,Q là các số nguyên, r >= 0 và Q >= 1.
- [Quy tắc tham số] r,Q giữ cố định trong một lần chạy mỗi chuỗi, không
  cập nhật từ lịch sử trong kỳ. Các mục tiếp theo sẽ chọn tham số riêng
  theo chuỗi bằng validation; không chọn bằng test.
- [Ngày đóng cửa] Nhận danh sách chỉ số ngày tuyệt đối để dừng đặt mới.
  Bộ nối M5 vẫn đặt nhu cầu về 0, simulator vẫn nhận hàng và đếm ngày
  lịch theo quy ước tuần 5. Một ngày nhu cầu 0 không tự coi là đóng cửa.
- [Giả định ví dụ] Nhu cầu `[3, 4, 2, 7, 3]`, tồn đầu 7, L = 2, r = 4,
  Q = 6 và không có đơn đầu kỳ là số tự đặt để tính tay. Chưa hiệu chỉnh
  tham số hoặc trạng thái đầu để so sánh chính sách trên M5.
- [Đã xác nhận bằng output người thực hiện] Demo cho lượng đặt `[6, 0, 6, 0, 6]`,
  tổng nhu cầu 19, đáp ứng 16, bán mất 3, tồn cuối 3 và 6 đơn vị đang
  về vào ngày 7. Có 23 ca test mới đạt, Ruff đạt trên code và test mới.
  Toàn repo đạt 233 tests; còn hai cảnh báo MLflow và quyền ghi cache
  pytest của tài khoản sandbox đã có từ trước.
- [Đã đối chiếu] Người thực hiện gửi demo khớp nhật ký tính tay,
  `23 passed in 0.06s` và `233 passed, 1 warning in 28.09s`, xác nhận
  "ok nhé". Cảnh báo còn lại là deprecation SQLAlchemy trong MLflow.

[Hướng dẫn mục 3 và lệnh đối chiếu](week6_costs_and_policies.md)

## 35. Chính sách (s,S) từ thống kê lịch sử (Tuần 6, mục 4)

- [Quy tắc đặt] Cuối ngày mở cửa, nếu vị thế trước đặt <= s thì đặt
  S - vị thế, còn lại đặt 0; S > s >= 0, đơn vị nguyên. Dừng đặt khi
  đóng cửa, vẫn nhận đơn và đếm ngày. [Nguồn khái niệm min-max: Oracle](https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/25c/faurp/examples-of-replenishment-orders-for-different-policy-types.html)
  (đọc ngày 17/11/2026).
- [Ước lượng thử nghiệm] Lấy W ngày lịch gần nhất kết thúc tại mốc, tính
  trung bình mu_L và độ lệch chuẩn mẫu sigma_L của các tổng L ngày chồng
  lấn. `s = ceil(mu_L + k * sigma_L)`. Khoảng cách
  `gap = max(1, ceil(mean_daily * order_cover_days))`; `S = s + gap`.
  Đây là quy tắc chọn tham số của đồ án, chưa chứng minh tối ưu hoặc
  bảo đảm mức đáp ứng. k không được diễn giải thành unit fill rate.
- [Giả định khởi đầu] W = 56, k = 1, số ngày bù = 7, lưu tại
  `configs/inventory_historical.toml`. Số ngày bù và khoảng cách tối thiểu
  1 là tự chọn; kể cả lịch sử gần đây toàn 0 thì khoảng cách vẫn là 1.
  Không coi đó là nhu cầu dương đã được quan sát.
- [Giới hạn thống kê] Ước lượng trực tiếp tổng L ngày, không dùng công
  thức cộng độ lệch chuẩn với giả định ngày độc lập. Các tổng chồng lấn
  vẫn tương quan; không xem chúng là mẫu độc lập để suy ra độ chắc chắn.
  Dự phòng trước làm tròn là k * sigma_L; làm tròn lên có thể tăng thêm
  chênh lệch ngưỡng so với mu_L.
- [Dữ liệu] Chỉ đọc đến `origin_day`, chỉ một chuỗi, đủ ngày lịch, chuỗi
  đã bán từ trước hoặc tại đầu cửa sổ. Ngày đóng cửa trong lịch sử có
  nhu cầu 0 và giữ lại khi tính tổng L ngày lẫn trung bình ngày.
- [Cập nhật] Chính sách bất biến giữa các lần fit. Khi ghép chạy nhiều
  chuỗi, thống kê lịch sử và đầu vào dự báo cùng cập nhật theo ngày;
  học lại mô hình dự báo theo các mốc 28 ngày. Giữ trạng thái kho qua các mốc.
  Đổi L phải tính lại thống kê. Chưa hiệu chỉnh tham số bằng validation.
- [Đã xác nhận bằng output người thực hiện] Ví dụ lịch sử `[1,1,3,3]`, L = 2,
  k = 1, số ngày bù = 3 cho s = 6, S = 12. Nhu cầu d_5–d_9 là
  `[3,4,2,7,3]`, tồn đầu 7, không có đơn đầu kỳ: đặt `[8,0,6,6,0]`,
  đáp ứng 18/19, bán mất 1, tồn cuối 3, còn đơn 6 đơn vị về d_10.
- [Đã đo trên train M5] Chuỗi demo, d_1550–d_1605, L = 3: trung bình
  ngày 0,964286, 54 tổng ba ngày có trung bình 2,851852 và độ lệch chuẩn
  mẫu 2,301824. Cấu hình khởi đầu cho s = 6, S = 13. Đây là bước tính
  ngưỡng trên train; chưa là kết quả mô phỏng đáp ứng hoặc chi phí.
- [Kiểm thử cục bộ] 38 tests mới và 23 tests cách 1 đạt. Toàn repo đạt
  271 tests, Ruff đạt; còn hai cảnh báo MLflow và quyền cache pytest
  của tài khoản sandbox đã có từ trước.
- [Đã đối chiếu] Người thực hiện gửi hai demo khớp tham chiếu,
  `38 passed in 0.27s`, `271 passed, 1 warning in 20.69s` và xác nhận
  chuyển tiếp. Mục 4 chốt code đúng theo quy tắc, chưa chốt tham số tốt.
- [Lịch hiệu chỉnh] Hiệu chỉnh tham số chính sách bằng validation ở
  mục 7–9 tuần 6 sau khi có đủ ba cách và hàm đo. Giữ tham số khi đánh
  giá test. Không coi tỷ lệ chi phí lưu kho hoặc L là thông tin học được
  từ doanh số; khảo sát các giả định này trong phân tích độ nhạy tuần 9.

[Hướng dẫn mục 4, nguồn tham khảo và lệnh đối chiếu](week6_costs_and_policies.md)

## 36. Đặt theo phân vị tổng nhu cầu (Tuần 6, mục 5)

- [Đích học mới] LightGBM học trực tiếp tổng nhu cầu o+1..o+h, với nhãn
  kết thúc trước hoặc tại mốc fit. Không cộng các phân vị từng ngày từ
  tuần 4 thành phân vị của tổng. Ngày đóng cửa góp 0, giữ lịch.
- [Giả định khởi đầu] L = 3, số ngày bù = 7, mức chọn 0,95; học các mức
  0,50/0,90/0,95 và hai độ dài 3/10 ngày. Cấu hình 500 cây, seed 29 là
  khởi đầu chưa tối ưu cho đích tổng. Lưu `configs/inventory_quantile.toml`.
- [Quy tắc điều khiển thử nghiệm] `s_t = ceil(Q_tau(t,L))`,
  `S_t = max(s_t + 1, ceil(Q_tau(t,L+cover)))`. Vị thế <= s_t thì đặt
  S_t - vị thế, ngày đóng cửa không đặt. Quy tắc chưa bảo đảm unit fill
  rate hoặc tối ưu chi phí; cần hiệu chỉnh validation.
- [Quy tắc thời gian] Ngày quyết định t dùng dự báo có origin đúng t,
  mốc fit <= t; thiếu dự báo báo lỗi, không lấy ngày tương lai. Đầu vào
  mỗi ngày dùng nhu cầu đã biết theo giả định quan sát đầy đủ ở tuần 5.
  Khi chạy nhiều chuỗi, thống kê cách 2 cập nhật cùng lịch thông tin;
  học lại mô hình dự kiến mỗi 28 ngày, giữ tồn và pipeline qua các mốc.
- [Hậu xử lý mới] Chỉ với mô hình tổng: đặt số âm về 0, sắp thứ tự các
  phân vị trên lưới đang học, giữ cột raw và cờ quantile_rearranged.
  [Tham khảo ý tưởng xử lý crossing bằng rearrangement](https://arxiv.org/abs/0704.3649).
  Không coi bước này là bảo đảm độ phủ hoặc mức đáp ứng. Không sửa lại
  kết quả dự báo từng ngày tuần 4. Điều chỉnh độ dài dài hơn và khoảng
  cách S > s được ghi bằng horizon_crossing và minimum_gap_applied.
- [Đã chạy cục bộ, chờ xác nhận] Run `8b45a29fb4a04e17837cdcf78858e62b`
  học 27.962 dòng đến d_1605, dự báo 594 dòng/297 chuỗi tại cuối d_1606,
  hai độ dài 3/10. Có 100 dòng crossing trước sửa và 0 sau sửa, giữ raw.
  Chuỗi demo có phân vị sau xử lý 7,123869 và 16,516254, suy ra s = 8,
  S = 17. Đây mới là preview ngưỡng, chưa mô phỏng đánh giá toàn kỳ.
- [Phạm vi kiểm chứng] Nhãn tổng, mốc fit/nguồn dự báo, bước ghép chính
  sách và lưu mô hình được kiểm tra. Độ phủ/pinball của mô hình tổng và
  tham số vận hành cần đánh giá ngoài mẫu; không tái dùng điểm tuần 4.
  Khi chấm dự báo tổng để hiệu chỉnh trên validation, chỉ dùng các tổng
  kết thúc trong validation, không dùng nhãn test ở đoạn vượt ranh giới.
- [Kiểm thử cục bộ] 33 tests mới và toàn repo 304 tests đạt, Ruff đạt.
  CSV sau xử lý có 594 dòng/14 cột, không trùng khóa; đã đối chiếu cờ
  sửa 100 dòng và 0 crossing sau sửa với metadata của run.
- [Đã xác nhận] Người thực hiện gửi hai demo khớp, `33 passed, 1 warning
  in 9.28s`, `304 passed, 1 warning in 23.71s` và xác nhận chuyển tiếp.
  Run `9a25efd955564d1e84fe93fc31e68918` của người thực hiện FINISHED;
  CSV dự báo, CSV ngưỡng preview và metadata khớp nguồn cục bộ đã kiểm tra.
  Mục 5 chốt triển khai đúng quy tắc, chưa chốt tham số đạt 95%.

[Hướng dẫn mục 5 và lệnh đối chiếu](week6_costs_and_policies.md)

## 37. Hàm đo chi phí và mức đáp ứng (Tuần 6, mục 6)

- [Chi phí] Lưu kho bằng tổng tồn cuối ngày nhân hệ số ngày, gồm cả
  ngày đóng cửa, không tính hàng đang về. Phí đặt tùy chọn bằng số lần
  có đơn đặt dương trong kỳ nhân phí cố định mỗi lần. Đơn về sau kỳ vẫn chịu
  phí nếu đặt trong kỳ; nhận đơn đã đặt trước kỳ không tạo phí đặt mới.
- [Giả định phạm vi] Thêm fixed_cost_per_order = 0 USD vào cấu hình.
  Giá trị này nghĩa là chưa mô hình hóa phí đặt trong trường hợp cơ sở,
  không phải đo được đặt miễn phí. Tổng mô hình chỉ gồm lưu kho và khoản
  đặt đang bật; nhãn holding_only hoặc holding_plus_ordering ghi rõ.
  Không bao gồm mua hàng, lợi nhuận hoặc tiền phạt thiếu hàng.
- [Nguồn khái niệm] Phí cố định mỗi lần đặt tham khảo
  [Oracle, General Planning, Cost](https://docs.oracle.com/cd/E26401_01/doc.122/e48820/T291651T427992.htm),
  đọc ngày 17/11/2026. Nếu bật phí dương, một lần là một SKU–cửa hàng
  đặt trong một ngày; chưa gộp nhiều SKU thành đơn mua nhà cung cấp.
- [Mẫu số] Unit fill rate là tổng fulfilled/tổng demand, mẫu số 0 thì
  không xác định, lưu null; trạng thái đạt mục tiêu cũng null. Không
  làm tròn trước khi so với mục tiêu. Chi phí và số đếm vẫn báo đầy đủ.
- [Định nghĩa ngày thiếu của đồ án] Stockout day là ngày có lost_sales
  > 0, chia số ngày mở cửa. Không coi đóng kho với tồn 0 hoặc bán vừa
  hết đủ nhu cầu là ngày thiếu. Báo thêm tỷ lệ trên ngày nhu cầu dương;
  mẫu số của tỷ lệ nào bằng 0 thì tỷ lệ đó null.
- [Kiểm tra nhật ký] Một chuỗi, ngày liền mạch, bảo toàn hàng/tồn/
  pipeline/đáp ứng, ngày đóng cửa không có nhu cầu hoặc đặt mới. Nếu
  chưa có cờ đóng cửa thì nhật ký được hiểu là tất cả ngày mở cửa;
  adapter M5 phải cung cấp cờ theo lịch.
- [Giới hạn độ nhạy] Nếu chỉ giữ hàng với tỷ lệ chung dương, cùng giá
  và nhật ký, nhân tỷ lệ nhân mọi chi phí như nhau và không đổi thứ hạng.
  Cần nêu giới hạn này ở tuần 9; kịch bản phí đặt dương hoặc trọng số
  khác theo sản phẩm, L và mục tiêu cần ghi riêng là giả định đã chốt.
- [Đã xác nhận bằng output người thực hiện] Ví dụ tự đặt có 13 đơn vị-ngày,
  giá trị 10 USD, tỷ lệ 20%, D=365, cho chi phí 26/365 USD, fill rate
  18/19, không đạt 95%, một ngày thiếu trên năm ngày mở cửa. Nhật ký
  M5 tuần 5 có 59 đơn vị-ngày, giá 2,68 USD, cho 0,086641095890 USD;
  đáp ứng 19/19, 0 ngày thiếu trên 28 ngày mở cửa, đạt ngưỡng của demo.
- [Kiểm thử] 41 tests mới đạt, toàn repo 345 tests đạt, Ruff đạt; còn
  hai cảnh báo MLflow và quyền cache pytest trong sandbox đã có từ trước.
  Mục 7 sẽ dùng hàm đo này để hiệu chỉnh, chưa chốt tham số từ các demo.
- [Đã đối chiếu] Người thực hiện gửi hai ví dụ khớp, `41 passed in 0.28s`
  và `345 passed, 1 warning in 24.12s`. Hai bộ CSV/JSON người thực hiện
  khớp tham chiếu. Mục 6 hoàn tất phần hàm đo, chuyển sang hiệu chỉnh.

[Hướng dẫn mục 6 và lệnh đối chiếu](week6_costs_and_policies.md)

## 38. Hiệu chỉnh chính sách bằng validation (Tuần 6, mục 7)

- [Giao thức tự chọn, chốt trước khi chạy] Toàn bộ 297 chuỗi, 168 ngày
  validation, L = 3, tỷ lệ lưu kho 20%, phí đặt chưa đưa vào. Giá cố định
  tại d_1605, mục tiêu 95%. Không đánh giá hoặc chọn tham số bằng test.
- [Trạng thái đầu giả định] Cùng tồn đầu cho mỗi chuỗi ở mọi cấu hình:
  ceil(mean_daily_train56 * (L+7) + 2 * std_L_train56), không có đơn đầu
  kỳ. Mọi lượng tính từ train; giữ tồn và pipeline liên tục cả 168 ngày.
- [Lưới] Cố định và lịch sử: W = 28/56/112, k = 0/1/2/4, số ngày bù
  1/3/7, mỗi cách 36 tổ hợp. Cách cố định chốt r và Q từ train; cách
  lịch sử cập nhật thống kê mỗi ngày. Phân vị: tau = 0,50/0,90/0,95,
  số ngày bù 1/3/7, hệ số ngưỡng 0,50/1/1,50/2, tổng 36. Hệ số ngưỡng
  không được diễn giải thành thay đổi mức xác suất của phân vị.
- [Dự báo] Học tổng cho 3/4/6/10 ngày, ba mức phân vị, cùng cấu hình
  mô hình đã chốt; học lại 28 ngày/lần. Dự báo/ngưỡng dùng thông tin
  tới ngày quyết định theo giả định quan sát đầy đủ nhu cầu đã có.
- [Lựa chọn] Chi phí nhỏ nhất trong các ứng viên đạt; phá hòa bằng mức
  đáp ứng thấp hơn vẫn đạt, ít đơn hơn, rồi mã. Không có ứng viên đạt
  giữ no_feasible_candidate, không có nhu cầu giữ no_demand và chi phí
  của ứng viên rẻ nhất, nhưng không tính là đạt. Không tự nới lưới sau
  kết quả. Đây chỉ là tối ưu trong phạm vi lưới, không phải toàn cục.
- [Kiểm tra] Phép tính theo lô so với simulator gốc bằng tests; mọi
  cấu hình được lưu chạy lại với simulator gốc và hàm đo. Đầu vào dự
  báo theo lô được đối chiếu với cách tạo từng mốc cũ và kiểm tra không
  bị ảnh hưởng bởi quan sát tương lai. Cache kiểm tra dữ liệu/code/
  tham số/phiên bản thư viện và checksum, không mặc định tái dùng.
- [Đã chạy cục bộ] Run `68854edd7dbf47369ec6095d15b041af`
  và lần cache `4945f6a2f95b4e43b40085fd7983886f` có cùng bảng ứng viên,
  lựa chọn và nhật ký. Nguồn dự báo `5dd90c9771d04ec29807af99957d1e57`.
  Có 32.076 lượt, 891 dòng trạng thái, 858 đường đi được đối chiếu khớp.
  Số chuỗi có ứng viên đạt: 270/279/291; sáu chuỗi không có nhu cầu.
- [Giới hạn diễn giải] Nhóm cùng khả thi có 270 chuỗi; mức đáp ứng
  thực tế giữa các cách còn khác, chênh trong mỗi chuỗi trung bình
  khoảng 1,53 điểm phần trăm. Chi phí trung bình cả kỳ trên nhóm chung
  khoảng 2,374788 / 2,448050 / 2,600599 USD, chưa cho ưu thế chi phí
  phân vị. Không coi kết quả validation đã dùng chọn là kết quả test.
- [Chẩn đoán dự báo] Chỉ chấm các tổng kết thúc trong validation;
  6.831 dự báo vượt ranh giới không dùng nhãn test để chấm. Các tổng
  chồng lấn không độc lập; sửa crossing chưa bảo đảm hiệu chỉnh xác suất.
- [Đã xác nhận] Run người thực hiện `6be854e71682474087dd3a4cb24f825b`
  FINISHED, mọi bảng và nhật ký khớp tham chiếu. Kiểm thử liên quan 48
  passed (9,58 giây); toàn repo 360 passed (27,93 giây), một cảnh báo
  deprecation MLflow. Mục 7 hoàn tất, giữ nguyên lưới và giả định đã ghi.

[Giao thức, kết quả và cách chạy mục 7](week6_calibration.md)

## 39. Kiểm tra mục tiêu đáp ứng và chi phí (Tuần 6, mục 8)

- [Giao thức] Tái chọn trên cùng 32.076 kết quả validation của run đã
  xác nhận `6be854e71682474087dd3a4cb24f825b`, cho mục tiêu 90%/95%/98%
  đã chốt ở mục 2. Không học lại, mô phỏng lại hay đổi lưới, nhu cầu,
  trạng thái đầu, chi phí hoặc L. Không dùng dữ liệu test ở bước này.
- [Quan hệ cần kiểm tra] Tập ứng viên đạt mục tiêu cao là tập con của
  tập đạt mục tiêu thấp, nên chi phí nhỏ nhất chỉ tăng hoặc giữ nguyên
  khi nâng yêu cầu. Chi phí có thể giữ nguyên do cùng cấu hình được
  chọn hoặc các cấu hình bằng chi phí; không buộc giảm nghiêm ngặt.
- [Mẫu số] Chỉ so chi phí khi cả hai mục tiêu có ứng viên đạt. Không
  khả thi có chi phí null; không nhu cầu có mức đáp ứng và trạng thái
  đạt null, không tính là ca kiểm chứng bất đẳng thức chi phí. Không
  biến các trường hợp này thành chi phí 0 hoặc mức đáp ứng 100%.
- [Kiểm tra] Min và quy tắc phá hòa kiểm tra độc lập với hàm chọn.
  Tỷ lệ dùng số chưa làm tròn. Bảng 95% phải khớp toàn bộ nguồn mục 7.
  File nguồn được kiểm tra cấu trúc/nhất quán và ghi SHA-256 để truy vết.
- [Đã chạy cục bộ, chờ xác nhận] Run `ed746ccca8654e1abd7990837ed99f64`
  FINISHED: 1.782 cặp, gồm 1.669 cặp có chi phí so được, 18 mất khả thi,
  59 cùng không khả thi, 36 không nhu cầu. Chi phí tăng 1.445 cặp,
  giữ nguyên 224 cặp, 0 vi phạm; bảng 95% khớp. 20 tests mới và Ruff đạt.
  Toàn repo 380 tests đạt (34,50 giây), hai cảnh báo cũ MLflow/cache pytest.
- [Giới hạn] Kiểm tra sự nhất quán khi chọn trong lưới, không chứng minh
  hiệu chỉnh xác suất dự báo hoặc kết luận ở cùng mức đáp ứng thực tế.
  Giữ toàn bộ giả định chi phí/trạng thái đầu đã ghi ở mục 7.
- [Đã xác nhận] Run người thực hiện `5802ea6a56ff4eecbd0e2cae9226889b`
  khớp toàn bộ bảng và metadata tham chiếu, 0 vi phạm. Kiểm thử 20 tests
  mới đạt (3,78 giây), toàn repo 380 passed (28,00 giây), một cảnh báo
  deprecation MLflow. Mục 8 hoàn tất, không đổi lưới hoặc giả định.

[Hướng dẫn mục 8 và lệnh đối chiếu](week6_costs_and_policies.md)

## 40. Bảng chi phí sơ bộ và quy tắc tổng hợp (Tuần 6, mục 9)

- [Nguồn] Chỉ tổng hợp calibration `6be854e71682474087dd3a4cb24f825b`
  và sanity `5802ea6a56ff4eecbd0e2cae9226889b` đã xác nhận. Kiểm tra
  checksum, đúng nguồn/giả định, min độc lập và bảng 95% trước xuất.
  Không huấn luyện, mô phỏng hay chấm test mới ở bước này.
- [Nhóm so sánh] Bảng chính dùng cùng 270 chuỗi khả thi ở cả ba cách
  tại 95%; bảng qua mục tiêu dùng cùng 263 chuỗi khả thi ở cả ba cách
  và mọi mục tiêu. Không dùng mỗi cách/mục tiêu một nhóm thành công
  riêng rồi diễn giải chênh trung bình như hiệu quả của chính sách.
- [Đơn vị] USD/chuỗi/cả 168 ngày validation; trung bình đều chi phí
  từng chuỗi. Báo riêng tổng chi phí, lưu kho và phí đặt đang bật.
  Unit fill rate trung bình đều và gộp theo lượng là hai phép khác nhau,
  đều có nhãn. CSV giữ số chưa làm tròn; HTML/hình chỉ làm tròn hiển thị.
- [Không bỏ thất bại] Giữ đủ 891 dòng tại 95% và số lượng trên đủ 297
  chuỗi mỗi cách/mục tiêu. Nhóm rỗng có chi phí/đáp ứng so sánh null,
  không gán 0. Chi phí đối chiếu 0 thì chênh tương đối null, không vô cực.
- [Đã kiểm tra cục bộ] Run `27b210e26fd24127955650a2965fac60` FINISHED.
  Năm CSV có 3/9/9/891/540 dòng; hai hình xuất PNG/SVG, một báo cáo HTML
  và JSON nguồn. Bảng chính khớp nhật ký simulator gốc 136.080 dòng.
  17 tests mới đạt, toàn repo 397 passed (29,33 giây), Ruff đạt.
- [Kết quả có điều kiện] Chi phí phân vị trên nhóm chung cao hơn lịch
  sử khoảng 6,23%, cao hơn cố định 9,51%; chưa cho ưu thế chi phí trong
  giả định hiện tại. Mức đáp ứng thực tế còn khác, chưa trả lời dứt điểm
  câu hỏi cùng mức đáp ứng thực tế. Không đổi lưới để ép phân vị thắng.
- [Đã xác nhận] Run người thực hiện `158ddb0fe0bf4fe4b95afde4552c232a`
  FINISHED; năm CSV, HTML, hai PNG và metadata khớp tham chiếu, chỉ khác
  mã run. 17 tests mới đạt (6,26 giây), toàn repo 397 passed (31,05 giây),
  một cảnh báo deprecation MLflow. Tuần 6 hoàn tất ngày 18/11/2026.
- [Bàn giao] Có đủ ba chính sách, hiệu chỉnh validation, kiểm tra mục
  tiêu–chi phí và bảng sơ bộ. Test tồn kho, so mức đáp ứng thực tế gần
  nhau và độ nhạy chi phí/L thuộc các bước sau, không coi đã hoàn tất.

[Báo cáo tuần 6 và các bảng/hình](../reports/week6_inventory_costs.md)

## 41. Cửa sổ dữ liệu PyTorch (Tuần 7, mục 2)

- [Lựa chọn kỹ thuật ban đầu, chưa tối ưu] Nhìn lại 28 ngày, dự báo trực
  tiếp 28 ngày; mốc train cách nhau 28 ngày, batch 256, seed 29. Horizon
  đọc từ cấu hình chia dữ liệu. Giữ điều kiện đủ lịch sử của LightGBM,
  không dùng những ngày trước lần bán dương đầu tiên làm nhu cầu bằng 0.
- [Quy tắc thông tin] Nhãn train phải kết thúc tại/trước cutoff; danh
  sách nhóm chỉ học từ lịch sử tới cutoff. Khi dự báo, xóa số bán/giá
  tương lai trước khi tạo đặc trưng; không trả nhãn thật trong Dataset.
  Lịch và SNAP vẫn được giả định biết trước, không dùng thống kê EDA.
- [Quy ước chuẩn hóa] Chia số bán đầu vào cho max(trung bình ngày mở
  cửa trong cửa sổ quá khứ, 1), chia giá lịch sử cho giá tại mốc. Các
  lượng này chỉ dùng lịch sử tới mốc của mẫu. Nhãn giữ nguyên đơn vị.
  Chưa có bằng chứng cách chuẩn hóa này tăng chất lượng dự báo.
- [Quy ước lịch/nhóm] Giữ ngày đóng cửa trong chuỗi và nhãn thô; không
  đưa vào trung bình dùng chuẩn hóa. Mã 0 dành cho nhóm chưa quan sát
  khi fit; nhóm không có sự kiện `none` là nhóm riêng đã biết.
- [Đã kiểm tra cục bộ, chờ sinh viên xác nhận] 13.852 cửa sổ train,
  387.856 ngày nhãn, khớp đầy đủ khóa LightGBM. Audit sáu mốc validation
  đạt phép thay dữ liệu tương lai; 1.782 cửa sổ/49.896 ngày đích, không
  trả nhãn thật. 24 tests mới và Ruff đạt, toàn repo 421 tests đạt.
- [Phạm vi] Chưa huấn luyện/chấm mô hình M5 hoặc tạo run MLflow. Khác
  biểu diễn đặc trưng với LightGBM nên kết quả về sau so hai pipeline;
  không quy mọi chênh lệch cho riêng GRU/LSTM. Giữ nguyên kết quả cũ.
- [Đã xác nhận] Audit sinh viên `1a20398bdfed4a3bab59710ad5b63fa4` khớp
  từng byte cả bốn artifact tham chiếu. 24 tests mới đạt (4,14 giây),
  toàn repo 421 passed (35,72 giây), một cảnh báo MLflow. Mục 2 hoàn tất.

[Giao thức, schema và lệnh kiểm tra mục 2](week7_windows.md)

## 42. GRU phân vị ngày và pinball loss (Tuần 7, mục 3)

- [Lựa chọn kỹ thuật ban đầu, chưa tối ưu] GRU một lớp, 64 chiều trạng
  thái, embedding 8 chiều, decoder 64 chiều, dropout 0. Các phân vị
  q05/q50/q90/q95 và cửa sổ 28→28 đọc từ cấu hình hiện có. Chưa có kết
  quả để quyết định GRU tốt hơn LightGBM hoặc LSTM.
- [Quy tắc thông tin] Mô hình nhận lịch sử và lịch/sự kiện ngày đích
  theo giả định biết trước. Không đọc nhãn, lượng bán tương lai hoặc
  dùng đáp án ngày trước trong horizon làm đầu vào ngày sau.
- [Quy ước đơn vị] Đầu ra đã nhân lại scale của từng cửa sổ, ở đơn vị
  số bán/ngày. Loss là pinball trung bình đều qua mẫu/ngày/phân vị ở
  đơn vị gốc. Giữ nhãn thô khi train; mask tùy chọn loại ngày khi chấm.
  Đây là hàm học phân vị, không phải giả định chi phí thiếu hàng.
- [Quy ước đầu ra] Giữ cả raw và clipped=max(raw,0), chưa sắp thứ tự
  hoặc ràng buộc crossing, tương ứng quy tắc so LightGBM tuần 4. Dự báo
  ngày chưa thay phân vị tổng nhu cầu của tuần 6; không cộng các phân vị.
- [Đã kiểm tra cục bộ, chờ sinh viên] 32.740 tham số, đầu ra batch
  train (256,28,4). Đúng một bước Adam (lr=0,001) trên batch train;
  gradient/cập nhật tham số, đổi dữ liệu tương lai và lưu/nạp đều đạt.
  32 tests mới và Ruff đạt, toàn repo 453 tests đạt. Chưa huấn luyện
  đầy đủ, chấm validation/test hoặc tạo run MLflow.
- [Môi trường] requirements.txt từng lưu UTF-16 LE, có byte NUL; đã
  chuyển UTF-8. Theo yêu cầu sinh viên, file này chỉ có tên gói (200 tên,
  gồm torch); requirements-lock.txt ghim 200 phiên bản đang cài, giữ
  nguyên 194 pin cũ và thêm sáu gói PyTorch CPU. Lock có nguồn CPU chính
  thức; file bổ sung CPU vẫn giữ để các lệnh cũ chạy được. Pip dry-run
  offline và pip check đạt; chưa kiểm tra cài mới trên môi trường sạch.
- [Đã xác nhận] Hai lần chạy sinh viên `32774291767b41e78b4a549add9f7b8a`
  và `d5db10e47e04461eaf87bf0dc706769d`: metadata và trọng số khớp tham
  chiếu. 32 tests mới đạt, toàn repo 453 passed (37,58 giây), một cảnh
  báo MLflow. Mục 3 hoàn tất trong phạm vi kiểm tra kiến trúc.

[Kiến trúc, kết quả tham chiếu và lệnh kiểm tra mục 3](week7_gru.md)

## 43. Huấn luyện và chọn epoch GRU (Tuần 7, mục 4)

- [Giao thức khởi đầu, chốt trước lần chạy M5] Học bằng nhãn đến
  d_1605; chọn epoch trên cửa sổ validation đầu d_1606–d_1633. Dữ liệu
  sau d_1633 bỏ trước chuẩn bị mẫu. Giữ 297 chuỗi, GRU mục 3, cửa sổ
  28→28, batch 256, seed 29; danh sách nhóm học từ lịch sử đến d_1605.
- [Lựa chọn kỹ thuật chưa tối ưu] Adam lr=0,001, weight decay 0, tối đa
  30 epoch, patience 5 epoch, chặn chuẩn L2 gradient ở 1; CPU bốn luồng,
  thuật toán xác định của PyTorch. Chỉ điểm giảm nghiêm ngặt mới đặt lại
  bộ đếm; bằng điểm giữ epoch cũ. Khôi phục trọng số tốt nhất đã gặp.
- [Chỉ số lựa chọn] Trung bình đều pinball clipped qua chuỗi và bốn
  mức phân vị; mỗi chuỗi chấm trên ngày mở cửa. Nhãn validation ghép
  theo khóa ở bảng riêng, không đưa vào Dataset dự báo hoặc gradient.
  Train dùng pinball raw trên đơn vị số bán gốc, có tính batch cuối.
- [Giới hạn] Điểm cửa sổ đầu đã dùng chọn epoch có thể lạc quan, chưa
  là đánh giá độc lập hoặc kết quả sáu cửa sổ. Checkpoint ghi riêng
  cutoff nhãn học và ngày cuối nhãn dùng chọn mô hình. Dừng vì ngân
  sách không đồng nghĩa đã hội tụ; không đổi ngân sách sau khi xem
  kết quả của run đang chạy. Chưa chấm test, so mô hình hay chạy kho.
- [Truy vết] Mỗi run ghi thư mục mới, cấu hình hiệu lực, snapshot code,
  lịch sử, checkpoint tốt nhất và dự báo đã chọn. Chỉ FINISHED mới hoàn
  tất bước học theo ngân sách; lỗi giữ FAILED và chẩn đoán. Chưa tạo
  run MLflow; mục 5 xử lý ghi thí nghiệm sau khi sinh viên xác nhận.
- [Đã kiểm tra cục bộ, chờ sinh viên] Run
  `ea96eeadede945b2926495943079b071` FINISHED, chọn epoch 25 với clipped
  pinball trung bình bốn mức/297 chuỗi là 0,38598380748500005. Dừng ở
  epoch 30 vì đủ 5 epoch không cải thiện, đồng thời chạm ngân sách.
  Khôi phục/nạp checkpoint và chấm độc lập từ CSV đều khớp. 8.316 dòng
  dự báo, 1.650 bước học đã chạy; fit khoảng 93,60 giây trên CPU hiện
  tại. Đây chỉ là điểm lựa chọn, chưa kết luận chất lượng ngoài mẫu.
- [Kiểm thử] 22 tests mới và Ruff đạt; toàn repo 475 passed, hai cảnh
  báo cũ MLflow/cache pytest. Chờ output sinh viên, chưa commit mục 4.
- [Đã xác nhận] Run sinh viên `0b35bc95916a47cbbd179cfc0ed20738` khớp
  trọng số, cấu hình, dự báo và điểm tham chiếu; lịch sử chỉ khác thời
  gian. Chọn epoch 25, điểm 0,38598380748500005, dừng epoch 30. Fit
  71,06 giây, suy luận 0,0449 giây. 22 tests mới đạt, toàn repo 475
  passed (21,92 giây), một cảnh báo MLflow. Mục 4 đã xác nhận.

[Giao thức trước khi chạy và lệnh xác nhận mục 4](week7_training.md)

## 44. Ghi nguồn huấn luyện GRU vào MLflow (Tuần 7, mục 5)

- [Quyết định tổ chức] Experiment `week7-pytorch-forecasting` dùng lại
  SQLite/artifact store cục bộ. Nguồn mặc định ghim run sinh viên mục 4
  `0b35bc95916a47cbbd179cfc0ed20738`, không tự lấy thư mục mới nhất.
- [Phạm vi] Ghi lại run đã hoàn tất, không học/suy luận lại hoặc đọc
  lại nhãn nhu cầu. Thời điểm MLflow là lúc ghi; thời gian học/suy luận
  lấy từ nguồn và đặt tên `source_*`. Giữ tag retrospective_import,
  test chưa chấm và điểm cửa sổ lựa chọn chưa là đánh giá độc lập.
- [Thông tin được lưu] Cấu hình thực dùng, điểm tóm tắt/từng phân vị,
  bảy đường số theo epoch, checkpoint/dự báo/bảng điểm/lịch sử và toàn
  bộ snapshot nguồn. Git của logger được tách tên với snapshot lúc học.
- [Kiểm tra] Nguồn FINISHED, checksum, cấu hình, quy tắc dừng, epoch,
  metadata checkpoint và bảng dự báo/điểm phải nhất quán trước tạo run.
  Sau ghi, đọc lại params/metrics/curves và tải 24 artifact so checksum.
  Nếu đọc lại sai, chỉ run nhập mới bị đánh FAILED; giữ nguồn và run cũ.
- [Giữ lịch sử] Chạy logger lại tạo run MLflow mới cùng nguồn, không
  tạo thêm bằng chứng cải thiện. Source run_info vẫn giữ cờ MLflow của
  thời điểm học; receipt mới nối tới MLflow Run ID. `.gitattributes`
  giữ byte các artifact có checksum, tránh Git tự đổi xuống dòng.
- [Đã kiểm tra cục bộ, chờ sinh viên] Run MLflow
  `b96672d592fc4bdda9a84e69dde5c0ba` FINISHED, đọc lại đúng 30 epoch và
  24 artifact, giữ epoch 25/điểm 0,38598380748500005. 16 tests mới và
  Ruff đạt; toàn repo 491 passed, hai cảnh báo cũ MLflow/cache pytest.
- [Đã xác nhận] Run sinh viên `d450c1c171914e809d2b470d8fe87dbc`
  FINISHED, receipt chỉ khác mã/thời gian ghi; source hashes và metrics
  khớp tham chiếu. 16 tests mới đạt, toàn repo 491 passed (30,08 giây),
  một cảnh báo MLflow. Mục 5 đã xác nhận.

[Ghi MLflow, nguồn, receipt và lệnh mở giao diện](week7_mlflow.md)

## 45. So sánh GRU và LightGBM trên validation (Tuần 7, mục 6)

- [Giao thức chốt trước chạy] Ghim GRU nguồn sinh viên mục 4/MLflow
  mục 5 và LightGBM phân vị validation `6677b9628294457fb1a3df04056875d1`.
  Cùng 297 chuỗi, sáu cửa sổ 28 ngày d_1606–d_1773, bốn mức phân vị;
  giữ raw/clipped và hàm chấm tuần 4. Chấm lại nguồn LightGBM phải
  khớp bảng cũ trước khi refit; không huấn luyện lại nguồn LightGBM.
- [Quy tắc thông tin] Cửa sổ đầu dùng lại mô hình/dự báo đã chọn.
  Năm cửa sổ sau khởi tạo từ đầu, học 25 epoch cố định từ kết quả chọn
  mục 4; chỉ nhãn tới mốc dự báo vào gradient. Học lại danh sách nhóm
  trên lịch sử tới mốc, không chọn lại epoch bằng nhãn cửa sổ hiện tại.
- [Tổng hợp] Metric từng chuỗi/cửa sổ → trung bình cửa sổ trong chuỗi
  → trung bình/trung vị qua chuỗi. MAE tính cho q50, không thay bằng
  regression tuần 3. Báo coverage cùng độ rộng có thứ tự và crossing;
  giữ số chuỗi có metric xác định. Tỷ lệ so ghép cặp có mẫu số 0 là null.
- [Giới hạn] Cửa sổ đầu đã dùng chọn epoch; bảng bỏ cửa sổ đầu vẫn là
  validation, không phải test độc lập mới. Khác cách biểu diễn đặc
  trưng, chưa tách riêng ảnh hưởng kiến trúc; chưa kiểm định ý nghĩa
  thống kê. Chưa mô phỏng kho; không cộng phân vị ngày thành phân vị
  tổng hoặc kết luận giảm chi phí ở cùng mức đáp ứng từ kết quả này.
- [Đã kiểm tra cục bộ, chờ sinh viên] Run
  `668679b468954582aaa1faa629d89962` FINISHED, 49.896 dự báo mỗi mô hình.
  Clipped LightGBM → GRU: pinball trung bình 0,392214 → 0,394291
  (+0,53%); MAE q50 1,408585 → 1,381887 (−1,90%); coverage q05–q95
  94,8693% → 86,5380%; độ rộng 6,048985 → 6,240030 (+3,16%). Crossing
  clipped 4,7539% → 3,1626%, nhưng raw 7,3192% → 11,8406%.
- [Phạm vi cải thiện] GRU có MAE thấp hơn ở 97/297 chuỗi, pinball thấp
  hơn ở 95/297; không mô tả cải thiện trung bình thành đa số chuỗi
  hoặc ưu thế toàn diện. Chưa thay mô hình sản phẩm, chưa làm mục 7.
- [Kiểm tra tái tạo] Điểm LightGBM khớp lịch sử, năm checkpoint mới
  nạp lại dự báo đúng; 41 file có hash tải lại từ MLflow khớp cục bộ,
  92 metric trung bình khớp CSV đọc round-trip. Hai hình đã xem kiểm
  tra. Sáu tests mới trong bộ 497 passed (48,75 giây), Ruff đạt; hai
  cảnh báo cũ MLflow/cache pytest. Chờ output trước commit mục 6.

[Giao thức, số đo và lệnh xác nhận mục 6](week7_comparison.md)

- [Đã xác nhận] Run sinh viên `e056668ca0924c7c95fb9001604a2dc7`
  FINISHED; bảy bảng CSV và sáu checkpoint giống từng byte tham chiếu,
  lịch sử chỉ khác thời gian. 24 file có hash đúng, 92 metric trung
  bình MLflow khớp CSV. Sáu tests mới đạt (15,67 giây), toàn repo
  497 passed (53,56 giây), một cảnh báo MLflow. Mục 6 đã xác nhận.

## 46. Nhận xét PyTorch và bàn giao sản phẩm (Tuần 7, mục 7)

- [Quyết định hiện tại] Giữ LightGBM cho demo ban đầu tuần 8; GRU là
  ứng viên cải tiến, chưa thay backend đặt hàng. MAE trung bình giảm
  chưa bù cho pinball/coverage và chưa có tác động chi phí được đo.
  GRU hiện xuất phân vị ngày, chưa có adapter phân vị tổng cho chính sách.
- [Chẩn đoán đã đo, không sửa lịch sử] Run sinh viên mục 6 có 49.896
  quan sát mỗi mô hình, 24.802 nhu cầu 0. GRU có 4.405 quan sát dưới
  q05, trong đó 4.401 nhu cầu 0; 2.312 vượt q95, không đảo q05/q95.
  LightGBM có q05 clipped bằng 0, không quan sát dưới q05, 2.560 vượt
  q95. Ưu tiên kiểm tra cận dưới; chưa chứng minh nguyên nhân kiến trúc.
- [Đầu tư tiếp] Đề xuất thí nghiệm xử lý cận dưới cho dữ liệu nhiều 0
  sau demo tối thiểu, rồi cân nhắc thứ tự phân vị; chưa thực hiện và
  không hứa mức tăng. Đổi từng yếu tố, chốt ngân sách trước chạy, tạo
  run mới, chọn bằng validation. Tích hợp cần đo cả chất lượng phân vị,
  chi phí–đáp ứng và khả năng vận hành, không chỉ một metric dự báo.
- [Vận hành đã đo] Năm refit sinh viên tổng 567,02 giây phần học,
  chuẩn bị mẫu 31,15 giây; dự báo 0,052–0,096 giây/lần cho 297×28.
  Không gồm toàn luồng UI/nạp/tạo Dataset; không so tốc độ LightGBM
  từ thời gian đọc dự báo lưu. Chưa đo chi phí phần cứng/điện/giờ làm.
- [Bàn giao] Quyết định cuối ngày t, xét tồn hiện có và hàng đang về;
  đơn mới đến t+L. L=3, cover 1/3/7 và kỳ tổng 3/4/6/10 là phạm vi
  artifact hiện có, không phải khả năng hỗ trợ mọi kịch bản. Giao mốc
  dự báo ngày/tổng cho demo ban đầu là d_1633/1661/1689/1717/1745.
- [Tránh dùng tương lai] Replay cấu hình được chọn bằng cả validation
  phải ghi đúng tính chất nghiên cứu, không làm khuyến nghị tại ngày
  quá khứ. Luồng đề xuất dùng cấu hình đã cho/đóng băng và thông tin
  tới mốc; bộ mô phỏng mới dùng nhu cầu sau mốc để chấm. Không huấn
  luyện trong UI, không cộng phân vị ngày hoặc suy fill rate từ q95.
- [Hoàn tất theo yêu cầu sinh viên] Ngày 19/11/2026, mục 7 được hoàn
  thiện/commit không hỏi lại. Chỉ thêm nhận xét/bằng chứng và đặc tả
  tuần 8, không thay code dự báo hay chạy test dữ liệu. Tuần 7 hoàn
  tất; demo, ghép mức đáp ứng thực tế và test tồn kho còn ở tuần sau.

[Báo cáo tuần 7](../reports/week7_pytorch.md),
[đặc tả bàn giao tuần 8](week8_handoff.md).

## 47. Gói dự báo cho demo (Tuần 8, mục 1)

- [Phạm vi] Xuất lại dự báo đã xác nhận từ ba run ghim tuần 7; không
  huấn luyện/chấm/mô phỏng hay hiệu chỉnh mới. LightGBM ngày và tổng
  dùng cho demo ban đầu, GRU ngày chỉ để đối chiếu; chưa có backend
  GRU tổng. Không dùng tổng các phân vị ngày thay phân vị tổng.
- [Kiểm tra nguồn] Run active/FINISHED, đúng stage validation và cờ
  test chưa chấm; split/tập con/hash dữ liệu của nguồn tổng khớp.
  Nguồn dự báo có checksum/manifest, LightGBM trong bảng so sánh phải
  giống bản gốc. Kiểm tra metadata cutoff học ở từng cửa sổ, không
  mô tả việc này thành chạy lại toàn bộ audit huấn luyện.
- [Giữ giá trị] Ngày giữ raw và clipped, không sắp phân vị; tổng giữ
  raw, phân vị sau chặn âm/sắp thứ tự và cờ sửa như nguồn tuần 6.
  Gói không chứa nhãn bán hàng hoặc cấu hình chính sách đã chọn bằng
  cả validation. Chỉ đọc lịch từ M5 và hash file để đối chiếu nguồn.
- [Giới hạn ban đầu] Ngày phát hành chung d_1633/1661/1689/1717/1745;
  L=3, bù 1/3/7, phân vị tổng 0,50/0,90/0,95. Không cho chọn kịch bản
  khác hoặc tự thay dự báo thiếu bằng mốc tương lai/mốc cũ. L vẫn là
  giả định, không được học từ M5; q95 không bảo đảm fill rate 95%.
- [Đã kiểm tra cục bộ, chờ sinh viên] Bundle
  `babcdaa30ee24d699f31d567fc83f8c7`: 297 chuỗi, 49.896 dòng mỗi mô
  hình ngày, 199.584 dòng tổng, đủ khóa và cutoff. 41 tests mới, Ruff
  đạt; toàn repo 538 passed, hai cảnh báo cũ MLflow/cache pytest.
  Chưa commit mục 1, chưa có đề xuất đặt hàng, UI hoặc chi phí mới.

[Hướng dẫn tuần 8](week8_integration.md),
[kết quả tham chiếu và trạng thái xác nhận](../reports/week8_integration.md).

- [Đã xác nhận] Sinh viên gửi bundle `9c94cca2343a4e209d031079f5c34766`:
  ba file dữ liệu giống từng byte tham chiếu, manifest chỉ khác mã.
  41 tests mới đạt (5,06 giây), toàn repo 538 passed (55,05 giây),
  một cảnh báo deprecation MLflow. Mục 1 đã xác nhận.

## 48. Quyết định và mô phỏng từ tồn cuối ngày (Tuần 8, mục 2)

- [Triển khai] Mục 1 commit `3c4735d`. Planner dùng tồn cuối ngày t
  và các đơn đến sau t; đơn mới đến t+L. Mô phỏng từ t+1, thêm đơn
  ban đầu vào pipeline đúng một lần. Dòng cùng ngày về được cộng lại;
  ngày đến ≤t hoặc lượng âm/lẻ bị từ chối.
- [Cấu hình công bố trước, chưa tối ưu] Ví dụ chuỗi demo tại d_1633:
  tồn 5, 4 đơn vị về d_1635; L=3, W=56, k=1, cover=7, q tổng 0,95,
  scale=1. M5 không cung cấp tồn/pipeline; các lượng đó tự đặt.
  Cố định lấy r/Q từ train tại d_1605; lịch sử cập nhật mỗi ngày;
  phân vị tổng dùng đúng origin/cutoff từng ngày. Không chọn chính
  sách/tham số bằng kết quả mô phỏng mới hay bảng chọn cả validation.
- [Giữ thông tin nhân quả] Planner cắt lịch sử tới t; khi chạy sau t,
  lịch sử chỉ nhận prefix đã quan sát của simulator, gồm nhu cầu mất
  theo giả định quan sát đầy đủ đã chốt. Không đưa nhãn tương lai vào
  quyết định. Giữ tồn/pipeline qua mốc refit; ngày đóng cửa không đặt
  hoặc phát sinh nhu cầu, vẫn nhận hàng và đếm ngày.
- [Chi phí] Giữ giá bán tại d_1605 làm giá trị đại diện, lưu kho
  20%/năm và phí đặt 0 theo thiết lập cũ. Metric gốc tính t+1..cuối;
  phí đơn mới tại t ghi riêng và cộng vào `decision_and_future_total_cost`.
  Không tính phí cho đơn đã có trước quyết định hoặc thêm lưu kho t.
  Kiểm thử phí dương bảo đảm đơn ban đầu không bị bỏ hoặc đếm đôi.
- [Đã kiểm tra cục bộ, chờ sinh viên] Run
  `76d2f5f528064bd68554ec2eefc5993e`: 84 dòng nhật ký, 87 quyết định.
  Ba đơn ban đầu 0/0/15; cùng nhu cầu 21 và đáp ứng 21 trong 28 ngày.
  Chi phí 0,318663013699 / 0,284887671233 / 0,599145205479 USD theo
  giả định đã nêu. Đã đối chiếu độc lập pipeline, ngưỡng và chi phí.
  Chưa kết luận tổng thể, chưa ghép service nhiều chuỗi, chưa làm UI
  hoặc test tồn kho chính. Chờ output trước commit mục 2.
- [Kiểm thử] 33 tests mới và Ruff đạt; toàn repo 571 passed trong
  90,29 giây, hai cảnh báo cũ MLflow/cache pytest trong sandbox.
  Ca đổi nhu cầu sau một ngày không đổi quyết định trước ngày đó;
  có ca tính tay, no-demand, đóng cửa/nhận hàng, refit và phí đặt dương.

[Giao thức và lệnh chạy mục 2](week8_planning.md).

- [Đã xác nhận] Run sinh viên `1cd78628bb794db5988970ed41351af3` khớp
  ba file kết quả/snapshot từng byte; metadata chỉ khác run_id.
  33 tests đạt (4,73 giây), toàn repo 571 passed (55,72 giây), một
  cảnh báo deprecation MLflow. Mục 2 đã xác nhận.

## 49. Ghép mức đáp ứng thực tế trên validation (Tuần 8, mục 3)

- [Nguồn] Mục 2 commit `5239573`. Tái dùng 32.076 kết quả ứng viên
  calibration `6be854e71682474087dd3a4cb24f825b` và sanity đã xác nhận;
  giữ đúng trạng thái đầu, L, giá và chi phí của tuần 6. Không thay
  nguồn, mở lưới, huấn luyện/mô phỏng mới hoặc đọc nhãn test.
- [Giao thức công bố trước] Mục tiêu 95%. Ghép chính đòi ba cách có
  đúng cùng lượng đáp ứng nguyên F trên cùng tổng nhu cầu D. Đối
  chiếu bổ sung cho chênh lớn nhất 0,005 (0,5 điểm phần trăm) là lựa
  chọn phân tích tự đặt, không gọi là mức đáp ứng hoàn toàn bằng nhau.
- [Quy tắc] Tìm cận U nhỏ nhất ≥ ceil(target×D) mà ba cách đều có
  ứng viên trong đoạn U-floor(tolerance×D)..U, vẫn đạt mục tiêu. Từng
  cách chọn chi phí thấp nhất trong đoạn; phá hòa F thấp hơn, ít đơn
  hơn, mã. Ceil/floor từ phân số thập phân; không làm tròn phần trăm
  hoặc thêm epsilon, không nội suy. Không coi là cực tiểu trên mọi U.
- [Giữ thất bại] Đủ 297 chuỗi ở mỗi dung sai: matched, unmatched_target,
  unmatched_service hoặc no_demand. Không có nhu cầu thì mức đáp ứng
  null; không ghép được thì cấu hình/chi phí được chọn null. So sánh
  ba cách trên cùng nhóm; thêm bảng tóm tắt dung sai trên nhóm ghép
  đúng cố định, không đánh tráo thay nhóm thành hiệu ứng dung sai.
- [Đã kiểm tra cục bộ, chờ sinh viên] Run
  `576755e2d60e4b96ae793d32c96ee00c`: ghép đúng 264; không đủ đạt 21,
  không chung service 6, không nhu cầu 6. Cùng service trung bình
  97,783363%; chi phí cố định/lịch sử/phân vị 3,363218 / 3,498021 /
  3,689457 USD/chuỗi/168 ngày. Phân vị cao hơn lịch sử 5,47% theo
  tổng chi phí trong nhóm này. Dung sai 0,005 ghép 269, chênh tối đa
  0,5 điểm phần trăm. Kết quả có điều kiện trên lưới/nhóm đã chọn.
- [Phạm vi] Ghép/chọn bằng kết quả validation là hậu kiểm phát triển,
  không phải năng lực khuyến nghị tại đầu kỳ hay test độc lập. Nhóm
  ghép có thể thiên về chuỗi dễ có service chung. Không sửa kết quả
  tuần 6 hoặc đưa lựa chọn hậu kiểm này vào `planner.recommend`.
- [Kiểm tra] Vét cạn độc lập mọi bộ ba mức đáp ứng trên nguồn, xác
  nhận 533 bộ ba ghép thành công và trạng thái đầy đủ. 25 tests mới,
  Ruff đạt; toàn repo 596 passed (104,57 giây), hai cảnh báo cũ.
  Chờ sinh viên gửi output trước commit mục 3; chưa làm mục 4/UI.

[Giao thức và lệnh xác nhận mục 3](week8_matching.md).

- [Đã xác nhận] Run sinh viên `e096f815d616436290d860909d7f536f` khớp
  ba file kết quả/snapshot từng byte; metadata chỉ khác run_id.
  25 tests đạt (4,09 giây), toàn repo 596 passed (75,70 giây), một
  cảnh báo deprecation MLflow. Mục 3 đã xác nhận.

## 50. Kiểm tra trực quan ba chuỗi (Tuần 8, mục 4)

- [Lựa chọn chẩn đoán] Mục 3 commit `0343c1c`. Chọn theo trung bình
  56 ngày train kết thúc d_1605: thấp nhất WI_1, hạng giữa TX_2, cao
  nhất CA_3, phá hòa id. Không dùng volume_group EDA toàn kỳ hoặc
  kết quả validation để chọn mẫu. Mẫu không đại diện 297 chuỗi.
- [Trạng thái giả định] Cuối d_1633: tồn ceil(mean_train56*(L+7) +
  2*std_L_train56); đơn đang về ceil(mean_train56*L) đến t+2, bỏ nếu
  lượng 0. Không phải tồn thật hay kho đã chạy từ đầu validation.
  Giữ W=56/k=1/cover=7/q tổng 0,95/scale=1/L=3 và chi phí như mục 2.
- [Đã quan sát, không sửa lựa chọn] Chuỗi thấp FOODS_1_105_WI_1 và
  chuỗi giữa FOODS_3_493_TX_2 không có nhu cầu mô phỏng trong 28 ngày.
  Giữ no_demand, fill rate/target_met null. Thấp đặt 1/1/5 theo ba cách;
  giữa không đặt thêm, nhận 3 từ pipeline làm tồn 10→13. Không suy ra
  đã ngừng bán hoặc nhu cầu thật bằng 0 từ doanh số M5 bằng 0.
- [Chuỗi cao] FOODS_3_090_CA_3: tồn đầu 1086, 198 về d_1635; nhu cầu
  mô phỏng 3155. Cố định đáp ứng 3128, mất 27; lịch sử/phân vị đủ 3155.
  Tồn trung bình 406,357 / 660,714 / 1077. Đơn phân vị tại d_1638:
  IP586, s1155, S2455 nên đặt1869 về d_1641. Chưa cùng service giữa
  ba cách trong mẫu này, không dùng làm kết luận chi phí chung.
- [Đã kiểm tra cục bộ, chờ sinh viên] Run
  `79d264eeb15c4775ad01583e1a901d45`: 252 dòng nhật ký/kiểm tra, 261
  quyết định, chín quyết định chọn để tính tay. Đã xem ba PNG qua
  view_image, đối chiếu nhận/tồn/đặt/bán mất với nhật ký; biên bản
  xem hình riêng giữ hash. Tính đúng số học chưa bảo đảm chất lượng
  đặt hàng. Phần mềm không tự đánh dấu đã có người xem hình.
- [Kiểm thử] 17 tests mới và Ruff đạt, toàn repo 613 passed (83,39
  giây), hai cảnh báo cũ. Sau đó chỉ chỉnh trình bày hình/ghép bảng,
  đã xuất lại và xem cả ba hình cuối. Chờ sinh viên chạy/xem/xác nhận
  trước commit mục 4; chưa làm bảng tổng hợp mục 5 hoặc Streamlit.

[Hình, nhận xét, tính tay và lệnh xác nhận](week8_inventory_review.md).

- [Đã xác nhận] Run sinh viên `05f34781b07d4c55af54359505f9cc0d` khớp
  mọi CSV/JSON/HTML, ba PNG và snapshot từng byte; metadata chỉ khác
  run_id. Sinh viên đã xem hình; không cần gửi lại ảnh. 17 tests đạt
  (3,48 giây), toàn repo 613 passed (79,53 giây), một cảnh báo MLflow.
  Mục 4 được xác nhận, có biên bản riêng, không sửa artifact cũ.

## 51. Bảng so sánh tổng hợp (Tuần 8, mục 5)

- [Nguồn đã xác nhận] Mục 4 commit `c66f0c6`. Ghép nguồn sinh viên
  mục 3 `e096f815d616436290d860909d7f536f` và liên kết review mục 4
  `05f34781b07d4c55af54359505f9cc0d`. Kiểm tra checksum, trạng thái
  nguồn và biên bản đã xem hình. Không huấn luyện/mô phỏng/chọn tham
  số mới hoặc đọc lại nhãn test; chỉ tính lại tổng hợp để đối chiếu.
- [Ba phần] Ghép đúng 264; dung sai 0,005 trên 269; dung sai trên cùng
  nhóm 264. Không trộn nhóm, kỳ hoặc trạng thái đầu. Ngay cả trên cùng
  tập chuỗi, mức đáp ứng vẫn có thể đổi khi cho dung sai, không gọi
  giảm chi phí là cải thiện mô hình. Giữ riêng ví dụ 28 ngày mục 4.
- [Cách tổng hợp] Phần chính: service trung bình theo chuỗi 97,783363%,
  gộp theo lượng 98,999898%, đều bằng nhau giữa ba cách. Giá trị/chi
  phí/mẫu nguồn giữ đúng mục 3. Cố định/lịch sử không có backend mô
  hình dự báo; GRU ngày chưa có dòng chi phí kho vì thiếu đích tổng.
- [Không bỏ thất bại] 594 dòng rộng giữ đủ chuỗi/dung sai; cấu hình,
  fill rate hoặc chi phí chưa xác định vẫn null, không thay bằng 0.
  Có bảng độ bao phủ và ghép cặp, chi phí USD/chuỗi/cả 168 ngày.
- [Đã kiểm tra cục bộ, chờ sinh viên] Run
  `4b355c9d6efa445e98e8366bfd30aefb`: bốn CSV 9/8/6/594 dòng và HTML.
  Tính lại số liệu khớp JSON nguồn, kiểm tra đủ dòng/cột/liên kết của
  bốn bảng HTML, không sửa lịch sử. 15 tests mới và Ruff đạt; toàn
  repo 628 passed (96,98 giây), hai cảnh báo cũ MLflow/cache pytest.
- [Giới hạn] Đây là tổng hợp đối chiếu hậu kiểm validation, không
  phải khuyến nghị sinh ra trước kỳ hoặc test độc lập. Chưa có demo
  Streamlit nên Mốc 2 sản phẩm chưa hoàn tất. Chờ output sinh viên
  trước commit mục 5, chưa triển khai mục 6.

[Bảng HTML/CSV, phạm vi và lệnh xác nhận](week8_comparison.md).

- [Đã xác nhận] Run sinh viên `daceb4362aa04535ac455b88df36a966` khớp
  bốn CSV, HTML và snapshot từng byte; metadata chỉ khác run_id.
  15 tests đạt (4,25 giây), toàn repo 628 passed (79,41 giây), một
  cảnh báo MLflow. Ngày 23/11/2026, sinh viên yêu cầu tiếp tục mục 6.

## 52. Demo Streamlit tối thiểu (Tuần 8, mục 6)

- [Nguồn] Mục 5 commit `938fecc`. App ghim nguồn đã xác nhận, kiểm
  tra hash lúc nạp, cache theo file nguồn; không tự lấy run mới nhất,
  huấn luyện hoặc thay thế dữ liệu thiếu. Không ghi đè lịch sử.
- [Phạm vi] 297 chuỗi, năm mốc đã lưu; L=3, cover=1/3/7,
  q tổng=0,50/0,90/0,95; replay 1–28 ngày validation. Tầng planning
  app không nhận nhãn test; metadata chỉ có định danh sản phẩm/cửa hàng.
- [Nhập kho] Tồn cuối ngày và pipeline do người dùng giả định.
  Ngày nhận phải sau quyết định, lượng nguyên không âm, cùng ngày
  cộng lại, đến sau kỳ vẫn giữ trong pipeline. Không cắt phần lẻ.
- [Đề xuất] Tính từ lịch sử/dự báo tại mốc; replay kiểm tra sau đó.
  Không dùng kết quả để tự chọn chính sách. GRU chỉ đối chiếu ngày,
  ngưỡng đặt hàng luôn LightGBM tổng; không cộng phân vị ngày.
- [Diễn giải] Giữ chi phí cơ sở và quy tắc mục 2. Cùng vượt 95%
  chưa là cùng service thực tế; q=0,95 không bảo đảm fill rate 95%.
  Không nhu cầu → tỷ lệ không xác định. Chưa đạt thì cảnh báo;
  chưa có bộ tự tìm phương án thay thế đã kiểm chứng.
- [Hiển thị] Không sửa crossing ngày; cảnh báo và bỏ tô dải khi
  q05 > q95. Đổi chuỗi/ngày hoặc gửi đầu vào lỗi xóa kết quả trước.
  Form ghi rõ đầu vào lần gửi; sửa chưa gửi không phải đã tính lại.
- [Đã kiểm tra, chờ sinh viên] 26 tests mới đạt, Ruff/pip check đạt,
  máy chủ HTTP 200. Công cụ trình duyệt/desktop không dùng được nên
  chưa xác nhận hình thức UI bằng mắt; chờ sinh viên chạy/xem trước
  commit mục 6. AppTest không thay kiểm tra trực quan. Chưa hoàn tất
  Mốc 2, Docker/môi trường sạch hoặc test tồn kho chính.
- [Hồi quy] Toàn repo 654 passed (99,07 giây), một cảnh báo
  SQLAlchemy/MLflow cũ. Không thay đổi artifact hoặc kết quả lịch sử.

[Hướng dẫn dùng, ca xác nhận và giới hạn](week8_streamlit.md).

- [Sinh viên xác nhận ngày 24/11/2026] Cài thư viện thành công;
  26 tests riêng đạt (21,60 giây), toàn repo 654 passed (67,91 giây),
  một cảnh báo MLflow cũ. Sinh viên đã xem được giao diện và yêu cầu
  commit mục 6, tiếp tục mục 7. Không suy ra đã thử hết các ca thủ
  công hoặc agent đã trực tiếp xem UI từ lời xác nhận này.

## 53. Chuẩn bị báo cáo Mốc 2 (Tuần 8, mục 7)

- [Đã xác nhận] Mục 6 commit `ff7dfcc`. Đã chuẩn bị báo cáo ngắn cho
  giảng viên, ví dụ demo, kết quả chính, giới hạn và câu hỏi xin góp ý.
  Tài liệu nối tới nguồn đã xác nhận; không đổi code, huấn luyện,
  chọn tham số hoặc tạo kết quả thí nghiệm mới.
- [Giữ đúng kết luận] 264 chuỗi ghép đúng service, chi phí phân vị
  cao hơn lịch sử khoảng 5,47%; chưa kết luận độ nhạy, lợi ích kho
  thực tế hoặc ưu thế GRU cho đặt hàng. Demo tối thiểu đã có, quy
  tắc lựa chọn/dự phòng đã kiểm chứng và môi trường sạch còn thiếu.
- [Trạng thái giao tiếp] Phần chuẩn bị đã xong; chưa xác nhận sinh
  viên đã gửi/trình bày hoặc có phản hồi giảng viên. Không tự đánh
  dấu Mốc 2 đã báo cáo từ checkbox trong tài liệu tiến độ nguồn.
  Sinh viên tự gửi/trình bày và bổ sung nhận xét thực tế sau đó.
- [Phạm vi] Kịch bản 5–7 phút chỉ là gợi ý. Các kịch bản độ nhạy
  tuần 9 cần chốt riêng; tài liệu này không mở thêm thí nghiệm.

[Báo cáo Mốc 2](../reports/week8_milestone2.md),
[kịch bản và theo dõi phản hồi](week8_milestone2.md).

## 54. Lưới độ nhạy trước thí nghiệm (Tuần 9, mục 1)

- [Giả định tự chọn, chưa có kết quả] Lưu kho 10/20/30% mỗi năm,
  thời gian chờ 3/7/14 ngày lịch, mục tiêu unit fill rate 90/95/98%,
  phí đặt 0/0,10/1 USD mỗi lần một SKU–cửa hàng đặt lượng dương.
  Có 81 kịch bản; phí dương để khảo sát đánh đổi tồn/số đơn, không
  phải chi phí được đo từ M5 hoặc ước lượng chuẩn ngành.
- [Giữ quy ước] 365 ngày/năm, giá bán tại d_1605 đại diện giá trị
  hàng, lost sales, quan sát đủ nhu cầu, giao đủ hàng, khởi tạo từ
  train56 theo cùng công thức phụ thuộc L và pipeline đầu rỗng.
  Tồn đầu đổi theo L, nên chưa tách riêng tác động thuần của độ trễ.
- [Giữ lưới ứng viên] 36 mỗi cách, refit 28 ngày, LightGBM tổng
  500 cây/seed 29. Các bộ kỳ tổng cho L=3/7/14 là 3/4/6/10,
  7/8/10/14, 14/15/17/21 ngày; L=7/14 cần dự báo/cache mới. Không
  cộng phân vị ngày hoặc dùng cache sai kỳ. GRU chưa thay backend.
- [Quy tắc phân tích] Validation d_1606–d_1773; ghép đúng service
  làm phần chính, dung sai 0,005 làm bổ sung, giữ ca không ghép/không
  nhu cầu. Chọn/ghép lại toàn bộ ứng viên mỗi kịch bản; không chỉ
  tính lại chi phí cấu hình thắng ở cơ sở. Không dùng nhãn test.
- [Hệ quả toán học] Khi phí đặt 0, nhân chung tỷ lệ lưu kho dương
  chỉ đổi thang chi phí, không đổi thứ hạng trên cùng đường mô phỏng.
  Phí đặt dương có thể tạo đánh đổi nhưng chưa biết kết quả thực tế.
- [Trạng thái] Đã chuẩn bị cấu hình/giao thức và lệnh kiểm tra lưới;
  chờ sinh viên chạy/xác nhận trước commit mục 1. Chưa chạy batch,
  chưa có kết luận độ nhạy và không sửa lịch sử tuần 6–8.
- [Kiểm tra cục bộ ngày 25/11/2026] Lệnh kế hoạch khớp số dự kiến;
  16 tests mới, Ruff đạt; toàn repo 670 passed (113,00 giây), hai
  cảnh báo cũ MLflow/cache pytest trong sandbox. Chưa thay xác nhận
  sinh viên hoặc tạo bằng chứng hiệu quả đặt hàng mới.
- [Sinh viên xác nhận ngày 25/11/2026] Output kế hoạch khớp; 16
  tests mới đạt (3,65 giây), toàn repo 670 passed (65,10 giây), một
  cảnh báo MLflow cũ. Sinh viên yêu cầu chạy đủ 81 kịch bản và tiếp
  tục mục 2 sau commit mục 1. Chưa có kết quả batch tại xác nhận này.

[Lưới, lý do, quy tắc so sánh và lệnh kiểm tra](week9_sensitivity.md).

## 55. Runner cho toàn bộ lưới độ nhạy (Tuần 9, mục 2)

- [Phạm vi] Mục 1 đã commit `c804ce4` sau xác nhận sinh viên.
  Mục 2 chạy đủ 81 kịch bản/162 lượt ghép trên validation, không
  chọn riêng kịch bản và không mở lưới sau kết quả. Backend/demo
  Streamlit vẫn giữ phạm vi đã xác nhận; chưa mở L=7/14 trong UI.
- [Thông tin đầu vào] Chỉ đọc cột được cho phép; xóa nhãn doanh số/
  giá test, giữ lịch ngày đích theo giả định biết trước. Chấm dự báo
  tổng chỉ khi đích kết thúc trong validation. Giá trị hàng vẫn cố
  định tại d_1605, không dùng giá tương lai.
- [Chấm lại chi phí] Dùng các đường chuỗi–ứng viên trong từng L
  để chấm toàn bộ lưới chi phí, rồi chọn lại trong cửa sổ service
  của matcher tuần 8. Cửa sổ không phụ thuộc tiền; tests so cách
  tái dùng cửa sổ với gọi lại matcher ở mỗi kịch bản.
- [Kiểm chứng] Tái tạo cơ sở bằng số chưa làm tròn, replay mọi
  đường được chọn không lặp qua simulator/metric gốc ở cùng ngưỡng,
  kiểm tra nhân tỷ lệ lưu kho khi phí đặt 0. Giữ thất bại/no-demand,
  nhóm ghép riêng và nhóm giao với cơ sở; không đánh tráo nhóm.
- [Lưu/truy vết] Mỗi run có protocol, snapshot, nguồn/hash, bảng
  toàn bộ đường/nhóm/kết quả và nhật ký. Cache lỗi không tự ghi đè;
  run lỗi giữ FAILED. Chỉ FINISHED sau kiểm tra và tải lại toàn bộ
  artifact MLflow khớp checksum. Chưa dùng kết quả này làm quy tắc
  khuyến nghị trước kỳ hoặc bằng chứng trên test độc lập.

[Giao thức, file đầu ra và lệnh xác nhận mục 2](week9_batch.md).

- [Kiểm tra cục bộ, chờ sinh viên ngày 25/11/2026] Run
  `71c5bf3586404bd898eca563e3654682` FINISHED: 81 kịch bản/162 lượt
  ghép, 96.228 đường chuỗi–ứng viên, 9.771 replay khớp simulator
  gốc; 27 kiểm tra nhân tỷ lệ lưu kho đạt. Cơ sở khớp toàn bộ bảng
  ứng viên và bảng ghép tuần 8. 69 file tải lại từ MLflow khớp byte.
  Kiểm tra riêng đủ khóa, mẫu số, ngưỡng mục tiêu/dung sai của 41.724
  bộ ba được ghép; giữ null và tổng nhu cầu 0 đúng quy ước.
- [Kiểm thử] 14 tests mới đạt, Ruff đạt; toàn repo 684 passed
  (115,36 giây), hai cảnh báo cũ SQLAlchemy/MLflow và cache pytest.
  Run đầu lỗi định dạng metadata giữ FAILED; dự báo nguồn không
  sửa. Chưa commit mục 2, chưa làm biểu đồ hoặc kết luận độ nhạy.
- [Sinh viên xác nhận ngày 25/11/2026] Run
  `3e40465ccffa4361b773822d313f623e` FINISHED, 68 artifact khớp
  từng byte tham chiếu và đủ số lượt. 14 tests mới đạt (11,58 giây),
  toàn repo 684 passed (98,96 giây), một cảnh báo MLflow cũ. Chốt
  mục 2 để commit tiếng Anh, rồi dùng đúng run này cho biểu đồ mục 3.

## 56. Biểu đồ trên giao nhóm chuỗi (Tuần 9, mục 3)

- [Nguồn] Mục 2 commit `16cb2e5`, run sinh viên ghim
  `3e40465ccffa4361b773822d313f623e`. Exporter chỉ đọc artifact đã
  kiểm tra checksum và tính lại tổng hợp, không học, mô phỏng,
  chọn chính sách hoặc dùng nhu cầu test.
- [Quy tắc hình] Chi phí chính ghép đúng. Mỗi khung đường cong lấy
  giao id qua mọi giá trị x trước tính trung bình. Khi đổi lưu kho
  giữ mục tiêu cơ sở 95%; ba họ còn lại giữ lưu kho cơ sở 20%.
  Mức đáp ứng giữa các điểm x vẫn có thể đổi nên có hình service
  đi kèm L và mục tiêu. Tồn đầu vẫn đổi theo L như giao thức.
- [Đơn vị] Chi phí trung bình đều USD/chuỗi/168 ngày; service trên
  hình là trung bình đều tỷ lệ lượng. Tỷ lệ gộp theo lượng lưu cột
  riêng. Số chưa xác định không đổi thành 0; không giả định khoảng
  tin cậy. Tham số vận hành tiếp tục là giả định.
- [Phạm vi] Tám hình, bản đồ màu đủ 81 kịch bản, độ bao phủ giữ
  thất bại/no-demand và dung sai bổ sung. Nhóm riêng giữa các ô
  không được diễn giải thành tác động thuần của tham số. Exporter
  giữ xác nhận xem hình là pending để sinh viên xác nhận riêng.

[Cách đọc, hình đầu ra và lệnh xác nhận mục 3](week9_plots.md).

- [Kiểm tra cục bộ, chờ sinh viên] Run xuất hình
  `fc4b72d5c22b4c9598934d23e503d8d3` FINISHED: 8 PNG/8 SVG, đủ
  81 ô kịch bản, 324 điểm đường cong, 36 khung với 9.023 dòng id
  trong giao nhóm. Agent đã xem hình, có biên bản/hash riêng;
  sinh viên chưa xác nhận xem hình. 9 tests mới, Ruff đạt; toàn
  repo 693 passed (171,33 giây), hai cảnh báo cũ MLflow/cache.
  Chỉ bổ sung nhãn ở lượt cuối và kiểm tra lại xuất hình/9 tests;
  không thay dữ liệu nguồn hoặc các CSV tính số liệu.
- [Sinh viên xác nhận ngày 25/11/2026] Run hình
  `f238d1c7d22a4a5594b750916e954935` FINISHED, 27 artifact khớp
  từng byte bản đã xem. Sinh viên xác nhận xem được report.html;
  9 tests đạt (19,10 giây), toàn repo 693 passed (146,18 giây),
  một cảnh báo MLflow cũ. Có biên bản riêng, không sửa metadata
  lịch sử. Chốt mục 3 để commit rồi chuyển mục 4.

## 57. Phân rã chi phí và ca minh họa hậu kiểm (Tuần 9, mục 4)

- [Nguồn] Mục 3 commit `53deb0e`. Ghim batch sinh viên
  `3e40465ccffa4361b773822d313f623e` và bản hình đã xác nhận
  `f238d1c7d22a4a5594b750916e954935`; kiểm tra giao thức/checksum,
  chỉ đọc nhật ký/dự báo đã lưu, không huấn luyện hoặc mô phỏng mới.
- [Phép kiểm chứng] Tách chênh lưu kho theo tồn đơn vị-ngày và
  chênh phí đặt theo số lần đặt dương; đối chiếu toàn bộ cặp/tổng hợp
  với nguồn. Đây là giải thích kế toán, chưa xác định nguyên nhân
  gốc do mô hình hoặc chính sách. Chi phí vận hành vẫn là giả định.
- [Chọn ca] Sáu quy tắc lấy chênh USD tuyệt đối lớn nhất theo
  hướng/kịch bản/baseline khai báo, hòa theo id. Chọn sau khi biết
  validation, không là mẫu đại diện hoặc quy tắc đề xuất trước kỳ.
  Giữ cả một ca rẻ hơn và đủ coverage các ca không so được.
- [Causality] Kiểm tra s/S, r/Q, vị thế trước đặt, mọi quyết định
  và dự báo đúng mốc. Tổng nhu cầu tương lai chỉ để xem lại trong
  validation; kỳ vượt d_1773 để null, không lấy nhãn test. Cùng tỷ
  lệ lượng không bảo đảm cùng số ngày thiếu. Giữ tồn đầu theo L,
  pipeline cuối và giới hạn không thanh lý cuối kỳ.
- [Kiểm tra cục bộ, chờ sinh viên] Run
  `31a4f797f26c455a9027e838d25b0154` FINISHED: 83.448 cặp,
  324 dòng tổng hợp, sáu ca, không skipped; nguồn không đổi. 15 tests
  mới đạt; toàn repo 708 passed (126,67 giây), hai cảnh báo cũ
  SQLAlchemy/MLflow và cache pytest trong sandbox. Ruff đạt cho
  ba file code/test mới; quét cả repo còn 14 lỗi cũ ngoài mục này
  (notebook, evaluation và snapshot), giữ lịch sử bất biến.

[Ca đã đo, giới hạn và lệnh xác nhận mục 4](week9_loss_analysis.md).

- [Sinh viên xác nhận ngày 25/11/2026] Run
  `db79ffdd998e49bf942c19e4bd86c232` FINISHED, đủ số lượt và
  42 artifact khớp từng byte bản đã xem. Sinh viên xem được báo cáo;
  15 tests đạt (5,52 giây), toàn repo 708 passed (97,10 giây), một
  cảnh báo SQLAlchemy/MLflow cũ. Biên bản riêng, không sửa metadata
  run; chốt mục 4 để commit rồi viết phần kết quả mục 5.

## 58. Phần kết quả và độ nhạy (Tuần 9, mục 5)

- [Nguồn] Mục 4 commit `7d78fa3`. Tổng hợp ba run sinh viên đã xác
  nhận: batch `3e40465ccffa4361b773822d313f623e`, hình
  `f238d1c7d22a4a5594b750916e954935`, chẩn đoán
  `db79ffdd998e49bf942c19e4bd86c232`; đủ 137 artifact khớp hash.
- [Kết quả ghép đúng] Cơ sở phân vị cao hơn lịch sử 5,472703%; phí
  đặt 0 cao hơn ở 27/27 ô. Phí 0,10 rẻ hơn lịch sử ở 5/27 ô; phí
  1 rẻ hơn ở 17/27 ô. Toàn lưới là 22/81 ô rẻ hơn, 59/81 ô đắt
  hơn lịch sử. Đây là số ô tự chọn và phụ thuộc giao thức/nhóm,
  không phải xác suất hiệu quả trong kho thật.
- [Diễn giải] Không có ưu thế chi phí đồng nhất của phân vị. Khi
  phí 0, đổi chung tỷ lệ lưu kho dương chỉ tái tỷ lệ chi phí. Phí
  dương tạo đánh đổi; giữ ít hàng vẫn có thể tốn hơn do nhiều lần
  đặt. Quan sát kế toán chưa quy nguyên nhân gốc cho mô hình.
- [Giữ phạm vi] Validation phát triển, không thêm nhãn test; các
  lát cắt giữ giao id nhưng service và tồn đầu theo L có thể khác.
  Chưa có kiểm định độ chắc chắn, quy tắc tự chọn trước kỳ hoặc mở
  rộng L trong demo. Chi phí/giá trị hàng/vận hành vẫn là giả định.
- [Đầu ra tài liệu] Đã viết phần kết quả, bảng, liên kết đủ tám
  hình/ca minh họa và số liệu truy vết; không thêm code ứng dụng.
  Đủ năm mục tuần 9, phần viết chờ sinh viên đọc/góp ý; chưa bắt đầu
  cải tiến tuần 10 hoặc tự ghi nhận đã báo giảng viên.

[Báo cáo kết quả và độ nhạy](../reports/week9_sensitivity.md),
[phạm vi kiểm tra mục 5](week9_results.md).

## 59. Chẩn đoán theo nhóm và giai đoạn (Tuần 10, mục 1)

- [Phạm vi] Sinh viên yêu cầu bắt đầu tuần 10. Ghim batch validation
  đã xác nhận `3e40465ccffa4361b773822d313f623e`; không sửa lịch sử,
  huấn luyện, mô phỏng, chọn tham số hoặc chấm test mới.
- [Quy ước phân tích] Chia riêng theo cửa hàng và mã FOODS_1/2/3;
  chỉ đọc định danh từ snapshot, không dùng nhóm mức bán EDA toàn kỳ.
  Giữ đủ trạng thái ghép, tiền không so được để null. Phần chính ghép
  đúng lượng đáp ứng cả kỳ, tách khỏi dung sai tuần 9.
- [Quy ước thời gian] Chia đường kho liên tục thành sáu đoạn 28 ngày,
  không reset tồn/pipeline hay chọn lại tham số. Tổng các đoạn phải
  khớp toàn kỳ. Mức đáp ứng từng đoạn có thể khác, nên chênh tiền
  theo đoạn chỉ là phân rã, không khẳng định cùng service từng đoạn.
- [Chẩn đoán mô hình] Phân vị tổng chưa nhân scale được chấm trên
  đủ 297 chuỗi, từng kỳ tổng/phân vị/cửa sổ mốc dự báo. Chỉ nhãn
  kết thúc trong validation; tổng o+1..o+h vượt d_1773 không chấm.
  Coverage và sai lệch q−actual không phải mức đáp ứng kho hoặc
  bias dự báo trung bình; chưa quy nguyên nhân chi phí cho mô hình.
- [Kiểm tra cục bộ, chờ sinh viên] Run
  `17248132643643738ccf7e5da0d70e4d` FINISHED: 1.134 dòng nhóm,
  972 dòng thời gian, 248.076 cặp chuỗi/cửa sổ, 64.152 dòng điểm
  dự báo tổng; kiểm tra nguồn/checksum và cộng lại khớp. Cơ sở WI_1
  rẻ hơn lịch sử khoảng 0,49%, CA_3/TX_2 đắt hơn; chưa có quy tắc
  tự chọn trước kỳ. 16 tests mới và Ruff đạt, agent đã xem hình.
- [Điểm dừng] Chờ output/xác nhận sinh viên trước commit tiếng Anh;
  chưa làm nhóm bán nhiều/ít/ngắt quãng, cải tiến, đóng băng hoặc tag.
  Bước tiếp theo dùng nhóm tính từ train; không chọn bằng test.

[Giao thức và tiến độ tuần 10](week10_error_analysis.md),
[nhận xét nghiệp vụ](../reports/week10_error_analysis.md).

- [Sinh viên xác nhận ngày 26/11/2026] Run
  `9424b03964d54553a3babb626773b088` FINISHED, 14 artifact giống
  từng byte bản tham chiếu. Sinh viên xem được báo cáo; 16 tests
  mới đạt (3,14 giây), toàn repo 724 passed (69,33 giây), một cảnh
  báo SQLAlchemy/MLflow cũ. Chốt mục 1 để commit rồi làm mục 2.

## 60. Nhóm mức bán và ngày bán 0 từ train (Tuần 10, mục 2)

- [Trình tự] Mục 1 đã commit `75c87fd` sau xác nhận sinh viên.
  Mục 2 chỉ đọc train và kết quả validation đã xác nhận; không học,
  mô phỏng, chọn tham số, dùng nhãn test hoặc sửa lịch sử.
- [Quy tắc mô tả tự chọn] Tính trung bình/tỷ lệ ngày 0 trên ngày mở
  cửa từ lần bán dương đầu trong train d_1–d_1605, loại 25/12 giả
  định đóng cửa. Sắp theo trung bình rồi id, chia ba nhóm 99 chuỗi.
  Tách nhóm nhiều ngày 0 bằng ngưỡng >=50%; ngưỡng không phải chuẩn
  ngành hoặc được tối ưu theo kết quả. Không đọc nhóm EDA toàn kỳ.
- [Đã kiểm tra cục bộ] Có 154 chuỗi dưới ngưỡng 0,5 và 143 chuỗi
  từ ngưỡng; toàn bộ nhóm bán ít thuộc nhóm nhiều ngày 0. Giữ đủ
  sáu ô kết hợp, ô rỗng có n=0 và tiền null, không cộng các phân hoạch.
- [Kết quả có điều kiện] Cơ sở, cùng lượng đáp ứng cả kỳ trên nhóm
  ghép: phân vị/lịch sử chênh khoảng −0,28% / −4,77% / +10,85%
  theo nhóm bán ít/vừa/nhiều. Chưa là quy tắc lựa chọn chính sách.
  Giữ cả chưa đạt/chưa ghép/no-demand; tỷ lệ tiền có mẫu số 0 là null.
- [Chờ xác nhận] Run cục bộ `94fc4902f68846639ae6daf34c1573bb`
  FINISHED: 297 chuỗi, 81 kịch bản, 1.944 dòng so sánh, 2.592 dòng
  dự báo theo nhóm. 14 tests mới/Ruff đạt; nguồn và các phân hoạch
  cộng lại khớp. Chờ sinh viên chạy/xem/xác nhận trước commit mục 2.
  Cải tiến validation, đóng băng và test tồn kho chính chưa thực hiện.

[Giao thức mục 2](week10_segmentation.md),
[nhận xét nghiệp vụ](../reports/week10_segmentation.md).

- [Sinh viên xác nhận ngày 26/11/2026] Run
  `c6fe9dc5f5ce4027941dc667966521a3` FINISHED, 15 artifact giống
  từng byte bản tham chiếu. Sinh viên xem được báo cáo; 14 tests
  mới đạt (3,20 giây), toàn repo 738 passed (62,91 giây), một cảnh
  báo MLflow cũ. Chốt mục 2 để commit rồi thử cải tiến validation.

## 61. Thử chọn cấu hình trước giai đoạn chấm (Tuần 10, cải tiến 1)

- [Trình tự] Mục 2 commit `263f2de` sau xác nhận sinh viên. Giao
  thức/cổng đo trial ghi trước lần chạy, giữ lưới 108 ứng viên và
  ngưỡng/dự báo đã kiểm tra; không sửa lịch sử hoặc huấn luyện mới.
- [Giả định thí nghiệm] L=3, lưu kho 20%/năm, phí đặt 0, mục tiêu
  lượng 95%. Chọn cấu hình bằng 84 ngày đầu validation, khóa rồi
  chấm 84 ngày sau; toàn bộ là validation phát triển đã được xem,
  không là test độc lập mới. Không đọc nhãn test.
- [Trạng thái kho] Hai episode với tồn đầu chung giữa các phương
  pháp, tính theo mean/std 56 ngày trước mỗi episode và pipeline
  rỗng. Đây là snapshot giả định, không đường kho liên tục 168 ngày.
  Giá trị hàng vẫn lấy giá bán d_1605. Giữ đơn/tồn cuối episode.
- [Lựa chọn] Mỗi SKU chọn min tiền đạt mục tiêu trong quá khứ;
  phá hòa fill thấp hơn vẫn đạt, ít đơn, mã. So ba họ riêng và
  combined trong cả lưới. Không nhu cầu/không có ứng viên đạt thì
  không khuyến nghị, không gán cấu hình chưa đạt là hợp lệ.
- [Kiểm tra cục bộ, chờ sinh viên] Run
  `9836c4fc9f994dda9019d7ed66b4f5f8` FINISHED: 32.076 lượt chọn,
  1.188 dòng lựa chọn/trạng thái, 829 replay khớp simulator/metric
  gốc. 11 tests mới và Ruff đạt; toàn repo 749 tests đạt.
- [Kết quả] Trên giao 275 SKU chọn từ trước, tiền combined thấp
  hơn lịch sử 9,10% nhưng macro fill giảm 0,739 điểm phần trăm,
  pooled fill giảm 1,801 điểm phần trăm; cổng cải tiến false.
  Không coi là giảm chi phí cùng service hoặc thay demo. Chưa
  đóng băng/tag/test tồn kho chính; chờ xác nhận trước commit trial.

[Giao thức trial 1](week10_policy_selection.md),
[lệnh và kiểm tra](week10_policy_selection_results.md),
[nhận xét nghiệp vụ](../reports/week10_policy_selection.md).

- [Sinh viên xác nhận ngày 26/11/2026] Run
  `a48d318569c64a8db7245e06947ae9b7` FINISHED, 20 artifact giống
  từng byte bản tham chiếu, cổng false giữ nguyên. Sinh viên xem
  được báo cáo; 11 tests mới đạt (2,91 giây), toàn repo 749 passed
  (74,11 giây), một cảnh báo MLflow cũ. Chốt trial 1 để commit.

## 62. Biên đáp ứng khi chọn cấu hình (Tuần 10, cải tiến 2)

- [Trình tự] Trial 1 commit `b8270d6` sau xác nhận sinh viên.
  Trial 2 khai báo trước ba ngưỡng chọn 95/98/100%, chỉ thay yếu
  tố này; mục tiêu chấm tương lai luôn 95%. Ngưỡng là giả định
  thí nghiệm, không bảo đảm mức đáp ứng tương lai hoặc chuẩn ngành.
- [Giữ điều kiện] Giữ lưới 108, L=3, chi phí, mô hình, mốc và hai
  snapshot kho của trial 1. Chọn bằng 84 ngày đầu, chấm 84 ngày sau
  trên validation đã xem; không mở test hoặc huấn luyện mới.
- [Nhóm so] Baseline luôn là lịch sử chọn ở 95%, giữ cả 275 SKU
  đã chọn từ trước. Thiếu khuyến nghị trên bất kỳ SKU baseline
  nào thì cổng false và chênh tiền toàn nhóm null. Không đổi
  baseline hoặc loại SKU khó để tạo lợi thế.
- [Kết quả cục bộ, chờ sinh viên] Run
  `7f0b521e7e1741c58b646914518939df` FINISHED, profile 95% tái tạo
  chính xác nguồn; 3.564 lựa chọn, 1.880 đường canonical khớp.
  Mức 98% tăng số SKU đạt nhưng tiền tăng 4,06%, pooled fill thấp
  hơn baseline; mức 100% chỉ khuyến nghị 274/275. Cả ba cổng false.
- [Điểm dừng] 11 tests mới/Ruff đạt, nguồn cũ giữ nguyên. Đã chạy
  đủ ngân sách ba profile, chưa thêm mức hoặc thay demo. Chờ sinh
  viên chạy/xem/xác nhận trước commit, rồi tổng hợp kết luận/kế
  hoạch đóng băng và test tồn kho chính; chưa gắn tag hay mở test.

[Giao thức trial 2](week10_service_buffer.md),
[lệnh và kiểm tra](week10_service_buffer_results.md),
[nhận xét nghiệp vụ](../reports/week10_service_buffer.md).

- [Sinh viên xác nhận ngày 26/11/2026] Run
  `8521a75e4ee945ba8df3fb941e6c7274` FINISHED, 16 artifact giống
  từng byte bản tham chiếu; reference tái tạo True và không có
  profile đạt cổng. Sinh viên xem được báo cáo; 11 tests mới đạt
  (2,20 giây), toàn repo 760 passed (70,99 giây), một cảnh báo
  MLflow cũ. Chốt trial 2 để commit; chưa thay demo hoặc mở test.

## 63. Kết luận validation và kế hoạch đóng băng (Tuần 10, mục 3)

- [Trình tự] Trial 2 đã commit `af8d57e` sau xác nhận sinh viên.
  Đã tổng hợp bảy nguồn validation được xác nhận, kiểm tra 202
  artifact khớp checksum; không học/mô phỏng/test mới ở phần viết.
- [Kết luận có điều kiện] Cơ sở, đúng cùng lượng đáp ứng trên
  264 SKU, phân vị đắt hơn lịch sử 5,472703%; độ nhạy không cho
  ưu thế đồng nhất. Hai trial chưa đạt cổng, không đưa combined
  hoặc biên mới vào demo như khuyến nghị tốt hơn.
- [Giữ mục tiêu sản phẩm] Demo LightGBM tổng/ba chính sách vẫn
  giữ, tự chọn có hiệu quả chưa nghiệm thu. PyTorch là ứng viên
  đã thử, chưa có GRU tổng cho kho. Đóng gói/trải nghiệm tuần 11
  vẫn còn phải hoàn thiện, không coi báo cáo nghiên cứu là đủ.
- [Kế hoạch trước test] Khóa lựa chọn độc lập từng họ trên toàn
  validation cho đủ 81 kịch bản; không dùng matcher chọn lại bằng
  test. Không nhu cầu/ứng viên đạt giữ không khuyến nghị. Tính
  giá, tồn đầu và r/Q test từ quá khứ tới d_1773; hyperparameter
  giữ nguyên. Test chính d_1774–d_1941, không chọn tiếp bằng test.
- [Trạng thái] Có bản kết luận validation và kế hoạch 4A/4B/4C;
  chưa có đóng băng/tái huấn luyện đầy đủ/test tồn kho chính/tag
  cuối. File tiến độ Downloads có checkbox x, chưa thay bằng chứng
  artifact/Git hay xác nhận trình bày kết quả cuối với giảng viên.

[Kết luận validation](../reports/week10_validation_conclusions.md),
[kế hoạch đóng băng](week10_freeze_plan.md).

## 64. Hồ sơ khóa dự kiến trước test (Tuần 10, bước 4A)

- [Trình tự] Mục 3 commit `2a7352d`, có kết luận validation và
  giao thức đóng băng/tái tạo/test. 4A chỉ chuẩn bị hồ sơ và
  replay validation bằng ngưỡng đã lưu; không coi là fresh training.
- [Khóa lựa chọn] Đủ 81 kịch bản × 297 SKU × ba họ, chọn độc lập
  min tiền đạt mục tiêu trên validation; không dùng matcher/test
  để thay cấu hình. No-demand/no-feasible giữ không khuyến nghị,
  candidate_id/tham số null. Không nhận combined/biên mới là cải tiến.
- [Trạng thái test từ quá khứ] Giá tại d_1773 đại diện giá trị
  hàng, tồn đầu từ mean/std 56 ngày tới d_1773, pipeline rỗng;
  cùng giữa các chính sách trong SKU/L. Fixed r/Q tính một lần
  tới d_1773 bằng tham số khóa. Đây là giả định, không kho thật.
- [Kết quả cục bộ, chờ sinh viên] Run
  `e9fe0b01221a41a6808d6ee1e5a00a7e` FINISHED: 96.228 đường
  validation khớp chính xác nguồn, lựa chọn cơ sở tuần 6 khớp.
  Có 72.171 dòng khóa, 67.014 lượt khuyến nghị đạt validation,
  117 hash code/cấu hình. Cơ sở 270/279/291 có cấu hình; sáu ca
  không nhu cầu mỗi họ vẫn giữ. 12 tests mới/Ruff đạt, toàn repo
  772 tests đạt; chưa thay nguồn hoặc đọc nhãn test.
- [Giới hạn bước] ready_for_test và fresh_training_reproduced
  đều false. Chờ sinh viên xác nhận/commit 4A rồi làm fresh
  training/cache riêng ở 4B, trước 4C test chính. Chưa gắn tag
  hoặc xác nhận báo giảng viên Mốc 3.

[Giao thức và lệnh 4A](week10_freeze_preparation.md).

- [Sinh viên xác nhận ngày 26/11/2026] Run
  `efd45220cfcd4f38a6b6780a2db19d4e` FINISHED, 126 artifact giống
  từng byte bản tham chiếu; số đếm/cờ phạm vi khớp. Sinh viên xem
  được báo cáo; 12 tests mới đạt (2,31 giây), toàn repo 772 passed
  (66,14 giây), một cảnh báo MLflow cũ. Chốt 4A để commit, rồi làm 4B.

## 65. Tái huấn luyện validation để kiểm tra tái tạo (Tuần 10, bước 4B)

- [Trình tự] 4A đã commit `e40e029`. 4B dùng nguồn sinh viên xác nhận
  `efd45220cfcd4f38a6b6780a2db19d4e`, không sửa manifest hoặc metadata 4A.
  Giao thức ghi trước trong `week10_reproduction_protocol.md`; không đổi
  mô hình, seed, lưới hoặc giả định chi phí sau khi xem kết quả.
- [Ranh giới quan sát] Chỉ nạp sales/price tới d_1773 bằng bộ lọc parquet.
  Ghép lịch đến d_1794 từ calendar và metadata SKU, để sales/price tương
  lai null. Lịch/sự kiện/SNAP biết trước là giả định. Nhãn huấn luyện
  từng mốc kết thúc tại hoặc trước cutoff; chưa nạp/chấm nhãn test tồn kho.
- [Fresh training] Cache riêng chưa tồn tại cho từng L; từ chối cache đã
  có kể cả rỗng. Fit lại 54 LightGBM phân vị tổng, ba run MLflow mới với
  sáu mốc × ba mô hình mỗi run. Giữ 500 cây, bốn luồng và seed 29.
- [Kết quả cục bộ] Run `62cae2b65ab540ff9683971421fbb329` FINISHED,
  244,83 giây. 598.752 dự báo tổng khớp bit float64, sai số tối đa 0;
  ngưỡng nguyên, 96.228 đường ứng viên và 72.171 lựa chọn/trạng thái khóa
  khớp chính xác 4A, cùng coverage/nhóm/trạng thái đầu test. 21 artifact
  mới, 194 artifact nguồn và 117 hash code/cấu hình khóa đã đối chiếu.
- [Kiểm tra code] 26 tests mới và Ruff đạt; toàn repo 798 passed,
  1 warning cũ trong 68,10 giây. Chỉ kiểm tra cấu trúc/mã hóa/liên kết
  HTML, chưa xác nhận sinh viên đã chạy hoặc xem báo cáo 4B.
- [Giới hạn] Fresh training reproduced True, ready for test False;
  chờ sinh viên xác nhận rồi commit tiếng Anh và lập seal gắn commit/hash
  trước 4C. Tái tạo không chứng minh chính sách tốt hơn, không nhận các
  trial cải tiến chưa đạt, chưa có test tồn kho chính hoặc tag cuối.

[Giao thức 4B](week10_reproduction_protocol.md),
[kết quả và lệnh xác nhận](week10_reproduction.md).

- [Sinh viên xác nhận ngày 26/11/2026] Run 4B
  `4cf55a8e69904d84a62f4f970bace175` FINISHED, 21 checksum và 54 file
  mô hình mới đã kiểm tra; dự báo/lựa chọn/trạng thái khớp bản cục bộ.
  16 artifact giống từng byte, năm khác metadata ID/path/time; sai số
  dự báo tối đa 0. Sinh viên xem được báo cáo. 26 tests mới đạt trong
  3,63 giây; toàn repo 798 passed, 1 warning cũ trong 91,88 giây.
  Chốt 4B để commit; chưa có seal hoặc test tồn kho chính.

## 66. Chuẩn bị mã và kiểm tra trước thực thi test (Tuần 10, bước 4C)

- [Trình tự] 4B commit `f762ea5` sau xác nhận sinh viên. Hoàn thiện
  mã thực thi test và kiểm tra chuẩn bị trước khi chốt phiên bản. Mặc
  định lệnh chỉ nạp số bán/giá tới d_1773; calendar tới d_1962 được
  ghép theo giả định biết trước. Không chấm/huấn luyện test ở lượt này.
- [Khóa phiên bản] Chế độ thực thi yêu cầu các file mã/cấu hình/test/
  giao thức được Git theo dõi và khớp HEAD, commit 4B là tổ tiên; seal
  gắn commit/hash với 4A/4B và snapshot trước nạp nhãn. Lỗi giữ FAILED,
  không sửa nguồn cũ. Chờ sinh viên xác nhận rồi commit mã mới trước chấm.
- [Chỉ đường khóa] 72.171 dòng lựa chọn/trạng thái, 67.014 lượt có
  khuyến nghị, gộp còn 14.993 đường duy nhất theo SKU/họ/candidate/L:
  5.226/5.046/4.721 cho L=3/7/14. Không chạy lại toàn lưới ứng viên
  trên test. Dự kiến 54 lần fit theo lịch cố định, chưa thực hiện ở
  lệnh chuẩn bị. Tồn đầu, giá và r/Q test từ 4A phải khớp dựng lại.
- [So sánh] Giao nhóm từ validation giữ ca hụt mục tiêu trên test.
  Cùng đáp ứng chỉ lọc thụ động các đường khóa có nhu cầu dương/cùng
  lượng đáp ứng cả ba họ, không lọc theo đạt mục tiêu hoặc chọn lại.
  Từ chối khuyến nghị giữ null; test không nhu cầu khi đã có lựa chọn
  vẫn có tiền nhưng fill/đạt mục tiêu không xác định. Giữ giả định cũ.
- [Kết quả chuẩn bị cục bộ] Run `ce576c77d9ca485a80041410a3c035b8`
  FINISHED, đúng đủ số đếm. 13 artifact mới, 175 hash file thực thi và
  215 checksum nguồn đã đối chiếu. 28 tests mới/Ruff đạt, luồng đủ 81
  kịch bản được thử trên dữ liệu/dự báo giả lập trong pytest, không
  phải chấm test M5. Chỉ kiểm tra cấu trúc HTML, chưa có sinh viên xác
  nhận chạy/xem. Chưa có seal/run test tồn kho chính hoặc tag cuối.

[Giao thức thực thi test](week10_test_protocol.md),
[kết quả chuẩn bị và lệnh xác nhận](week10_test_preparation.md).

- [Kiểm tra toàn repo] 826 passed, 1 warning MLflow/SQLAlchemy cũ trong
  177,69 giây; cục bộ tắt plugin cache pytest, không bỏ test. Chưa ghi
  nhận sinh viên chạy/xem phần chuẩn bị mã test mới hoặc commit phần này.

- [Sinh viên xác nhận chuẩn bị] Run `d98b7e45e2324f07b79952899ce6b358`
  FINISHED, 13 artifact giống bản tham chiếu cuối, 175 hash file thực thi
  khớp. Sinh viên xem được báo cáo; 28 tests mới đạt (9,21 giây), toàn
  repo 826 passed, 1 warning cũ (157,00 giây). Chốt commit mã thực thi
  trước seal/chấm; chưa sửa các hồ sơ chuẩn bị thành đã chạy test.

## 67. Test tồn kho chính từ lựa chọn khóa (Tuần 10, bước 4C)

- [Phiên bản] Mã thực thi commit `2236da6` sau sinh viên xác nhận phần
  chuẩn bị. Seal chứa commit/175 hash và snapshot trước nạp nhãn; không
  thay mô hình, seed, lưới, lựa chọn hoặc giả định sau xem kết quả test.
- [Kết quả cục bộ, chờ sinh viên] Run `87b7843ad72a4eff84a0b12736e7c27a`
  FINISHED, đủ 81 kịch bản/297 SKU/54 mô hình mới, 14.993 đường và
  2.518.824 dòng ngày; 72.171 dòng kết quả/trạng thái giữ cả từ chối
  khuyến nghị, không nhu cầu và test hụt mục tiêu. 196 checksum artifact,
  175 file/snapshot và 54 file mô hình MLflow đã kiểm tra; nhật ký khớp
  tổng, cutoff đúng; nguồn/code/biên bản khóa giữ nguyên.
- [Đọc cơ sở có điều kiện] Trên giao nhóm validation 270 SKU, tiền lịch
  sử/phân vị 695,817068/711,524258 USD; pooled fill 94,878931/94,658375%.
  Phân vị không có ưu thế đồng thời tiền/service ở cơ sở. Chỉ 12 SKU có
  cùng lượng đáp ứng cả ba họ; tiền lịch sử/phân vị 19,134104/21,755414
  USD. Nhóm này là lọc thụ động hậu kiểm, không suy rộng toàn tập hoặc
  chọn lại tham số. Các con số chịu giả định vận hành/giá trị hàng cũ.
- [Phạm vi kiểm tra] 826 tests đã được sinh viên xác nhận trên cùng mã;
  không đổi code sau khóa. Kiểm tra cấu trúc HTML, chưa xác nhận sinh
  viên chạy/xem test chính. Chờ output/xác nhận trước commit kết quả và
  kết luận cuối/tag; chưa thay demo hoặc nhận trial chưa đạt là cải tiến.

[Kết quả cục bộ và lệnh xác nhận test](week10_test_execution.md).

- [Sinh viên xác nhận test chính] Run `f7b92cd5328643a7a806b13fd0d3b2c4`
  FINISHED, sinh viên xem được báo cáo. 196 artifact kiểm tra checksum;
  dự báo/ngưỡng/nhật ký/kết quả/summary/seal khớp bản cục bộ, chỉ khác
  metadata run mô hình mới. Đủ 54 file mô hình mới, 175 hash mã giữ
  nguyên; bộ 826 tests đã xác nhận vẫn áp dụng vì không đổi mã. Chốt
  commit kết quả trước kết luận cuối/tag, chưa ghi nhận báo giảng viên.

## 68. Chốt thí nghiệm và kết luận tuần 10

- [Nguồn] Kết quả test commit `bdf6088`, mã thực thi `2236da6`; run
  sinh viên `f7b92cd5328643a7a806b13fd0d3b2c4` khớp bản tham chiếu,
  193/196 artifact giống byte, ba khác metadata run mô hình. Kết luận
  trích từ đủ 81 kịch bản đã xác nhận, không đổi lựa chọn/đường/code.
- [Câu trả lời có giới hạn] Chưa chứng minh giảm tiền ổn định ở cùng
  service toàn tập. Trên giao nhóm validation, phân vị rẻ hơn lịch sử
  30 ô/đắt hơn 51 ô nhưng service khác. Nhóm đúng cùng lượng đáp ứng
  chỉ 4–36 SKU/ô: rẻ hơn 53 ô/đắt hơn 28 ô, cơ sở 12 SKU đắt hơn
  13,699672%. Đây là nhóm hậu kiểm nhỏ, không suy rộng hoặc chọn lại.
  Các ô không độc lập, số ô thắng không phải xác suất ngoài thực tế.
- [Phiên bản] Chốt tag `v1.0-experiments` trên commit kèm kết luận
  và nguồn đã xác nhận; không sửa seal hay di chuyển lịch sử cũ.
- [Trạng thái sản phẩm/Mốc 3] Có bảng cuối/độ nhạy/kết luận để sinh
  viên báo giảng viên, chưa ghi nhận đã gửi hoặc có phản hồi. Demo
  tối thiểu đã có; tự chọn/dự phòng có hiệu quả và Docker/môi trường
  sạch vẫn chưa nghiệm thu. Tuần 11 tiếp tục sản phẩm, không coi kết
  luận nghiên cứu là đủ; không dùng test để tìm tham số mới.

[Kết luận cuối tuần 10](../reports/week10_final_conclusions.md),
[bàn giao trạng thái](week10_closeout.md).

## 69. Bố cục và trạng thái xem xét thủ công của demo (Tuần 11, mục 1–2)

- [Nguồn] Kế thừa demo tuần 8 và kết luận/tag tuần 10. Tập con thực tế
  297 chuỗi, 99/cửa hàng; parquet 576.477 dòng. Giữ bundle ngày/tổng
  và đối chiếu validation ghim sẵn; không sửa thí nghiệm đã khóa.
- [Thiết kế] Bốn khối: dự báo, trạng thái kho/kịch bản, ba phương án,
  mô phỏng/so sánh. Mục 1 được ghi thành tài liệu; mục 2 chỉnh trên demo
  có sẵn, không huấn luyện khi chạy. FastAPI hiện chưa cần; Docker,
  README đầy đủ/máy sạch và ảnh/video vẫn là các mục sau.
- [Giới hạn khuyến nghị] Chưa có bộ chọn/dự phòng đạt cổng. Tất cả lần
  demo yêu cầu xem xét thủ công, không tự chọn chính sách kể cả khi
  replay đạt mục tiêu hoặc một cách rẻ hơn. Đây là từ chối tự chọn,
  không chứng minh tính năng dự phòng đạt hiệu quả. Tiêu chí sản phẩm
  tự chọn/dự phòng và môi trường sạch vẫn chưa đánh dấu hoàn tất.
- [Service quan sát] Đối chiếu đúng tổng nhu cầu/lượng đáp ứng nguyên;
  cùng vượt mục tiêu chưa là cùng service. Nhãn đạt ghi rõ trong mô
  phỏng; không nhu cầu vẫn không xác định, hụt mục tiêu vẫn giữ. Chỉ
  diễn giải kết quả replay, không dùng để thay quyết định trước đó.
- [Xuất kết quả] JSON kèm phạm vi validation demo và trạng thái từ chối
  tự chọn. Cờ test chưa chấm chỉ áp dụng lần demo, không mô tả tình trạng
  test tồn kho chính của cả dự án. Giả định và phép tính tuần 8 giữ nguyên.
- [Kiểm tra cục bộ] 34 tests demo đạt (24,75 giây); toàn repo 834 passed,
  một cảnh báo MLflow/SQLAlchemy cũ (201,76 giây); Ruff đạt. Máy chủ
  Streamlit riêng trả ready cho ca mặc định/tồn 0/không nhu cầu; JSON
  tải xuống giữ phạm vi và từ chối tự chọn. Đã dừng máy chủ kiểm tra.
- [Sinh viên xác nhận ngày 28/11/2026] 34 tests demo đạt (17,28 giây),
  toàn repo 834 passed, một cảnh báo cũ (154,13 giây); sinh viên mở/xem
  được UI. Code vẫn khớp hash kiểm tra cục bộ. Chốt mục 1–2 để commit;
  chưa suy ra sinh viên đã thử tất cả ca thủ công.
- [Giới hạn kiểm tra trực quan] Agent tìm thấy cửa sổ Firefox demo;
  host tab không khả dụng, yêu cầu quyền cửa sổ hết thời gian chờ.
  Chưa có ảnh hoặc xác nhận agent đã xem UI bằng mắt.
- [Bước tiếp theo] FastAPI hiện chưa cần vì demo gọi trực tiếp service
  Python, chưa có client thứ hai. Sinh viên yêu cầu deploy theo cách
  hướng dẫn từng bước và tự chạy lệnh/gửi output; không tự cài Docker,
  đổi WSL hoặc deploy hosting thay. Docker/máy sạch vẫn chưa nghiệm thu.

[Bố cục, kế hoạch tuần 11 và lệnh xác nhận](week11_demo.md).

## 70. Chuẩn bị image chạy demo (Tuần 11, mục 4)

- [Trình tự] Mục 1–2 đã commit `5be1b38` sau output sinh viên; FastAPI
  riêng hiện chưa cần. Sinh viên xác nhận Docker Engine Linux/amd64,
  context default kết nối được và chạy thành công hello-world. Đây
  chưa là xác nhận build/chạy image demo của dự án.
- [Đóng gói] Có Dockerfile, dockerignore, bộ thư viện demo riêng và
  `app.check_demo`. Giữ 67 phiên bản tương ứng lock nghiên cứu; không
  sửa lock Windows. Image chỉ chạy demo đã lưu dự báo, không cài
  PyTorch/huấn luyện lại. GRU ngày vẫn có trong bundle để đối chiếu;
  điều này không thay vai trò ứng viên PyTorch trong nghiên cứu.
- [Nguồn] Chép đủ code, sáu cấu hình/metadata, theme, parquet nguyên
  trạng, bundle và đối chiếu tuần 8 được ghim. File parquet vẫn có
  các kỳ train/valid/test; tầng planning giới hạn tới d_1773. Không
  chép raw M5/MLflow database/toàn bộ lịch sử vào image; không đổi
  checksum hoặc kết quả cũ để đóng gói. Không chấm test tồn kho mới.
- [Kiểm tra cục bộ] Bộ demo và bản chép nguồn riêng chạy PASSED trên
  venv Windows tạm; pip check đạt. Luồng Streamlit mặc định/GRU/bảng
  đối chiếu chạy được trong môi trường riêng. Thiếu parquet trả lỗi,
  không tạo MLflow run. 34 tests demo đạt (26,96 giây), Ruff đạt.
- [Phạm vi] Bộ lọc SDK kiểm tra context đủ 117 file/19.366.255 byte;
  đây chưa là dung lượng image hoặc xác nhận build Docker CLI/Linux.
  Base image giữ nhánh Python 3.12, chưa ghim digest; cần ghi image ID
  và log build thực tế, chưa hứa hai build giống từng byte.
- [Chờ sinh viên] Sinh viên tự build, gửi log rồi được hướng dẫn chạy
  và đối chiếu container; agent không thực thi Docker/deploy thay.
  Chưa commit mục 4, nghiệm thu môi trường sạch hoặc triển khai hosting.

[Giải thích file, lệnh build và điểm dừng xác nhận](week11_docker.md).

- [Sinh viên xác nhận build] Đã nhận log Docker CLI build thành công,
  image `m5-inventory-demo:week11` ID `5ef7892dd064...`. Nền resolve
  digest `44cf1793efa7...`; code đóng gói vẫn khớp biên bản chuẩn bị.
  Linux/Python 3.12.16 cài thư viện/pip check đạt và kiểm tra demo
  PASSED; lượng đặt/đáp ứng/chi phí/các ca giới hạn khớp tham chiếu.
  Context báo 19,38 MB, chưa có kích thước image từ inspect. Không
  sửa bản ghi chuẩn bị hoặc thí nghiệm cũ; chưa mở/chấm test mới.
- [Chờ chạy container] Hướng dẫn sinh viên tự chạy cổng 8502, kiểm
  tra server/health/script, lấy image inspect và xác nhận UI. Chưa
  coi build thành công là đã mở được demo trong container; chưa
  commit mục Docker hoặc nghiệm thu máy sạch/hosting.

- [Sinh viên xác nhận container ngày 29/11/2026] Endpoint ok, health
  healthy, script PASSED trên Linux/Python 3.12.16; JSON kết quả khớp
  bước build. ID image khớp `5ef7892dd064...`, nền linux/amd64, kích
  thước 967.635.635 byte. Sinh viên mở được UI và tải JSON. Code vẫn
  khớp hash, không chạy/chọn tham số hoặc chấm test tồn kho mới.
- [Chốt phạm vi] Chốt mục Docker để commit tiếng Anh: môi trường
  Linux đóng gói chạy cục bộ theo hướng dẫn. Chưa thử máy vật lý thứ
  hai/hosting, chưa tự xem nội dung file tải xuống hoặc mọi thao tác
  thủ công từ lời xác nhận mở UI. Tiêu chí tổng hợp còn cần README
  hoàn chỉnh và ảnh/video; sinh viên chưa chụp và muốn được hướng dẫn.

## 71. README tổng hợp và chuẩn bị ảnh demo (Tuần 11, mục 5–6)

- [Trình tự] Docker đã commit `f974c6f` sau output container/UI/tải
  JSON sinh viên xác nhận. Phần này chỉ cập nhật tài liệu, không đổi
  code hoặc rebuild image, huấn luyện/chấm test mới.
- [README] Có lệnh cài môi trường, dữ liệu/nguồn cần chuẩn bị, chạy
  Docker/Windows, kiểm tra, tái tạo nghiên cứu ở checkout riêng của
  tag đã chốt và liên kết giao thức. Không hứa nghiên cứu tái tạo từ
  checkout trống thiếu dữ liệu/cache/MLflow; tách lịch sử triển khai
  khỏi hướng dẫn hiện tại, giữ giới hạn và giả định.
- [Tiêu chí môi trường] Đã có README và bằng chứng container Linux
  sạch trong phạm vi đóng gói; cập nhật tiêu chí tương ứng. Không
  đánh dấu tự chọn/dự phòng có hiệu quả hoặc đã thử máy vật lý khác.
- [Ảnh còn chờ] Sinh viên trả lời chưa lưu ảnh/video. Chuẩn bị hướng
  dẫn chụp phạm vi/dự báo, ca mặc định, ca tồn 0 hụt mục tiêu và lưu
  JSON cùng thư mục. Chưa có ảnh/video được nhận hoặc xác nhận agent
  đã xem live UI. Chưa chuyển sang tuần 12 chỉ vì file tiến độ có x.

[Hướng dẫn chụp và tên file cần gửi](week11_walkthrough.md).

## 72. Nghiệm thu ảnh/JSON và chốt tuần 11 (30/11/2026)

- [Bằng chứng thật] Sinh viên tự thao tác demo, lưu bốn PNG và JSON
  ca mặc định, yêu cầu agent kiểm tra/chốt commit. Agent đã xem các
  ảnh và đọc JSON; đây không phải kiểm tra trực tiếp browser bởi agent.
- [Ca mặc định] Ảnh xác nhận đúng WI_1 / FOODS_2_148 / d_1633, tồn 5,
  đang về 4; lượng đặt 0 / 0 / 15, hàng phân vị về d_1636. Ba cách
  cùng đáp ứng 21/21, chi phí 0,318663 / 0,284888 / 0,599145 USD theo
  giả định mô phỏng; không suy rộng hiệu quả từ một SKU/kỳ minh họa.
- [Ca tồn 0] Một ảnh gộp đủ bảng/cảnh báo, lượng đặt 7 / 7 / 20,
  đáp ứng 19 / 18 / 19 trên nhu cầu 21. Cả ba chưa đạt 95%, mức đáp
  ứng khác nhau; giữ hai cảnh báo. Không cần chụp lại hoặc quay video.
- [JSON đã kiểm tra] Request/kỳ mô phỏng/bundle/lượng đặt/đáp ứng/chi
  phí khớp biên bản container. Giữ phạm vi validation và trạng thái
  xem xét thủ công, `selected_policy=null`. Cờ chưa chấm test chỉ mô
  tả lần demo; không mô tả toàn bộ lịch sử test của dự án. Lưu file gốc
  và SHA-256 trong biên bản mới, không sửa bản ghi container trước đó.
- [Chốt tuần] Đủ checklist tuần 11 trong phạm vi Docker Linux cục bộ,
  README và bộ ảnh/JSON đã đọc. FastAPI riêng là tùy chọn chưa cần;
  chưa có máy vật lý thứ hai/hosting. Tự chọn/dự phòng có hiệu quả vẫn
  chưa đạt, không đánh dấu hoàn tất toàn bộ tiêu chí sản phẩm.
- [Kiểm tra lần chốt] Chỉ bổ sung tài liệu/bằng chứng; kiểm tra JSON,
  checksum và `git diff --check` đạt. Không đổi code, chạy lại huấn
  luyện/kiểm thử toàn bộ hoặc chấm test tồn kho mới. Bàn giao báo
  cáo/slide tuần 12 với kết quả và giới hạn đã được giữ nguyên.

[Biên bản và các ảnh/JSON](week11_walkthrough.md#biên-bản-nghiệm-thu-ngày-30112026).

## 73. Đối chứng bổ sung cho dự báo phân vị từng ngày (22/12/2026)

- [Phạm vi theo yêu cầu sinh viên] Chỉ thêm baseline/báo cáo đối chiếu
  dự báo ngày tuần 4; không thay mô hình, demo hoặc thí nghiệm tồn kho.
- [Quy tắc chốt trước chạy] Phân vị thực nghiệm q05/q50/q90/q95 từ 56
  ngày lịch kết thúc tại mốc, nội suy linear, giữ ngày bán 0 và loại
  ngày đóng cửa. Giữ bốn giá trị suốt 28 ngày, cập nhật khi sang mốc
  tiếp theo; không tìm cửa sổ tốt nhất theo test.
- [Nguồn] Giữ dự báo LightGBM validation `6677b9628294457fb1a3df04056875d1`
  và test `6bb24de09d644f58bbaa63ab0a608ad2`. Cùng 297 SKU/cửa sổ/scorer,
  gộp trung bình cửa sổ trong SKU rồi trung bình đều qua SKU. Nhóm mức
  bán chỉ từ train. Test đã xem: đối chiếu hồi cứu, không holdout mới.
- [Kết quả cục bộ, chờ sinh viên] Run `8463e48a1e1c43db8b8f4199b5998283`
  FINISHED; pinball trung bình bốn mức LightGBM thấp hơn baseline
  4,9564% validation và 5,6807% test. Test q05 kém hơn 4,1045%, còn
  q50/q90/q95 tốt hơn; không nhận mọi phân vị đều cải thiện. Khoảng
  LightGBM rộng hơn, vẫn có crossing. Chưa kiểm định ý nghĩa thống kê.
- [Tách biệt kết quả] Không fit, không tạo MLflow run; nguồn giữ nguyên
  checksum, điểm LightGBM tính lại khớp summary gốc. CSV/report/protocol
  và metadata lưu UUID riêng. Không thay báo cáo tuần 4 đã chốt hoặc
  diễn giải pinball thành mức đáp ứng hàng/tiết kiệm chi phí.
- [Trình tự] Kiểm tra cục bộ và gửi lệnh sinh viên chạy/xem; chờ output
  và xác nhận trước khi commit tiếng Anh, chưa sang đầu mục khác.
- [Kiểm tra cục bộ] 12 ca mới nằm trong toàn bộ 846 tests đạt (209,86
  giây), một cảnh báo MLflow/SQLAlchemy cũ; Ruff đạt. Kiểm tra lại
  19 checksum nguồn/12 artifact đầu ra và nhóm train khớp tuần 4.
  Cache pytest tùy chọn bị tắt do quyền thư mục, không bỏ test.

[Giao thức/lệnh chạy](daily_quantile_baseline.md),
[kết quả đối chiếu](../reports/daily_quantile_baseline_results.md).

- [Yêu cầu commit trực tiếp ngày 22/12/2026] Sau trao đổi kết quả,
  sinh viên yêu cầu "commit đi bạn". Chốt phần đã kiểm tra cục bộ
  để commit tiếng Anh theo yêu cầu mới; chưa nhận output sinh viên
  chạy lại hoặc xác nhận đã xem report. Giữ nguyên bản ghi chạy và
  kiểm tra ban đầu, không đổi chúng thành xác nhận sinh viên.

## 74. Validation dự báo ngày với lịch sử chung 1.000 ngày

- [Phạm vi] Theo yêu cầu sinh viên, thử riêng cửa sổ d_942–d_1941,
  chỉ huấn luyện/chấm validation d_1606–d_1773; không nạp doanh số/giá
  test, không thay dữ liệu, mô hình, demo hoặc kết quả tồn kho gốc.
- [Hoạt động trước cửa sổ] Ngày bán dương đầu tiên muộn nhất d_937.
  Trước d_942 chỉ dùng để xác nhận SKU đã bắt đầu bán. Giữ ngày bán 0
  trong cửa sổ và toàn bộ warm-up của đặc trưng nằm trong cửa sổ.
- [Kiểm soát thí nghiệm] Giữ 23 đặc trưng, q05/q50/q90/q95, 500 cây,
  seed 29, bốn luồng và lịch fit/stride 28 theo cấu hình hiệu lực nguồn.
  Mọi SKU có cùng số origin/nhãn ở mỗi mốc; nhóm train chỉ để mô tả,
  giữ theo bản gốc. Không tuning hoặc đổi nhãn sau xem kết quả.
- [Kết quả cục bộ] Run `fb9c314c9fd94e3f84d47b959b8faeb5` FINISHED,
  24 lần fit/297 SKU/49.896 dự báo validation. Pinball trung bình bốn
  mức 0,388573, so gốc 0,392214 và baseline 56 ngày 0,412667: giảm
  0,9282% và 5,8386%. q50/q90 cải thiện, q95 kém nhẹ, q05 bằng nhau;
  crossing và số SKU coverage dưới 90% tăng. Chưa cải thiện toàn diện.
- [Lịch sử dùng] Train danh nghĩa đầu có 664 ngày lịch, nhưng sau
  warm-up/căn khối nhãn, mỗi SKU có 22 origin/616 nhãn, tổng 182.952
  dòng. Đầu vào sớm nhất dùng d_961, nhãn bắt đầu d_990; không nói mọi
  ngày danh nghĩa đều trở thành nhãn. Train mở rộng từ d_942 qua sáu mốc.
- [Kiểm tra] 11 tests mới đạt; toàn repo 857 passed, một cảnh báo cũ
  (114,81 giây); Ruff đạt. 22 nguồn/32 artifact/24 checkpoint và bản
  sao MLflow khớp checksum; summary gốc raw/clipped tái tạo đúng.
- [Giới hạn và trình tự] Validation phát triển đã xem, chưa kiểm định
  ý nghĩa thống kê; cắt lịch sử và cân bằng số mẫu diễn ra đồng thời.
  Không sửa giới hạn chọn tập con cũ. Chờ sinh viên chạy/xem/xác nhận
  trước commit tiếng Anh; chưa tích hợp bản thử vào sản phẩm.

[Giao thức và lệnh chạy](common_window_quantile_validation.md),
[kết quả](../reports/common_window_quantile_validation_results.md).

- [Sinh viên xác nhận output] Run `be5cd61034aa471e9d4e498361681630`
  FINISHED, 22 nguồn khớp; 30/32 artifact giống byte bản tham chiếu,
  hai khác biệt do đường dẫn run và thời gian báo cáo. 24 mô hình
  giống hash, dự báo và bảng điểm tái tạo đúng. 11 tests mới/857 tests
  toàn repo đạt (9,03/65,78 giây), một cảnh báo cũ. Chốt đầu mục để
  commit tiếng Anh theo quy trình. Chưa có xác nhận riêng đã mở report;
  không suy ra kiểm chứng độc lập hoặc hiệu quả đặt hàng từ lần chạy lại.
