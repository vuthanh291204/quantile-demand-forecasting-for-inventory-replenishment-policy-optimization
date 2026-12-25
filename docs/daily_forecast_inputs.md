# Đặc trưng dự báo doanh số từng ngày

Một dòng ứng với một cặp sản phẩm–cửa hàng, một ngày chốt t và một ngày cần dự báo t+h, với h từ 1 đến 28. Tất cả 28 ngày cùng dùng lịch sử đến hết t. Ngày t+h chỉ cung cấp thông tin lịch giả định đã biết. Doanh số t+h chỉ dùng làm nhãn huấn luyện hoặc đối chiếu khi chấm điểm. Giá bán tương lai không đi vào mô hình.

| Đầu ra trước khi sắp thứ tự phân vị | Số cột | Nhãn học | Ý nghĩa |
|---|---:|---|---|
| Điểm, `block_rate` | 13 | Lượng bán ngày đích chia mức nền b | Học mức điều chỉnh so với sức bán gần đây, nhân lại b để ra đơn vị hàng |
| Q05 và Q50, mỗi mức một mô hình | 23 | Lượng bán ngày đích | Cận dưới của khoảng 90% và trung vị |
| Q90 và Q95, mỗi mức một mô hình | 36 | Lượng bán ngày đích | Hai mức nhu cầu cao, Q95 là cận trên của khoảng 90% |

Q50 là trung vị, có thể khác kết quả hồi quy điểm. Bản hiệu chỉnh dự báo điểm dùng cùng 13 cột và nhân thêm hệ số từ các đợt đã kết thúc sau khi dự báo. E5, E6 và E7 giữ bộ cột của mô hình phân vị kết hợp. Trọng số huấn luyện không phải cột đầu vào.

## 1. Tám cột dùng chung

| Tên | Ý nghĩa và lý do dùng |
|---|---|
| `store_id` | Mã cửa hàng, giúp phân biệt hành vi mua tại các địa điểm. |
| `dept_id` | Mã ngành hàng, giúp các sản phẩm cùng nhóm chia sẻ quy luật bán. |
| `day_of_week` | Thứ của ngày đích, từ 0 là thứ Hai đến 6 là Chủ nhật. Nhận diện chu kỳ tuần. |
| `day_of_month` | Ngày trong tháng của ngày đích, nhận diện nhịp mua đầu hoặc cuối tháng. |
| `has_event` | Ngày đích có ít nhất một sự kiện trong lịch M5 hay không. |
| `is_closed` | Cờ đóng cửa ngày 25/12 theo giả định của dự án. |
| `snap` | Ngày đích có cờ chương trình hỗ trợ mua thực phẩm SNAP tại bang của cửa hàng hay không. Có thể liên quan tới thời điểm mua hàng. |
| `horizon` | Số ngày từ mốc chốt đến ngày đích, giúp một mô hình phân biệt dự báo gần và xa. |

## 2. Năm cột bổ sung cho dự báo điểm

| Tên | Ý nghĩa và lý do dùng | Q90, Q95 cũng dùng |
|---|---|---|
| `ewm_10` | Trung bình mũ của tối đa 112 ngày, trọng số giảm một nửa sau 10 ngày. Ưu tiên sức bán gần đây. | Không |
| `zero_share_56` | Tỷ lệ ngày mở cửa có doanh số 0 trong 56 ngày. Nhận diện bán gián đoạn. | Có |
| `weekday_ratio` | Sức bán cùng thứ với ngày đích so với trung bình dài hạn. Trên 1 nghĩa là thứ này thường bán mạnh hơn. | Có |
| `recent_ratio` | Trung bình 28 ngày so với trung bình dài hạn. Trên 1 gợi ý sức bán gần đây tăng. | Có |
| `days_since_sale_112` | Số ngày lịch kể từ ngày mở cửa gần nhất có bán. Bằng 0 nếu bán tại t. Nếu chưa bán trong cửa sổ, dùng độ dài lịch sử quan sát được, tối đa 112 ngày. | Có |

Hai tỷ lệ cộng 0,25 vào cả tử và mẫu trước khi chia để ổn định các chuỗi bán ít. Trung bình dài hạn tính trên tối đa 112 ngày. Ví dụ, nếu dự báo Chủ nhật, mô hình so sánh trung bình các Chủ nhật đã qua với trung bình mọi ngày mở cửa trong cùng cửa sổ.

Dự báo điểm dùng tổng cộng 8 + 5 = 13 cột. Mức nền b bằng giá trị lớn hơn giữa 0,1 và `ewm_10`. Cột `ewm_10` vẫn giữ giá trị thực kể cả khi bằng 0. Các mã định danh sản phẩm riêng, giá bán và IQR không tham gia cấu hình điểm này.

## 3. Mười lăm cột bổ sung cho cả bốn phân vị

| Tên | Số cột | Ý nghĩa và lý do dùng |
|---|---:|---|
| `origin_sales` | 1 | Lượng bán đúng ngày t. Cho biết tình trạng gần nhất. |
| `origin_sales_lag_7`, `origin_sales_lag_14`, `origin_sales_lag_28` | 3 | Lượng bán tại t−7, t−14 và t−28. Các mốc lùi từ t, không lùi từ ngày đích. |
| `origin_sales_roll_mean_7`, `origin_sales_roll_mean_28` | 2 | Trung bình bán trong 7 và 28 ngày kết thúc ở t. Phân biệt mức bán ngắn hạn và trung hạn. |
| `origin_sell_price` | 1 | Giá bán đã quan sát tại t. Bổ sung thông tin về mức giá của mặt hàng. |
| `item_id`, `state_id` | 2 | Mã sản phẩm và bang, giúp nhận diện khác biệt sản phẩm và địa lý. |
| `event_name_1`, `event_name_2` | 2 | Tên tối đa hai sự kiện ở ngày đích, giúp phân biệt từng dịp. |
| `event_type_1`, `event_type_2` | 2 | Loại sự kiện, giúp chia sẻ quy luật giữa các sự kiện cùng loại. |
| `month`, `year` | 2 | Tháng và năm ngày đích, biểu diễn mùa vụ và thay đổi theo năm. |

