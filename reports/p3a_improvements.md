# Các cải tiến được sử dụng trong ứng dụng dự báo và đề xuất đặt hàng

Ứng dụng dùng LightGBM dự báo doanh số từng ngày trong 28 ngày tới. Dự báo điểm ước lượng lượng hàng cần bán. Các phân vị mô tả mức bất định, giúp xác định lượng dự phòng khi chờ hàng về. Hai đầu ra này cùng tham gia vào quyết định đặt hàng.

## Tóm tắt năm cải tiến

| Nội dung | Phương pháp và kết quả trên validation |
|---|---|
| 1. Đồng bộ lịch sử quan sát | Dùng cửa sổ chung 1.000 ngày cho 297 chuỗi. Pinball loss giảm từ 0,392214 xuống 0,388573 khi chỉ thay cửa sổ. |
| 2. Chuẩn hóa dự báo điểm | Học tỷ lệ doanh số trên mức bán nền và điều chỉnh trọng số theo từng khối 28 ngày. RMSSE thấp hơn ETS 1,75%. |
| 3. Cải tiến dự báo phân vị | Nhận diện đột biến bằng IQR, chọn đầu vào theo phân vị và áp dụng pinball loss có trọng số thời gian. Pinball loss trung bình thấp hơn phân vị lịch sử 56 ngày 6,62%. |
| 4. Kết hợp dự báo với chính sách (s, S) | Dùng dự báo điểm để tính nhu cầu trong 3 ngày chờ hàng và 7 ngày tiếp theo. Dùng chênh lệch Q95 − Q50 để tính dự phòng. |
| 5. Hiệu chỉnh và kiểm chứng mức đáp ứng | Chọn k trên 84 ngày đầu với sàn 95,5%. Trong 84 ngày tiếp theo, phương án chính đáp ứng 95,08% tổng nhu cầu và giảm 5,89% chi phí mô phỏng so với thống kê lịch sử. |

## 1. Đồng bộ lịch sử quan sát

Lần bán đầu tiên muộn nhất trong 297 chuỗi sản phẩm–cửa hàng là ngày d_937. Cửa sổ chung 1.000 ngày từ d_942 đến d_1941 bảo đảm tất cả sản phẩm đã bắt đầu bán trước khi cửa sổ mở. Các ngày doanh số bằng 0 trong cửa sổ vẫn được giữ lại để phản ánh tần suất bán thực tế.

Huấn luyện ban đầu dùng 664 ngày từ d_942 đến d_1605. Mỗi chuỗi đóng góp 616 nhãn, tổng cộng 182.952 mẫu. Sau mỗi đợt dự báo 28 ngày, lịch sử được mở rộng bằng những quan sát đã có. Sáu đợt validation từ d_1606 đến d_1773 tạo 49.896 dự báo cho mỗi phương pháp. Khi giữ nguyên cấu hình LightGBM và chỉ thay cửa sổ lịch sử, pinball loss trung bình giảm từ 0,392214 xuống 0,388573.

## 2. Dự báo điểm theo mức bán gần đây

Mỗi sản phẩm có quy mô bán khác nhau. Để mô hình học được mức tăng giảm tương đối, trước tiên tính mức bán nền b bằng trung bình mũ của tối đa 112 ngày gần nhất. Trọng số giảm một nửa sau 10 ngày. Mức nền tối thiểu là 0,1 để tránh chia cho 0.

LightGBM học tỷ lệ doanh số ngày đích trên mức nền (y/b). Dự báo được nhân lại với b để trở về đơn vị hàng và chặn dưới tại 0. Trong huấn luyện, mỗi khối 28 ngày nhận trọng số `b^1,5 / max(RMSE_khối, 0,25)`. RMSE của khối đo sai khác giữa b và 28 nhãn đã quan sát. Với cùng mức nền, khối có biến động lớn đóng góp ít hơn vào hàm mất mát. Cách này vẫn giữ các đợt tăng bán đột biến trong dữ liệu.

| Phương pháp | RMSSE ↓ | MAE (đơn vị) ↓ |
|---|---:|---:|
| Trung bình trượt 28 ngày | 0,7058 | 1,5342 |
| ETS theo tuần | 0,7024 | 1,4658 |
| **LightGBM theo mức bán gần đây** | **0,6901** | **1,4387** |

RMSSE đo sai số theo mức biến động lịch sử của từng chuỗi. MAE là sai số tuyệt đối trung bình. LightGBM giảm RMSSE **1,75% so với ETS** và tốt hơn ở cả sáu đợt. Một chuỗi có lịch sử không đổi nên RMSSE chỉ tính được trên 296 chuỗi. Tổng lượng dự báo vẫn thấp hơn thực tế 7,53%.

## 3. Cải tiến dự báo phân vị

