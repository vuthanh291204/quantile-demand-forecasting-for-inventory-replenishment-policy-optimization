# Hiệu chỉnh sai số gần đây cho dự báo 10 ngày — validation

- Run ID: 70912d7e43eb48c1b4ca39619cf0a204
- Nguồn forecast: e0793fa8350542bf97b95f09d884205c
- Q theo nhóm: low=0.75, middle=0.60, high=0.60
- Cửa sổ residual: 28, 56, 84 ngày; tối thiểu 50 residual đã hoàn tất.
- Phạm vi: validation; không đọc nhãn test.

## Cách hiệu chỉnh

Ở ngày quyết định t, với mỗi nhóm doanh số, lấy residual = nhu cầu thật 10 ngày trừ dự báo q 10 ngày của các origin trước đó mà ngày kết thúc đã đến trước hoặc đúng t. Trong N ngày gần nhất, lấy phân vị residual cùng mức q của nhóm; phần bù là giá trị lớn hơn giữa 0 và phân vị residual. Cộng phần bù vào dự báo 10 ngày rồi làm tròn lên thành S. Ngưỡng s ba ngày giữ nguyên. Các khoảng 10 ngày chồng lấn, nên đây là hiệu chỉnh thực nghiệm theo chuỗi thời gian, không phải bảo đảm coverage conformal.

## Độ phủ dự báo 10 ngày

| Cách chạy | Độ phủ thô pooled | Độ phủ sau hiệu chỉnh pooled | Macro sau hiệu chỉnh |
|---|---:|---:|---:|
| uncorrected | 70.30% | 70.30% | 70.30% |
| recent_28d | 70.30% | 70.37% | 70.37% |
| recent_56d | 70.30% | 70.32% | 70.32% |
| recent_84d | 70.30% | 70.32% | 70.32% |

Độ phủ overall gộp 297 SKU với các mức q khác nhau; xem forecast_coverage.csv để đối chiếu riêng từng nhóm với q danh nghĩa.

## Mô phỏng tồn kho validation

| Cách chạy | Pooled fill | Macro fill | Chi phí giả định (USD) | Thiếu bán (đơn vị) |
|---|---:|---:|---:|---:|
| uncorrected | 97.23% | 96.08% | 1199.35 | 3131 |
| recent_28d | 97.23% | 96.08% | 1199.56 | 3131 |
| recent_56d | 97.23% | 96.08% | 1199.38 | 3131 |
| recent_84d | 97.23% | 96.08% | 1199.38 | 3131 |

Lựa chọn theo ràng buộc đã khai báo: uncorrected. Ràng buộc yêu cầu pooled/macro toàn bộ ít nhất 96%, pooled/macro mỗi nhóm ít nhất 95%; trong các cấu hình đạt, chọn chi phí thấp nhất.

## Giới hạn

Chi phí mô phỏng dùng giá bán M5 làm giá trị hàng, tỷ lệ lưu kho 20%/năm và phí đặt hàng 0 theo cấu hình hiện tại. Validation đã dùng cho phát triển, không phải holdout độc lập. Sai số gần đây chỉ phản ứng sau khi kỳ 10 ngày kết thúc, nên có độ trễ tối đa khoảng 10 ngày. Chưa có kết quả test cho chính sách hiệu chỉnh này.

Chi tiết từng nhóm và cửa sổ nằm trong inventory_summary.csv, forecast_coverage.csv và correction_diagnostics.csv.
