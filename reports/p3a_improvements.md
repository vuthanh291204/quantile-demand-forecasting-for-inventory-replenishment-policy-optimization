# Cải tiến dự báo doanh số và ứng dụng vào quyết định đặt hàng

**Kết quả chính.** Trên 84 ngày cuối của tập validation, P3a đáp ứng 53.741 trong 56.524 đơn vị nhu cầu (95,08%). Chi phí mô phỏng là 473,14 USD, thấp hơn 5,89% so với phương pháp thống kê lịch sử H. Cả hai cùng đạt mục tiêu 95% trên toàn tập, nhưng P3a thiếu thêm 86 đơn vị. Kết quả này là cơ sở chọn P3a cho ứng dụng.

## 1. Đồng bộ lịch sử quan sát

Trong 297 chuỗi sản phẩm–cửa hàng, lần bán đầu tiên muộn nhất là ngày d_937. Cửa sổ chung 1.000 ngày bắt đầu ở d_942 và kết thúc ở d_1941. Cách chia này loại phần lịch trước khi sản phẩm bắt đầu bán và giữ các ngày bán bằng 0 trong cửa sổ. Các chuỗi có cùng số ngày quan sát, dù số ngày phát sinh giao dịch vẫn khác nhau.

Huấn luyện ban đầu sử dụng 664 ngày từ d_942 đến d_1605. Mỗi mẫu gắn ngày chốt t và chân trời h với doanh số tại t + h, trong đó h từ 1 đến 28. Chỉ các khối có đủ nhãn đã quan sát mới tham gia huấn luyện. Ở đợt đầu, mỗi chuỗi đóng góp 616 nhãn, tổng cộng 182.952 mẫu. Sau mỗi đợt dự báo 28 ngày, lịch sử được mở rộng bằng các ngày đã kết thúc. Sáu đợt validation từ d_1606 đến d_1773 tạo 49.896 dự báo cho mỗi phương pháp.

Khi giữ nguyên cấu hình LightGBM, việc đổi cửa sổ làm pinball loss trung bình giảm từ 0,392214 xuống 0,388573. Phần test d_1774–d_1941 chưa được dùng để đánh giá cấu hình mới.

## 2. Chuẩn hóa nhãn và điều chỉnh trọng số huấn luyện

### Dự báo điểm

Để mô hình học chung trên các sản phẩm bán ở quy mô khác nhau, đặt b là trung bình mũ của tối đa 112 ngày gần nhất, với trọng số giảm một nửa sau 10 ngày và b tối thiểu 0,1. LightGBM học tỷ lệ y/b. Khi dự báo, nhân tỷ lệ với b và chặn kết quả âm về 0.

Cấu hình `block_rate` dùng trọng số `b^1,5 / max(RMSE_khối, 0,25)`. RMSE của khối đo sai khác giữa mức nền b và 28 nhãn đã biết trong khối huấn luyện. Khối biến động mạnh so với mức nền có ảnh hưởng thấp hơn khi các điều kiện khác như nhau. Cách xử lý này giữ lại các đợt tăng bán có thật, tránh xóa hàng loạt quan sát vượt ngưỡng IQR. Trọng số chỉ áp dụng khi huấn luyện.

| Phương pháp | RMSSE ↓ | MAE ↓ |
|---|---:|---:|
| Trung bình trượt 28 ngày | 0,7058 | 1,5342 |
| ETS theo tuần | 0,7024 | 1,4658 |
| LightGBM học trực tiếp | 0,7115 | 1,5019 |
| **LightGBM block_rate** | **0,6901** | **1,4387** |
| LightGBM block_rate hiệu chỉnh sai lệch | 0,6942 | 1,4643 |

RMSSE đo sai số sau khi quy đổi theo mức biến động lịch sử từng chuỗi. Một chuỗi có lịch sử không đổi nên chỉ tính được RMSSE cho 296 chuỗi. MAE đo sai số tuyệt đối trung bình theo đơn vị hàng. Cấu hình block_rate giảm RMSSE 1,75% so với ETS và tốt hơn ở cả sáu đợt, dù tổng dự báo thấp hơn thực tế 7,53%.

Nhân dự báo với tỷ lệ tổng thực tế trên tổng dự báo của những đợt đã kết thúc giúp đưa sai lệch tổng về +0,78%. Tuy nhiên RMSSE tăng lên 0,6942. Hai phương án đặt hàng dùng điểm đã hiệu chỉnh (P2 và P3b) đều tốn hơn 520 USD ở kỳ sau với sàn hiệu chỉnh 95,5%. P3a sử dụng dự báo điểm chưa nhân hệ số hiệu chỉnh sai lệch này.

### Dự báo phân vị

LightGBM giữ hàm pinball chuẩn. Phương pháp cải tiến thay cách biểu diễn nhãn, cách kết hợp đầu ra và trọng số đóng góp của từng mẫu. Pinball loss càng thấp, dự báo càng phù hợp với phân vị cần ước lượng.