### 3.1. Nhận diện ngày bán tăng đột biến bằng IQR

Một ngày bán cao bất thường có thể phản ánh đợt tăng nhu cầu thực tế. Nếu xóa ngày đó, mô hình dễ mất thông tin cần thiết để học các mức nhu cầu cao. Vì vậy, dự án giữ nguyên doanh số gốc và nhãn huấn luyện, đồng thời tạo ba đặc trưng giúp phân biệt sức bán thông thường với các đợt tăng đột biến.

Tại mỗi ngày chốt, xét riêng từng chuỗi sản phẩm–cửa hàng trong tối đa 56 ngày gần nhất, gồm cả ngày chốt và bỏ qua ngày đóng cửa. Tính tứ phân vị thứ nhất Q1 và thứ ba Q3 trên **các ngày bán dương** để nhiều ngày bán 0 không làm ngưỡng quá thấp. Khi có ít nhất 10 ngày bán dương và Q3 > Q1, ngưỡng trên U được tính theo khoảng tứ phân vị IQR.

$$
IQR = Q_3-Q_1,\qquad U = Q_3 + 1{,}5\,IQR.
$$

Ngày có doanh số lớn hơn U được đánh dấu là ngày bán đột biến. Khi chưa đủ điều kiện, mô hình dùng trung bình thông thường và không đánh dấu ngày nào.

| Đặc trưng | Cách tính và vai trò |
|---|---|
| `iqr_mean_56` | Trung bình các ngày mở cửa, gồm cả ngày bán 0. Chỉ khi tính trung bình này, thay giá trị vượt U bằng U để một ngày tăng vọt ít ảnh hưởng đến mức nền. |
| `iqr_spikes_56` | Đếm số ngày vượt U để phân biệt đợt tăng hiếm gặp với hiện tượng lặp lại. |
| `iqr_origin_spike` | Đánh dấu ngày chốt có vượt U hay không để mô hình nhận diện tín hiệu tăng đột biến mới nhất. |

Ví dụ, nếu Q1 = 2 và Q3 = 6 thì U = 12. Ngày bán 20 đơn vị được tính là một lần tăng đột biến. Giá trị đóng góp vào trung bình có giới hạn là 12, còn doanh số gốc vẫn là 20.

Ba đặc trưng IQR chỉ thuộc bộ đầu vào mở rộng của **Q90 và Q95**. Kiểm tra 12 mô hình đã lưu cho thấy cả ba đặc trưng đều xuất hiện ở các nút chia trong từng mô hình của sáu đợt. Kết quả này xác nhận mô hình có sử dụng IQR. Thí nghiệm chưa đo riêng mức giảm sai số do IQR đem lại.

### 3.2. Kết hợp đầu ra và áp dụng pinball loss có trọng số thời gian

Các phân vị thấp và cao có đặc điểm khác nhau. Q05 và Q50 dùng bộ đầu vào cơ sở, còn Q90 và Q95 dùng bộ mở rộng để mô tả tốt hơn những ngày bán nhiều. Sau dự báo, bốn giá trị được sắp tăng dần theo từng ngày và chặn dưới tại 0 để tránh đảo thứ tự phân vị.

Với sai số $e_i=y_i-\hat q_{\tau,i}$ tại phân vị $\tau$, LightGBM giữ hàm pinball chuẩn cho từng quan sát. Dự án thay đổi mức đóng góp của các quan sát vào mục tiêu huấn luyện bằng tham số `sample_weight`.

$$
\rho_\tau(e)=\max\{\tau e,(\tau-1)e\},\qquad
L_\tau=\frac{\sum_i w_i\,\rho_\tau(e_i)}{\sum_i w_i},
\qquad w_i=2^{-a_i/365}.
$$

Hai tham số có vai trò khác nhau. Phân vị $\tau$ quyết định mức phạt dự báo thiếu và dư. Ở Q95, dự báo thấp hơn thực tế một đơn vị chịu mất mát 0,95, còn dự báo cao hơn một đơn vị chịu mất mát 0,05. Trọng số $w_i$ quyết định mức ảnh hưởng của mẫu theo tuổi nhãn $a_i$, tính từ ngày của nhãn tới ngày chốt huấn luyện. Nhãn cũ hơn 365 ngày có ảnh hưởng bằng một nửa khi cùng sai số và cùng phân vị. Trọng số được chuẩn hóa về trung bình 1 khi huấn luyện. Khi đánh giá, các phương pháp đều dùng pinball loss không có trọng số thời gian.

| Phương pháp | Pinball trung bình ↓ | Độ phủ Q05–Q95 | Độ rộng trung bình |
|---|---:|---:|---:|
| Phân vị lịch sử 56 ngày | 0,412667 | 93,62% | 5,11 |
| Kết hợp theo phân vị, trọng số đều | 0,385676 | 94,50% | 5,767 |
| **Kết hợp theo phân vị, ưu tiên dữ liệu gần đây** | **0,385331** | **94,17%** | **5,668** |

