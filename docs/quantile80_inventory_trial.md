# Thí nghiệm q80 cho chính sách tồn kho

## Câu hỏi

Kiểm tra xem phân vị 80% của **nhu cầu cộng dồn** có tìm được cấu hình đặt
hàng đạt mục tiêu đáp ứng 95% với chi phí mô phỏng thấp hơn q90/q95 và các
baseline cố định/lịch sử hay không.

## Giao thức đã khai báo trước

- Chỉ dùng split validation; không đọc nhãn test.
- Thời gian giao hàng 3 ngày; các ứng viên dùng số ngày phủ hàng 1, 3, 7.
- Giữ nguyên lưới lịch sử/cố định và hệ số dự báo 0.5, 1, 1.5, 2.
- Lưới phân vị: q50, q80, q90, q95. Với 4 phân vị, 3 số ngày phủ và 4 hệ số,
  có 48 ứng viên phân vị; tổng lưới là 120 cấu hình cho mỗi chuỗi.
- Dùng cùng trạng thái tồn đầu tính từ lịch sử train, mục tiêu đáp ứng 95%,
  tỷ lệ lưu kho năm 20% và phí đặt hàng theo cấu hình chi phí hiện có.
- Mỗi họ chính sách chọn cấu hình có chi phí thấp nhất đạt mục tiêu trên validation.

Đây là lượt sàng lọc trên toàn validation, nơi cấu hình được chọn và chấm trên
cùng giai đoạn phát triển. Kết quả có thể lạc quan và không phải kiểm chứng độc
lập. Chỉ dùng nó để quyết định có đáng đóng băng ứng viên q80 hay không; không
chọn tham số dựa trên test.

## Cách chạy

```powershell
python -m src.simulation.run_calibration `
  --config configs/inventory_calibration_q80_trial.toml `
  --forecast-config configs/inventory_quantile_q80_trial.toml
```

Run mới lưu giao thức, hai file cấu hình, lưới ứng viên, kết quả theo chuỗi,
nhật ký mô phỏng và chẩn đoán dự báo. Các run cũ không bị ghi đè.

`selected_by_quantile_valid.csv` chọn riêng ứng viên rẻ nhất đạt 95% cho từng
mức phân vị, bằng cách tìm trên các hệ số và số ngày phủ. `quantile_level_summary.csv`
đối chiếu q80/q90/q95/q50 với fixed và historical trên cùng tập SKU mà tất cả
các chính sách đều đạt mục tiêu. Tệp ứng viên đầy đủ vẫn giữ cả cấu hình không
đạt để xem mức đánh đổi.

## Kết quả lượt đầu

Run `b28bb96e241144adb94d4a734d144089`; forecast run
`d5b7a75e5af44419aeda3e34e8389b61`; 297 chuỗi, 168 ngày validation, 120 cấu
hình. Test không được đọc. Bảng kết quả đầy đủ ở
[`quantile_level_summary.csv`](../reports/simulation/week6_calibration/b28bb96e241144adb94d4a734d144089/quantile_level_summary.csv),
giao thức và trạng thái run ở cùng thư mục.

Trên 258 SKU mà fixed, historical và cả bốn phân vị đều có ứng viên đạt mục
tiêu, kết quả 168 ngày là:

- **q80:** macro fill 97,2852%; pooled fill 97,7398%; tổng chi phí 727,8843 USD.
- **q90:** 97,5458%; 98,0485%; 769,0579 USD.
- **q95:** 97,4730%; 97,9511%; 825,6156 USD.
- **Fixed:** 96,7645%; 96,5702%; 604,8584 USD.
- **Historical:** 96,5112%; 96,5729%; 625,7584 USD.

q80 rẻ hơn q90 khoảng 5,35% và q95 khoảng 11,84%, nhưng fill rate cũng thấp
hơn một chút. Trên cùng cohort, q80 đắt hơn fixed khoảng 20,34% và historical
khoảng 16,32%, dù đạt macro/pooled fill cao hơn. Xét khả năng tìm được cấu hình
đạt 95% trên toàn bộ 297 chuỗi, q80 có 284 chuỗi, so với q90 là 288, q95 là
291, fixed là 270 và historical là 279.

Chi phí ở đây chỉ là chi phí lưu kho: giả định 20%/năm, phí đặt hàng 0; giá bán
M5 dùng làm giá trị đơn vị. Chưa tính giá nhập hàng hoặc thiệt hại mất doanh số.
Do đó lượt này **chưa chứng minh q80 giảm tổng chi phí tồn kho**; nó cho thấy
q80 là lựa chọn trung gian giữa q90/q95 và baseline về mức đáp ứng/chi phí.
Quan trọng hơn, lựa chọn và chấm đều dùng cùng 168 ngày validation nên số fill
rate có thể lạc quan, chưa phải kết quả ngoài mẫu. Chỉ dùng đây làm sàng lọc;
không đưa q80 vào demo như cấu hình tối ưu nếu chưa có kiểm tra với lựa chọn
được khóa trước trên giai đoạn đánh giá sau.