| Thử nghiệm | Pinball trung bình ↓ | Nhận xét |
|---|---:|---|
| Phân vị thực nghiệm 56 ngày | 0,412667 | Mốc lịch sử |
| E0 | 0,388573 | LightGBM trên cửa sổ chung |
| E1 | 0,391072 | Chia theo mức bán 28 ngày, sai số tăng |
| E2 | 0,389412 | Biến đổi log(1 + y), sai số tăng |
| Kết hợp theo phân vị | 0,385676 | Giữ cách học gốc cho Q05, Q50 và dùng bản mở rộng cho Q90, Q95 |
| **E5** | **0,385331** | Trọng số giảm một nửa sau 365 ngày |
| E6 | 0,386204 | Trọng số giảm một nửa sau 180 ngày |
| E7 | 0,405988 | Giảm trọng số của sản phẩm bán nhiều |

E0–E2 là kết quả trước sắp thứ tự. Từ bản kết hợp, bốn đầu ra được sắp tăng dần từng ngày và chặn dưới tại 0. Để đo riêng tác động của E5, so với bản kết hợp có cùng hậu xử lý.

Với nhãn cách ngày chốt huấn luyện a ngày, E5 gán trọng số `2^(−a/365)`, sau đó chuẩn hóa trọng số về trung bình 1. Một quan sát cách ngày chốt 365 ngày đóng góp bằng một nửa quan sát tại ngày chốt. Khi đánh giá, tất cả phương pháp dùng cùng cách chấm điểm. E5 giảm pinball loss **6,62% so với lịch sử** và **0,089% so với bản kết hợp**, tốt hơn bản kết hợp ở 3/6 đợt.

Khoảng Q05–Q95 của E5 có độ phủ 94,17% và độ rộng trung bình 5,668 đơn vị. Q05 bằng 0 ở toàn bộ dự báo nên độ phủ chủ yếu phản ánh tỷ lệ doanh số không vượt Q95. Độ phủ đo số quan sát nằm trong khoảng, còn mức đáp ứng kho đo số đơn vị nhu cầu được phục vụ.

## 3. Chuyển dự báo ngày thành quyết định đặt hàng

Mỗi cuối ngày, vị thế kho I bằng tồn còn lại cộng hàng đang về. Gọi M là nhu cầu trong 3 ngày chờ hàng, G là lượng bù cho 7 ngày tiếp theo và B là đại lượng phản ánh bất định. Ba phương án cùng sử dụng các công thức sau.

- Ngưỡng đặt hàng `s = ceil(M + k × B)`.
- Mức bổ sung `S = s + max(1, ceil(G))`.
- Nếu cửa hàng mở và I ≤ s, đặt S − I đơn vị. Các trường hợp khác đặt 0. Hàm ceil làm tròn lên số nguyên.

| Phương án | M và G | B |
|---|---|---|
| H | M là trung bình 54 tổng trượt 3 ngày trong 56 ngày gần nhất. G bằng 7 lần trung bình ngày | Độ lệch chuẩn mẫu của 54 tổng đó |
| P1 | Cộng dự báo điểm ngày 1–3 để có M và ngày 4–10 để có G | Giống H |
| **P3a** | Giống P1 | Căn tổng bình phương của ba khoảng cách Q95 − Q50 trong 3 ngày chờ hàng |

Ở P3a, `B = √(Δ₁² + Δ₂² + Δ₃²)` với `Δᵢ = Q95ᵢ − Q50ᵢ`. Dự báo điểm cho biết cần bao nhiêu hàng theo mức bán dự kiến. Khoảng cách từ trung vị đến phân vị cao phản ánh khả năng nhu cầu vượt mức thông thường. B là chỉ báo dùng để tính dự phòng, không có diễn giải xác suất 95% cho tổng ba ngày. Do thang đo B khác nhau, cần so sánh lượng dự phòng k × B thay vì chỉ so giá trị k.

## 4. Hiệu chỉnh k với biên an toàn 0,5 điểm phần trăm

**Hệ số k nhân với B để ra số đơn vị dự phòng.** Trong [cấu hình lịch sử gốc](../configs/inventory_historical.toml) và [demo ban đầu](../configs/inventory_planning.toml), k = 1 tương ứng với dự phòng bằng một độ lệch chuẩn của các tổng 3 ngày. Ở thí nghiệm so sánh trên cả 168 ngày, H còn có mốc tham chiếu k = 0,45. Bảng kết quả cuối sử dụng công thức H gốc với k được chọn lại theo cùng quy trình với P1 và P3a.

