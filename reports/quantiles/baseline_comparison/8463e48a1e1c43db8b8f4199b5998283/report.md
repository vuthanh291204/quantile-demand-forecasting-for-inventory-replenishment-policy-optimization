# Đối chiếu dự báo doanh số từng ngày: LightGBM và phân vị lịch sử

**Đối chiếu bổ sung hồi cứu.** Không chọn lại mô hình/tham số bằng test.
Không đánh giá đặt hàng hoặc chi phí tồn kho.

Baseline tính q05/q50/q90/q95 bằng nội suy linear từ 56 ngày lịch trước và
bao gồm mốc dự báo; giữ ngày bán 0, loại ngày đóng cửa. Giữ dự báo cố định
trong 28 ngày; cập nhật tại mốc tiếp theo. Không phân biệt thứ trong tuần.
LightGBM dùng nguyên dự báo tuần 4, clipped, không sắp xếp lại phân vị.

Điểm tính từng SKU/cửa sổ, trung bình đều các cửa sổ trong SKU rồi trung bình
đều qua SKU. Không cộng pinball khác mức để gọi một phân vị tốt hơn mức khác.
Trung bình bốn pinball dùng cùng bốn mức cho cả hai phương pháp.

## Validation

| Chỉ số | Lịch sử 56 ngày | LightGBM đã lưu |
|---|---:|---:|
| Pinball q05 | 0.115688 | 0.113422 |
| Pinball q50 | 0.755632 | 0.704293 |
| Pinball q90 | 0.461175 | 0.455200 |
| Pinball q95 | 0.318174 | 0.295940 |
| Pinball trung bình bốn mức | 0.412667 | 0.392214 |
| Độ phủ khoảng danh nghĩa 90% (%) | 93.622735 | 94.869328 |
| Độ rộng trung bình (đơn vị hàng) | 5.111813 | 6.048985 |
| Đảo thứ tự phân vị (%) | 0.000000 | 4.753888 |

Pinball trung bình LightGBM so baseline: **-4.9564%** (âm là lỗi thấp hơn).

| Phương pháp | Quan sát được chấm | SKU coverage dưới 90% |
|---|---:|---:|
| empirical_56d | 49896 | 58/297 |
| lightgbm_saved | 49896 | 15/297 |

### Theo mức bán chỉ tính từ train

| Nhóm | Phương pháp | Số SKU | Pinball 4 mức | Độ phủ (%) | Độ rộng |
|---|---|---:|---:|---:|---:|
| low | empirical_56d | 99 | 0.148694 | 95.5087 | 1.865320 |
| low | lightgbm_saved | 99 | 0.146492 | 94.7150 | 2.037564 |
| middle | empirical_56d | 99 | 0.272459 | 94.0476 | 3.401936 |
| middle | lightgbm_saved | 99 | 0.264979 | 94.6188 | 3.807113 |
| high | empirical_56d | 99 | 0.816849 | 91.3119 | 10.068182 |
| high | lightgbm_saved | 99 | 0.765169 | 95.2742 | 12.302278 |

## Test đã xem

| Chỉ số | Lịch sử 56 ngày | LightGBM đã lưu |
|---|---:|---:|
| Pinball q05 | 0.114213 | 0.118901 |
| Pinball q50 | 0.812853 | 0.751754 |
| Pinball q90 | 0.504721 | 0.481741 |
| Pinball q95 | 0.334947 | 0.313974 |
| Pinball trung bình bốn mức | 0.441683 | 0.416593 |
| Độ phủ khoảng danh nghĩa 90% (%) | 93.010870 | 94.285002 |
| Độ rộng trung bình (đơn vị hàng) | 5.399158 | 6.146186 |
| Đảo thứ tự phân vị (%) | 0.000000 | 3.486585 |

Pinball trung bình LightGBM so baseline: **-5.6807%** (âm là lỗi thấp hơn).

| Phương pháp | Quan sát được chấm | SKU coverage dưới 90% |
|---|---:|---:|
| empirical_56d | 49599 | 64/297 |
| lightgbm_saved | 49599 | 27/297 |

### Theo mức bán chỉ tính từ train

| Nhóm | Phương pháp | Số SKU | Pinball 4 mức | Độ phủ (%) | Độ rộng |
|---|---|---:|---:|---:|---:|
| low | empirical_56d | 99 | 0.159671 | 94.7137 | 1.869192 |
| low | lightgbm_saved | 99 | 0.157382 | 93.9799 | 2.094795 |
| middle | empirical_56d | 99 | 0.301119 | 94.0461 | 3.832912 |
| middle | lightgbm_saved | 99 | 0.293511 | 94.4090 | 4.108121 |
| high | empirical_56d | 99 | 0.864260 | 90.2729 | 10.495370 |
| high | lightgbm_saved | 99 | 0.798885 | 94.4660 | 12.235641 |

## Cách đọc và giới hạn

- Pinball thấp hơn là tốt hơn ở cùng mức phân vị/cùng dữ liệu. Độ phủ càng
  cao hoặc độ rộng càng thấp riêng lẻ chưa chứng minh khoảng tốt hơn.
- Sales rời rạc, nhiều số 0; q05 bằng 0 có thể làm độ phủ vượt danh nghĩa.
- Chênh pinball đơn vị hàng giữa nhóm có quy mô bán khác nhau chưa thể dùng
  xếp hạng nhóm nào dễ dự báo. So hai phương pháp trong cùng nhóm.
- Một baseline phân vị thực nghiệm chưa đại diện mọi phương pháp thống kê.
  Chưa kiểm định ý nghĩa thống kê hoặc chứng minh khả năng ngoài mẫu mới.
- Tập con ban đầu dùng thông tin toàn kỳ; sales đại diện nhu cầu, ngày
  đóng cửa là giả định. Test đã xem không trở lại thành holdout mới.
- Điểm LightGBM tính lại khớp summary gốc, mọi checksum nguồn giữ nguyên.
- `comparison.csv`: chênh = LightGBM − baseline; tỷ lệ khi baseline bằng 0
  giữ null. `history_audit.csv`: cutoff và số ngày lịch sử từng cửa sổ.

Thời gian tính/ghi CSV: 5.40 giây (không gồm khởi động Python).
Kết quả cục bộ; chờ sinh viên chạy/xem và xác nhận trước commit.
