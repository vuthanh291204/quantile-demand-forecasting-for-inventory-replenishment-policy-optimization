# Trọng số huấn luyện cho dự báo phân vị ngày

**E5 có pinball loss trung bình thấp nhất, nhưng chênh lệch so với mô hình kết hợp hiện tại chỉ 0,089%.** E5 tốt hơn ở 3/6 đợt và 152/297 chuỗi. Giữ mô hình hiện tại làm mốc. Kết quả này chưa cho thấy lợi thế ổn định để thay mô hình mặc định.

## Thiết kế

Giữ nguyên [đặc trưng theo từng đầu ra](../docs/daily_forecast_inputs.md), nhãn doanh số ngày đích, lịch huấn luyện, 500 cây mỗi mô hình và hàm pinball của LightGBM. Chỉ thay trọng số của mẫu huấn luyện. Mỗi đợt chuẩn hóa trọng số về trung bình 1. Các chỉ số validation được tính như nhau, không áp trọng số huấn luyện khi chấm điểm.

| Phương pháp | Trọng số trước chuẩn hóa | Diễn giải |
|---|---|---|
| Mốc kết hợp `mixed` | 1 | Q05 và Q50 dùng 23 cột, Q90 và Q95 dùng 36 cột. |
| E5 | 2^(−a/365) | a là số ngày từ ngày của nhãn train tới ngày chốt. Nhãn cũ hơn 365 ngày có nửa trọng số. |
| E6 | 2^(−a/180) | Ưu tiên dữ liệu mới mạnh hơn, trọng số giảm một nửa sau 180 ngày. |
| E7 | 1/√max(1, m) | m là lượng bán trung bình 28 ngày kết thúc tại mốc lịch sử của từng mẫu. Mức 0 và 1 cùng trọng số, mức 4 có trọng số bằng một nửa, mức 100 bằng một phần mười. |

Cùng 297 chuỗi, lịch sử dùng chung từ d_942, huấn luyện ban đầu đến d_1605. Mỗi đợt dự báo 28 ngày rồi mới cập nhật lịch sử. Sáu đợt d_1606–d_1773 cho 49.896 dự báo mỗi phương pháp. E5–E7 có tổng cộng 72 lần huấn luyện. Không dùng doanh số hoặc giá test. Không thay đổi mô hình điểm và chính sách tồn kho.

## Kết quả sau sắp thứ tự và chặn dưới tại 0

| Phương pháp | Pinball trung bình ↓ | Thay đổi so với mốc | Độ phủ Q05–Q95 | Độ rộng | Đợt tốt hơn mốc |
|---|---:|---:|---:|---:|---:|
| Mốc kết hợp | 0,385676 | — | 94,50% | 5,767 | — |
| E5 | **0,385331** | −0,089% | 94,17% | 5,668 | 3/6 |
| E6 | 0,386204 | +0,137% | 93,88% | 5,596 | 3/6 |
| E7 | 0,405988 | +5,267% | 94,37% | 5,700 | 1/6 |

| Phương pháp | Q05 ↓ | Q50 ↓ | Q90 ↓ | Q95 ↓ |
|---|---:|---:|---:|---:|
| Mốc kết hợp | 0,113422 | 0,694657 | 0,439438 | 0,295185 |
| E5 | 0,113422 | **0,693912** | 0,439536 | **0,294455** |
| E6 | 0,113422 | 0,697800 | **0,437462** | 0,296131 |
| E7 | 0,113422 | 0,767980 | 0,445899 | 0,296651 |

Q05 bằng 0 ở cả 49.896 dòng của mỗi phương pháp, kể cả trước khi sắp xếp. Với doanh số không âm, độ phủ Q05–Q95 ở đây chỉ phản ánh tỷ lệ doanh số không vượt Q95. Độ phủ cao hơn 90% không chứng minh hai cận đều được hiệu chỉnh tốt. Trước khi sắp thứ tự, tỷ lệ đảo phân vị của mốc là 7,23%, E5 là 8,07%, E6 là 8,26% và E7 là 5,75%. Sau sắp xếp, cả bốn tỷ lệ bằng 0 theo thiết kế.

## Pinball trung bình theo mức bán

Ba nhóm có 99 chuỗi mỗi nhóm, xếp theo lượng bán trung bình ngày mở cửa trên d_942–d_1605. Số nhỏ hơn tốt hơn trong cùng một hàng.

| Nhóm | Mốc kết hợp | E5 | E6 | E7 |
|---|---:|---:|---:|---:|
| Thấp | 0,141248 | 0,140978 | 0,141874 | **0,139933** |
| Vừa | **0,259074** | 0,260092 | 0,260730 | 0,259383 |
| Cao | 0,756704 | **0,754923** | 0,756007 | 0,818647 |

E7 giảm sai số 0,93% ở nhóm bán thấp nhưng tăng 8,19% ở nhóm bán cao. E6 có khoảng hẹp nhất và độ phủ gần 90% nhất trong bốn phương pháp. E5 giảm nhẹ sai số Q50 và Q95. Các so sánh phục vụ lựa chọn trên validation, chưa kiểm định trên một giai đoạn độc lập.

## Tệp đối chiếu và cách chạy

[Tổng hợp](quantiles/weighted_validation/60927012ef3c48868659e0a59d0e3e0d/summary.csv) · [Theo nhóm](quantiles/weighted_validation/60927012ef3c48868659e0a59d0e3e0d/by_group.csv) · [Theo đợt](quantiles/weighted_validation/60927012ef3c48868659e0a59d0e3e0d/by_window.csv) · [Trước và sau sắp xếp](quantiles/weighted_validation/60927012ef3c48868659e0a59d0e3e0d/all_stages.csv) · [Kiểm tra trọng số](quantiles/weighted_validation/60927012ef3c48868659e0a59d0e3e0d/weights.csv)

```powershell
python -m src.evaluation.run_weighted_quantiles
python -m pytest tests/test_weighted_quantiles.py -q -p no:cacheprovider
```

Lần chạy mới tạo thư mục riêng trong `reports/quantiles/weighted_validation`. Các tệp E5, E6, E7 dạng Parquet giữ dự báo chưa sắp xếp và bản chặn dưới tại 0. Để so với bảng chính, chọn `stage=ordered` trong các bảng chi tiết. Mốc kết hợp được dựng lại và đối chiếu từng dòng với kết quả đã lưu.