Pinball loss giảm **6,62% so với lịch sử**. Riêng việc ưu tiên dữ liệu gần đây giúp giảm thêm 0,089% so với trọng số đều và tốt hơn ở 3/6 đợt. Độ phủ đo tỷ lệ quan sát nằm trong khoảng dự báo. Q05 bằng 0 trên toàn bộ dự báo nên độ phủ ở đây chủ yếu phản ánh tỷ lệ doanh số không vượt Q95.

### 3.3. Lý do lựa chọn Q95

Mục tiêu dự báo là xây dựng khoảng trung tâm có độ phủ danh nghĩa 90%. Chia đều 10% còn lại cho hai phía cho ta cận dưới Q05 và cận trên Q95. Nếu dùng Q90 làm cận trên và vẫn giữ Q05 làm cận dưới, độ phủ danh nghĩa chỉ còn 85%. Do doanh số rời rạc và có nhiều ngày bán 0, độ phủ thực nghiệm có thể khác mức danh nghĩa.

Khi đặt hàng, chênh lệch Q95 − Q50 cho biết mức nhu cầu cao cách trung vị bao xa. Ví dụ, ở ngày đầu tiên sau mốc d_1689 của FOODS_1_190 tại CA_3, Q50 ≈ 3,10 và Q95 ≈ 8,81. Khoảng cách 5,71 đơn vị góp vào tính dự phòng trong thời gian chờ hàng. Đây là lý do tận dụng cận trên đã có của dự báo ngày. Chưa có thí nghiệm thay riêng Q95 bằng Q90 hoặc Q99 rồi hiệu chỉnh lại k để kết luận mức nào tối ưu cho đặt hàng.

**Mục tiêu đặt hàng là đáp ứng ít nhất 95% tổng số đơn vị nhu cầu với chi phí thấp nhất trong các cấu hình được thử.** Q95 hỗ trợ mục tiêu này bằng cách mô tả mức nhu cầu cao của từng ngày. Tỷ lệ ngày có nhu cầu không vượt Q95 và tỷ lệ đơn vị hàng được phục vụ có mẫu số khác nhau.

Ví dụ, giả sử kho có sẵn 10 đơn vị vào đầu mỗi ngày. Trong 100 ngày, có 95 ngày khách cần 10 đơn vị và 5 ngày khách cần 30 đơn vị. Kho đủ hàng trong 95% số ngày nhưng chỉ phục vụ được 1.000 trong 1.100 đơn vị nhu cầu, tức 90,91%. Những ngày thiếu hàng có thể thiếu nhiều đơn vị. Vì vậy dự án hiệu chỉnh k và đo trực tiếp tỷ lệ đáp ứng theo lượng trong mô phỏng.

## 4. Đưa dự báo vào chính sách đặt hàng (s, S)

Cuối mỗi ngày, vị thế kho I bằng tồn còn lại cộng hàng đang về. M là nhu cầu trong 3 ngày chờ hàng, G là lượng cần bù trong 7 ngày tiếp theo và B phản ánh độ bất định trong thời gian chờ.

| Phương án trên giao diện | Nhu cầu M và G | Đại lượng B để tính dự phòng |
|---|---|---|
| **Dự báo điểm + phân vị** | Cộng dự báo điểm ngày 1–3 để có M và ngày 4–10 để có G | Căn tổng bình phương của ba chênh lệch Q95 − Q50 theo ngày trong thời gian chờ |
| Dự báo điểm + dự phòng lịch sử | Cùng dự báo điểm với phương án chính | Độ lệch chuẩn mẫu của 54 tổng trượt 3 ngày trong 56 ngày gần nhất |
| Thống kê lịch sử | M là trung bình của 54 tổng trượt trên. G bằng 7 lần trung bình ngày trong 56 ngày | Cùng độ lệch chuẩn lịch sử |

Phương án chính dùng `B = √(Δ₁² + Δ₂² + Δ₃²)`, trong đó `Δᵢ = Q95ᵢ − Q50ᵢ`. Chênh lệch càng lớn, lượng dự phòng k × B càng cao với cùng k. B là chỉ báo độ phân tán phía trên trung vị, không phải phân vị 95% của tổng nhu cầu.

- Ngưỡng đặt hàng `s = ceil(M + k × B)`.
- Mức bổ sung `S = s + max(1, ceil(G))`.
- Nếu cửa hàng mở và I ≤ s, đặt S − I đơn vị. Các trường hợp khác đặt 0. Hàm ceil làm tròn lên số nguyên.

