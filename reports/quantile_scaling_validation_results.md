# E1 và E2 trên cửa sổ chung 1.000 ngày

**Giữ E0 làm mốc dự báo ngày.** Trên toàn bộ 297 chuỗi, E0 có pinball
trung bình thấp nhất. E2 cho khoảng hẹp hơn và ít đảo thứ tự hơn, nhưng
có thêm 5 chuỗi có độ phủ dưới mức danh nghĩa 90%. Chưa có cơ sở thay
đồng loạt E0 bằng E1 hoặc E2.

[Giao thức và lệnh chạy](../docs/quantile_scaling_validation.md) ·
[Bảng kết quả đầy đủ](quantiles/scaling_validation/db495721b4514d96b7c5909278619266/report.md) ·
[Thông tin lần chạy](quantiles/scaling_validation/db495721b4514d96b7c5909278619266/run_info.json)

## Kết quả chính

Huấn luyện mở rộng từ d_942, bắt đầu với 664 ngày. Mỗi phương pháp
dự báo cùng 49.896 lượt SKU–ngày trên 6 đợt validation. Tham số cây,
lịch phát dự báo và cách chấm giống nhau. Dùng lại dự báo E0, kiểm tra
điểm tính lại với báo cáo nguồn. Huấn luyện 24 mô hình mới cho mỗi biến thể.

| Cách xử lý | Pinball bốn mức ↓ | So với E0 | MAE q50 ↓ | Độ phủ | Độ rộng | Đảo thứ tự ↓ | SKU phủ dưới 90% |
|---|---:|---:|---:|---:|---:|---:|---:|
| E0 · lịch sử chung | **0,388573** | — | **1,389829** | 94,54% | 5,902 | 5,74% | 25 |
| E1 · chia theo mức bán 28 ngày | 0,391072 | +0,64% | 1,392072 | 94,28% | 5,842 | 7,67% | 25 |
| E2 · log1p của nhãn | 0,389412 | +0,22% | 1,394706 | 94,36% | 5,752 | **4,64%** | 30 |

![Pinball theo đợt và thay đổi theo mức bán](quantiles/scaling_validation/scaling_comparison.png)

- **E1** chia 6 đặc trưng lượng bán và nhãn cho cùng hệ số, thêm đặc trưng
  quy mô. Lỗi giảm ở 147/297 chuỗi và 4/6 đợt. Mức tăng ở đợt 1 (+6,47%)
  và đợt 4 (+2,13%) vượt phần giảm ở các đợt còn lại. Trong bốn mức,
  q90 tăng lỗi nhiều nhất (+1,81%).
- **E2** chỉ biến đổi nhãn. Lỗi giảm ở 165/297 chuỗi và 2/6 đợt. Sai số
  q95 giảm 0,94% nhưng q50 và q90 tăng lần lượt 0,35% và 0,83%.
  Độ rộng trung bình giảm 2,54%, tỷ lệ đảo thứ tự giảm 1,11 điểm phần trăm
  khi tính từ số chưa làm tròn. q05 không thay đổi ở cả hai biến thể.

## Vì sao đa số chuỗi cải thiện với E2 nhưng trung bình lại tăng?

[Phân nhóm](quantiles/scaling_validation/db495721b4514d96b7c5909278619266/by_group.csv) theo trung bình trên các ngày mở cửa
d_942–d_1605, 99 SKU mỗi nhóm. Tính lại cả ba phương pháp trên cùng phân nhóm này.

| Mức bán | E0 | E1 | E2 | Thay đổi E1 | Thay đổi E2 |
|---|---:|---:|---:|---:|---:|
| Thấp | 0,141809 | 0,140711 | 0,140671 | −0,77% | −0,80% |
| Vừa | 0,261712 | 0,262001 | 0,261339 | +0,11% | −0,14% |
| Cao | 0,762198 | 0,770505 | 0,766226 | +1,09% | +0,53% |

Mỗi chuỗi có cùng trọng số, nhưng độ lớn thay đổi của sai số có thể rất khác nhau.
Trong [bảng từng SKU](quantiles/scaling_validation/db495721b4514d96b7c5909278619266/by_sku.csv), chuỗi bán mạnh nhất trên train
là `FOODS_3_090_CA_3_evaluation`, trung bình 112,43 đơn vị/ngày mở cửa.
Pinball của chuỗi này là 10,339821 ở E0, 11,352496 ở E1 và 11,401193 ở E2.

Với E2, riêng chuỗi này đóng góp khoảng +0,00357 vào chênh lệch trung bình
297 chuỗi, trong khi 296 chuỗi còn lại đóng góp tổng cộng khoảng −0,00273.
Hai phần cộng lại cho chênh lệch +0,00084. Nếu chỉ mô tả 296 chuỗi còn lại,
pinball E2 thấp hơn E0 khoảng 0,77%. Đây là phân tích độ nhạy sau khi chấm.
Không có bằng chứng chuỗi lớn là dữ liệu sai. Vẫn giữ đủ 297 chuỗi trong
kết quả chính và không dùng quan sát này để chọn loại sản phẩm.

## Phạm vi kết luận

Thời gian chuẩn bị đầu vào mô hình, học, dự báo và lưu cây cộng qua 6 đợt
là 75,30 giây cho E1 và 73,36 giây cho E2 trong lần chạy này. Không dùng các
thời gian này làm chuẩn tốc độ. Chưa kiểm định ý nghĩa thống kê của các chênh
lệch nhỏ. Chưa đánh giá test, phân vị tổng hay chi phí kho ở E1 và E2.
