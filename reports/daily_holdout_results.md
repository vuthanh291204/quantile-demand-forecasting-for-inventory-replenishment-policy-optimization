# Đánh giá dự báo ngày và bổ sung hàng trên 168 ngày test

**Trong mô phỏng, chỉ phương án thống kê lịch sử đạt mục tiêu đáp ứng gộp 95%.** Dự báo điểm kết hợp phân vị giảm chi phí lưu kho 4,60% so với thống kê lịch sử, nhưng thiếu thêm 182 đơn vị. Kết quả này chưa chứng minh phương án chính tiết kiệm chi phí khi vẫn bảo đảm mục tiêu 95%.

## Thiết kế đánh giá

Lần chạy ngày 27/12/2026 dùng 297 chuỗi sản phẩm tại ba cửa hàng. Kỳ test từ d_1774 đến d_1941 (07/12/2015 đến 22/05/2016) đã xuất hiện trong thí nghiệm của phiên bản trước. Đây là đánh giá hồi cứu ngoài giai đoạn phát triển của cấu hình hiện tại. Danh sách chuỗi ban đầu cũng từng dùng thông tin toàn kỳ.

- Giữ cấu hình dự báo điểm 13 biến và bốn mô hình phân vị 23/36 biến. Nhãn phân vị giảm một nửa trọng số sau mỗi 365 ngày. Mỗi đợt dùng lịch sử từ d_942 đến ngày chốt và lịch đã biết của 28 ngày tới.
- Huấn luyện lại tại d_1773, d_1801, d_1829, d_1857, d_1885 và d_1913. Mỗi đợt tạo 8.316 dự báo, tổng cộng 49.896 dòng. Khi chấm sai số ngày, bỏ ngày đóng cửa 25/12. Các chỉ số là trung bình theo chuỗi và đợt.
- Cố định hệ số dự phòng từ [kỳ hiệu chỉnh validation](daily_policy_validation_results.md) với sàn 95,5%. Không chọn lại hệ số hay cấu hình từ test. Mục tiêu đánh giá là đáp ứng ít nhất 95% tổng số đơn vị nhu cầu.
- Trong mô phỏng, cập nhật đầu vào mỗi cuối ngày bằng dữ liệu đã quan sát và dự báo 10 ngày kế tiếp. Kiểm tra 10 ngày đầu tại mỗi lần huấn luyện khớp dự báo 28 ngày. Ba phương án bắt đầu cùng lượng tồn tính từ 56 ngày trước test, không có đơn đang về. Tồn kho và các đơn chuyển tiếp liên tục qua cả sáu đợt. Thời gian giao hàng là 3 ngày, lượng bù tính cho 7 ngày tiếp theo.
- Giả định doanh số M5 đại diện nhu cầu, thiếu hàng gây mất bán. Chi phí lưu kho bằng 20% giá bán tại d_1773 mỗi năm, chia cho 365 ngày. Phí đặt đơn bằng 0, chưa định giá tổn thất do mất bán. Tổng chi phí của 168 ngày không so trực tiếp với 84 ngày cuối validation.

## Dự báo điểm

| Phương pháp | RMSSE | MAE (đơn vị) | RMSE (đơn vị) | Sai lệch tổng ngày mở cửa |
|---|---:|---:|---:|---:|
| LightGBM | 0,752119 | 1,5377 | 1,9864 | −10,17% |
| ETS theo tuần | 0,763152 | 1,5637 | 2,0022 | −3,90% |
| Trung bình trượt 28 ngày | 0,768689 | 1,6439 | 2,0822 | −2,53% |

LightGBM có RMSSE thấp hơn ETS 1,45% và thấp hơn trung bình trượt 2,16%. LightGBM có RMSSE thấp hơn ETS trong cả sáu đợt nhưng dự báo thiếu tổng lượng bán nhiều hơn. Chưa thể quy toàn bộ chênh lệch mức đáp ứng cho sai lệch dự báo này.

## Dự báo phân vị