Ví dụ trong ứng dụng, sản phẩm FOODS_1_190 tại CA_3 ngày d_1689 có 9 đơn vị tồn và 4 đang về. Với M = 10,886, G = 25,432 và B = 10,235, lượng dự phòng bằng 0,11 × 10,235 ≈ 1,126. Ngưỡng s = 13 và mức bổ sung S = 39. Vị thế kho 13 vừa chạm ngưỡng nên ứng dụng đề xuất đặt **26 đơn vị**.

## 5. Hiệu chỉnh hệ số dự phòng và kết quả đặt hàng

Trong [cấu hình lịch sử ban đầu](../configs/inventory_historical.toml), k = 1 tương ứng với dự phòng bằng một độ lệch chuẩn của các tổng 3 ngày. Khi đưa dự báo vào công thức, thang đo B thay đổi. Vì vậy từng phương án được hiệu chỉnh riêng theo cùng mục tiêu chi phí và mức đáp ứng.

1. Trên 84 ngày đầu validation (d_1606–d_1689), mỗi phương án thử 201 giá trị k từ 0 đến 2, bước 0,01. Mức đáp ứng gộp bằng tổng số đơn vị bán được chia cho tổng nhu cầu.
2. Để dự phòng mức đáp ứng có thể giảm ở kỳ sau, cộng thêm **0,5 điểm phần trăm** vào mục tiêu 95% khi chọn k. Trong số cấu hình đạt ít nhất 95,5%, chọn cấu hình có chi phí thấp nhất. Với phương án chính, k = 0,10 chỉ đạt 95,27%. Giá trị k = 0,11 đạt 95,74% và có chi phí thấp nhất trong các cấu hình đạt sàn.
3. Giữ nguyên k trong 84 ngày tiếp theo (d_1690–d_1773). Các phương án bắt đầu với cùng trạng thái kho, cập nhật dự báo theo thông tin đã quan sát và được đánh giá theo mục tiêu **95%**.

| Phương án | k | Đã phục vụ | Thiếu | Đáp ứng gộp | Chi phí (USD) |
|---|---:|---:|---:|---:|---:|
| **Dự báo điểm + phân vị** | **0,11** | **53.741** | **2.783** | **95,08%** | **473,14** |
| Dự báo điểm + dự phòng lịch sử | 0,17 | 53.530 | 2.994 | 94,70% | 474,35 |
| Thống kê lịch sử | 0,46 | 53.827 | 2.697 | 95,23% | 502,73 |

**Lý do lựa chọn.** Phương án dự báo điểm kết hợp phân vị có chi phí thấp nhất trong các phương án đạt mục tiêu 95%. So với thống kê lịch sử, chi phí giảm 29,60 USD (5,89%) và mức đáp ứng giảm 0,15 điểm phần trăm. So với dự báo điểm dùng dự phòng lịch sử, phương án chính giảm 1,21 USD và phục vụ thêm 211 đơn vị. Chênh lệch tính từ số liệu trước làm tròn.

**Diễn giải lượng thiếu.** Cùng nhu cầu 56.524 đơn vị, phương án chính thiếu 56.524 − 53.741 = 2.783 đơn vị. Thống kê lịch sử thiếu 56.524 − 53.827 = 2.697 đơn vị. Chênh lệch **86 đơn vị** là tổng nhu cầu bị mất thêm do hết hàng trong 84 ngày trên 297 chuỗi. Mức đáp ứng 95% cho phép thiếu tối đa 2.826 đơn vị trong kỳ này, nên cả hai vẫn đạt mục tiêu.

**Giới hạn.** Mô phỏng dùng doanh số M5 đại diện nhu cầu. Chi phí gồm lưu kho theo 20% giá bán mỗi năm và phí đặt đơn bằng 0, chưa tính thiệt hại do mất bán. Kết quả phản ánh mức đáp ứng gộp trên validation. Chưa thể suy ra mức tiết kiệm thực tế, mức đáp ứng của từng sản phẩm hay hiệu quả trên tập test độc lập.

## Nguồn đối chiếu

- [Cách tính IQR](../src/data/daily_features.py) · [Huấn luyện có trọng số](../src/forecast/weighted_quantiles.py) · [Danh mục mô hình đã lưu](quantiles/weighted_validation/60927012ef3c48868659e0a59d0e3e0d/models.csv)

- [Cửa sổ chung](common_window_quantile_validation_results.md) · [Dự báo điểm và phân vị](daily_validation_results.md) · [Trọng số theo thời gian](weighted_quantile_validation_results.md)
- [Thiết kế mô phỏng và các phương án](daily_policy_validation_results.md) · [Lưới k trong kỳ đầu](simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90/early_grid.csv) · [Kết quả kỳ sau](simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90/later_comparison.csv)