Q05 và Q50 dùng tổng cộng 8 + 15 = 23 cột.

## 4. Mười ba cột bổ sung cho Q90 và Q95

Bốn cột trùng với mô hình điểm là `zero_share_56`, `weekday_ratio`, `recent_ratio` và `days_since_sale_112`. Chín cột còn lại gồm các giá trị dưới đây.

| Tên | Số cột | Ý nghĩa và lý do dùng |
|---|---:|---|
| `mean_56`, `mean_112` | 2 | Trung bình bán trong tối đa 56 và 112 ngày, giúp xác định mức bán dài hạn. |
| `ewm_14` | 1 | Trung bình mũ với trọng số giảm một nửa sau 14 ngày, phản ứng chậm hơn `ewm_10`. |
| `std_56` | 1 | Độ lệch chuẩn trong 56 ngày, đo mức phân tán của lượng bán. |
| `positive_mean_56` | 1 | Lượng bán trung bình của riêng những ngày có bán trong 56 ngày. Bằng 0 nếu không có ngày bán. |
| `weekday_mean` | 1 | Mức bán tuyệt đối vào cùng thứ với ngày đích, dùng tối đa 16 tuần. |
| `iqr_mean_56` | 1 | Trung bình mở cửa sau khi giới hạn các mức cao bất thường. Dùng cùng trung bình gốc để mô hình nhận diện phần tăng đột biến. |
| `iqr_spikes_56` | 1 | Số lần bán vượt ngưỡng trong 56 ngày. Phân biệt đột biến hiếm với đột biến thường xuyên. |
| `iqr_origin_spike` | 1 | Ngày t có vượt ngưỡng hay không, cho biết quan sát mới nhất có bất thường không. |

Q90 và Q95 dùng tổng cộng 23 + 4 + 9 = 36 cột. Sau dự báo, sắp tăng dần bốn phân vị của cùng một ngày và chặn dưới tại 0. Khi phân vị ban đầu bị đảo, giá trị sau sắp xếp có thể chuyển vị trí.

## Quy ước dữ liệu

- Các thống kê lịch sử giữ ngày bán 0 và loại ngày đóng cửa. Riêng trung bình dương và phép tính ngưỡng IQR chỉ dùng ngày mở cửa có bán. Các độ trễ theo ngày lịch vẫn giữ đúng vị trí ngày.
- Với IQR, tính Q1 và Q3 từ lượng bán dương của 56 ngày trước và gồm cả ngày chốt. Ngưỡng trên là Q3 + 1,5 × (Q3 − Q1). Chỉ áp dụng khi có ít nhất 10 ngày bán dương và Q3 lớn hơn Q1. Giữ nguyên nhãn và lịch sử gốc.
- Cửa sổ dài hơn phần lịch sử có sẵn chỉ dùng các quan sát từ d_942 đến t. Tập huấn luyện cần đủ lịch sử để xác định độ trễ 28 ngày.
- Việc đưa một cột vào đầu vào không đảm bảo cây sử dụng cột đó. Hiệu quả của các bộ cột được đo chung, chưa tách riêng tác dụng của từng biến.

## Cột nào thực sự xuất hiện trong cây?

Đối chiếu sáu lần huấn luyện của cấu hình hiện tại, trước E5–E7. Mỗi số đếm là số cột khác nhau xuất hiện ở ít nhất một nút chia trong sáu lần. Cột chia thường xuyên chưa chắc là cột giúp giảm sai số nhiều nhất.

| Đầu ra | Đưa vào | Đã chia nhánh | Ba cột xuất hiện nhiều nhất ở nút chia |
|---|---:|---:|---|
| Điểm | 13 | 13 | `recent_ratio`, `days_since_sale_112`, `zero_share_56` |
| Q05 | 23 | 7 | `item_id`, `origin_sales_roll_mean_7`, `origin_sales_roll_mean_28` |
| Q50 | 23 | 18 | `item_id`, `origin_sales_roll_mean_7`, `origin_sales_roll_mean_28` |
| Q90 | 36 | 34 | `item_id`, `horizon`, `days_since_sale_112` |
| Q95 | 36 | 34 | `item_id`, `horizon`, `days_since_sale_112` |

Ba cột IQR xuất hiện trong cây Q90 và Q95. Riêng Q05, dù cây có chia nhánh, đầu ra gốc tại cả 49.896 dòng validation đều bằng 0. Cận dưới này không phân biệt sản phẩm hay ngày dự báo. Do đó nên xem thêm pinball của từng phân vị và độ rộng khoảng khi giải thích độ phủ.

[So sánh dự báo điểm và phân vị](../reports/daily_validation_results.md) · [Đặc trưng lịch sử](../src/data/daily_features.py) · [Mô hình điểm](../src/forecast/daily_rate.py) · [Trọng số E5–E7](../src/forecast/weighted_quantiles.py)
