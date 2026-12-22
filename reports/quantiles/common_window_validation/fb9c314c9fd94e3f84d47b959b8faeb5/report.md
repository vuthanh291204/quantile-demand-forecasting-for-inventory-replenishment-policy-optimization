# Dự báo phân vị ngày: so sánh lịch sử chung và bản gốc

**Chỉ validation; không nạp/chấm nhãn test.** Một cấu hình đã khai báo, không tuning.

Cửa sổ chung: d_942–d_1941; train ban đầu d_942–d_1605 (664 ngày lịch).
Ngày bán dương đầu tiên muộn nhất: d_937; tất cả 297 SKU đã bán trước ngày đầu cửa sổ.
Giữ ngày bán 0 sau khi đã bắt đầu bán, warm-up trong cửa sổ chung và nhãn ngày gốc.
Mô hình, 23 đặc trưng, stride, mốc dự báo và hậu xử lý giữ theo cấu hình gốc.

## Kết quả trên cùng SKU/ngày validation

| Chỉ số | Phân vị 56 ngày | LightGBM gốc | LightGBM lịch sử chung |
|---|---:|---:|---:|
| Pinball q05 | 0.115688 | 0.113422 | 0.113422 |
| Pinball q50 | 0.755632 | 0.704293 | 0.694915 |
| Pinball q90 | 0.461175 | 0.455200 | 0.448691 |
| Pinball q95 | 0.318174 | 0.295940 | 0.297264 |
| Pinball trung bình bốn mức | 0.412667 | 0.392214 | 0.388573 |
| Coverage danh nghĩa 90% (%) | 93.622735 | 94.869328 | 94.536636 |
| Độ rộng (đơn vị hàng) | 5.111813 | 6.048985 | 5.901876 |
| Crossing (%) | 0.000000 | 4.753888 | 5.743947 |

Trung bình bốn pinball dùng trọng số đều q05/q50/q90/q95. Chỉ số được
tính từng SKU/cửa sổ, trung bình đều cửa sổ trong SKU rồi trung bình đều qua SKU.

- Pinball trung bình bản lịch sử chung so LightGBM gốc: **-0.9282%** (âm là lỗi thấp hơn).
- Pinball trung bình bản lịch sử chung so Phân vị lịch sử 56 ngày: **-5.8386%** (âm là lỗi thấp hơn).

| Phương pháp | Số SKU | Quan sát chấm | SKU coverage dưới 90% |
|---|---:|---:|---:|
| Phân vị lịch sử 56 ngày | 297 | 49896 | 58 |
| LightGBM gốc | 297 | 49896 | 15 |
| LightGBM lịch sử chung | 297 | 49896 | 25 |

![So sánh pinball và diễn biến validation](comparison.png)

## Số mẫu huấn luyện của cửa sổ chung

| Cửa sổ | Cutoff | Origin nhỏ nhất | Số origin/SKU | Nhãn/SKU | Tổng dòng |
|---|---:|---:|---:|---:|---:|
| 1 | 1605 | 989 | 22 | 616 | 182952 |
| 2 | 1633 | 989 | 23 | 644 | 191268 |
| 3 | 1661 | 989 | 24 | 672 | 199584 |
| 4 | 1689 | 989 | 25 | 700 | 207900 |
| 5 | 1717 | 989 | 26 | 728 | 216216 |
| 6 | 1745 | 989 | 27 | 756 | 224532 |

Các khối nhãn được căn lùi từ cutoff như bản gốc. Một số ngày đầu cửa sổ
chỉ dùng warm-up hoặc không được dùng do căn khối stride 28; xem
`training_audit.csv` để biết ngày đặc trưng/nhãn thực sự được dùng.

## Theo nhóm mức bán từ train gốc

| Nhóm | Phương pháp | Số SKU | Pinball 4 mức | Coverage (%) | Độ rộng |
|---|---|---:|---:|---:|---:|
| low | Phân vị lịch sử 56 ngày | 99 | 0.148694 | 95.5087 | 1.865320 |
| low | LightGBM lịch sử chung | 99 | 0.145785 | 94.6068 | 2.037725 |
| low | LightGBM gốc | 99 | 0.146492 | 94.7150 | 2.037564 |
| middle | Phân vị lịch sử 56 ngày | 99 | 0.272459 | 94.0476 | 3.401936 |
| middle | LightGBM lịch sử chung | 99 | 0.264762 | 94.3903 | 3.730693 |
| middle | LightGBM gốc | 99 | 0.264979 | 94.6188 | 3.807113 |
| high | Phân vị lịch sử 56 ngày | 99 | 0.816849 | 91.3119 | 10.068182 |
| high | LightGBM lịch sử chung | 99 | 0.755172 | 94.6128 | 11.937211 |
| high | LightGBM gốc | 99 | 0.765169 | 95.2742 | 12.302278 |

## Phạm vi kết luận

- Đây là thay đổi cửa sổ lịch sử và số mẫu/SKU, không phải tối ưu tham số mô hình.
- Ít lịch sử hơn có thể bỏ thông tin hữu ích hoặc giảm chênh số mẫu giữa SKU.
  Kết quả chưa tách riêng hai ảnh hưởng đó.
- Coverage cao hơn/hẹp hơn riêng lẻ không chứng minh khoảng tốt hơn; sales rời
  rạc và nhiều số 0 ảnh hưởng diễn giải các đầu mút phân vị.
- Nhóm chỉ để mô tả, không dùng xếp hạng SKU hoặc lựa chọn bằng test.
- Validation đã dùng phát triển; chưa kiểm định ý nghĩa thống kê hoặc có holdout mới.
- Giữ hạn chế tập con ban đầu có nhìn toàn kỳ; sales đại diện nhu cầu thực.
- Điểm LightGBM gốc tính lại khớp summary lưu; nguồn giữ nguyên checksum.
- Không thay demo, pipeline đặt hàng, nguồn dữ liệu hoặc mô hình cũ.

Thời gian thí nghiệm: 82.57 giây, chưa gồm khởi động Python.
Kết quả cục bộ; xem `run_info.json`, `model_manifest.csv` và `protocol.json` để truy vết.