| Phương pháp | Q05 | Q50 | Q90 | Q95 | Pinball loss trung bình | Độ phủ Q05–Q95 |
|---|---:|---:|---:|---:|---:|---:|
| LightGBM | 0,118901 | 0,743171 | 0,464003 | 0,307969 | 0,408511 | 93,63% |
| Phân vị lịch sử 56 ngày | 0,114213 | 0,812853 | 0,504721 | 0,334947 | 0,441683 | 93,01% |

Pinball loss trung bình giảm 7,51% so với lịch sử và thấp hơn trong cả sáu đợt. Riêng Q05 có sai số cao hơn. Độ phủ đo tỷ lệ quan sát nằm trong khoảng dự báo, khác với tỷ lệ đáp ứng theo số đơn vị hàng.

## Mô phỏng tồn kho

| Phương án | k | Phục vụ | Thiếu | Đáp ứng gộp | Chi phí (USD) | Đạt 95% |
|---|---:|---:|---:|---:|---:|---|
| Dự báo điểm + phân vị | 0,11 | 112.135 | 5.955 | 94,9572% | 1.047,69 | Không |
| Dự báo điểm + dự phòng lịch sử | 0,17 | 112.099 | 5.991 | 94,9268% | 1.042,04 | Không |
| Thống kê lịch sử | 0,46 | 112.317 | 5.773 | 95,1114% | 1.098,24 | Có |

Với 118.090 đơn vị nhu cầu, cần phục vụ tối thiểu 112.186 đơn vị. Phương án chính còn thiếu 51 đơn vị để đạt mục tiêu. So với thống kê lịch sử, chi phí giảm 50,55 USD và mức đáp ứng giảm 0,1541 điểm phần trăm. Mức đáp ứng gộp không bảo đảm từng chuỗi đạt 95%. Trong 296 chuỗi phát sinh nhu cầu, phương án chính có 147 chuỗi đạt mục tiêu.

## Cập nhật đề xuất cho bài thuyết trình

Giữ 21 trang. Trang 5 và ghi chú cần nêu rõ 6 đợt test. Trang 11 và 16 tách kết quả validation khỏi các so sánh test. Trang 19 trình bày kết quả test của ba phương án, giữ số liệu validation trong lời nói. Trang 21 có thể kết luận như sau.

> Trên 168 ngày test, LightGBM giảm RMSSE 1,45% so với ETS và giảm pinball loss trung bình 7,51% so với phân vị lịch sử. Khi đưa vào đặt hàng, dự báo điểm kết hợp phân vị giảm 4,60% chi phí lưu kho nhưng chỉ đáp ứng 94,96% nhu cầu. Chỉ thống kê lịch sử đạt mục tiêu 95% trong kỳ này.

## Tái lập và dữ liệu

Từ thư mục gốc, chạy trong môi trường nghiên cứu đã chuẩn bị dữ liệu M5 và các kết quả validation tham chiếu.

```powershell
.\.venv\Scripts\python.exe -m src.evaluation.run_daily_holdout
```

Mỗi lần chạy tạo thư mục riêng. Lần đầu chạy hai phần dự báo LightGBM và đối chứng song song rồi gọi hàm chấm điểm. Lệnh trên lần lượt chạy các bước đó. Mã trong thư mục kết quả là ảnh chụp lúc chạy.

- [Cấu hình trước khi chạy](daily_test/3e40d79b8dac4b0fbe27056b33cef209/protocol.json) và [danh sách kiểm tra tệp](daily_test/3e40d79b8dac4b0fbe27056b33cef209/run_info.json)
- [Dự báo điểm theo đợt](daily_test/3e40d79b8dac4b0fbe27056b33cef209/point_windows.csv) và [phân vị theo đợt](daily_test/3e40d79b8dac4b0fbe27056b33cef209/quantile_windows.csv)
- [Mô phỏng tổng hợp](daily_test/3e40d79b8dac4b0fbe27056b33cef209/inventory.csv) và [kết quả từng chuỗi](daily_test/3e40d79b8dac4b0fbe27056b33cef209/inventory_by_sku.csv)