1. **Đặt mục tiêu vận hành 95%.** Mức đáp ứng gộp bằng tổng số đơn vị phục vụ được chia cho tổng nhu cầu của tất cả chuỗi trong kỳ.
2. **Thử thêm biên 0,5 điểm phần trăm.** Nhu cầu ở kỳ sau có thể thay đổi. Để có khoảng dự phòng cho sự thay đổi này, nâng sàn khi chọn tham số từ 95% lên 95,5%. Biên này được cộng vào mục tiêu hiệu chỉnh, không cộng vào k hoặc lượng hàng.
3. **Chọn k trên 84 ngày đầu, d_1606–d_1689.** Với mỗi phương án, chạy 201 giá trị từ 0 đến 2, bước 0,01. Trong các cấu hình đạt sàn, lấy cấu hình có chi phí thấp nhất. Mỗi phương án có một k chung cho toàn bộ 297 chuỗi.
4. **Khóa k và mô phỏng 84 ngày sau, d_1690–d_1773.** Mỗi phương án bắt đầu với cùng tồn kho tính từ lịch sử đến d_1689 và chưa có hàng đang về. Dự báo cập nhật mỗi ngày theo thông tin đã có. Mục tiêu đánh giá vẫn là 95%.

Ví dụ ở 84 ngày đầu, P3a với k = 0,10 đạt 95,27%, chi phí 502,16 USD. Cấu hình này chưa đạt sàn 95,5%. Với k = 0,11, mức đáp ứng đạt 95,74%, chi phí 502,47 USD, thấp nhất trong các cấu hình P3a đạt sàn. Vì vậy k = 0,11 được giữ cho kỳ sau.

| Phương án | k khi chọn ở 95% | Đáp ứng kỳ sau | k khi chọn ở 95,5% | Đáp ứng kỳ sau | Chi phí kỳ sau với biên (USD) | Thiếu với biên |
|---|---:|---:|---:|---:|---:|---:|
| H | 0,33 | 94,52% | 0,46 | 95,23% | 502,73 | 2.697 |
| P1 | 0,10 | 94,58% | 0,17 | 94,70% | 474,35 | 2.994 |
| **P3a** | 0,08 | 94,67% | **0,11** | **95,08%** | **473,14** | **2.783** |

Khi thêm biên, mức đáp ứng kỳ sau của P3a tăng từ 94,67% lên 95,08%, còn chi phí thay đổi từ 474,06 xuống 473,14 USD. Việc tăng k có thể làm thay đổi thời điểm đặt và số lượng mỗi đơn. Chi phí không nhất thiết tăng đều theo k.

**Lý do chọn P3a.** Với biên 0,5 điểm phần trăm, P3a có chi phí thấp nhất trong các phương án đạt mục tiêu 95%. So với H, chi phí giảm 29,60 USD, mức đáp ứng giảm 0,15 điểm phần trăm và lượng thiếu tăng 86 đơn vị. So với P1, P3a giảm 1,21 USD và phục vụ thêm 211 đơn vị. Chênh lệch được tính từ số liệu trước làm tròn.

## 5. Minh họa và phạm vi kết luận

Với sản phẩm FOODS_1_190 tại CA_3 cuối ngày d_1689, tồn kho là 9 và đang về 4 đơn vị. P3a dự báo M = 10,886, G = 25,432 và B = 10,235. Lượng dự phòng là 0,11 × 10,235 ≈ 1,126 đơn vị. Khi đó s = ceil(12,012) = 13 và S = 13 + 26 = 39. Vị thế kho 13 vừa chạm ngưỡng, nên đặt 39 − 13 = **26 đơn vị**. P1 có ngưỡng 12 nên chưa đặt, còn H đề xuất 32 đơn vị.

Mô phỏng dùng doanh số M5 làm đại diện nhu cầu, kể cả khi kho mô phỏng hết hàng. Chi phí lưu kho tính theo 20% giá bán tại d_1605 mỗi năm, phí đặt đơn bằng 0. Chi phí chưa gồm giá mua hoặc thiệt hại do mất bán. Trong 287 chuỗi có nhu cầu ở kỳ sau, 179 chuỗi đạt 95% với P3a. Mức đáp ứng gộp chịu ảnh hưởng lớn hơn từ sản phẩm bán nhiều.

Hai giai đoạn đều thuộc validation. Dù đã khóa k trước kỳ sau, việc lựa chọn mô hình và biên an toàn vẫn dựa trên kết quả validation. Vì vậy có thể kết luận P3a giảm chi phí trong kịch bản khảo sát khi cùng đáp ứng mục tiêu chung. Chưa đủ bằng chứng để khẳng định P3a luôn tốt hơn H ở cùng mức phục vụ hoặc trên dữ liệu độc lập.

## Nguồn đối chiếu

- [Cửa sổ chung](common_window_quantile_validation_results.md) · [Chuẩn hóa E1 và E2](quantile_scaling_validation_results.md)
- [Dự báo điểm và phân vị](daily_validation_results.md) · [Trọng số E5, E6 và E7](weighted_quantile_validation_results.md)
- [Thiết kế mô phỏng và các phương án](daily_policy_validation_results.md) · [Lưới k trong kỳ đầu](simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90/early_grid.csv) · [Kết quả kỳ sau](simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90/later_comparison.csv)
