# Bàn giao từ tuần 7 sang demo tuần 8

**Chốt ngày 19/11/2026; đây là đặc tả triển khai tiếp theo, chưa phải
demo đã chạy.** Xem [báo cáo tuần 7](../reports/week7_pytorch.md) và
[mục tiêu sản phẩm](project_objectives.md). Giữ mốc demo tối thiểu
tuần 8, đóng gói tuần 11.

## Mô hình và nguồn

- Dự báo ngày để hiển thị: LightGBM quantile
  `6677b9628294457fb1a3df04056875d1`, q05/q50/q90/q95. GRU
  `e056668ca0924c7c95fb9001604a2dc7` giữ để đối chiếu, chưa làm backend
  đặt hàng. Không kết luận nhánh phân vị luôn là chính sách tốt nhất.
- Dự báo tổng để ra ngưỡng: LightGBM tuần 6, run
  `5dd90c9771d04ec29807af99957d1e57`, 199.584 dòng; nguồn từ calibration
  đã xác nhận `6be854e71682474087dd3a4cb24f825b`. Cache có manifest/hash
  trong `data/processed/inventory_validation/`; MLflow lưu
  `forecasts.parquet` và `forecast_manifest.json`.
- Giữ ba cách cố định, lịch sử và phân vị. Cấu hình ở
  `configs/inventory_*.toml`. Bảng chọn tuần 6 là kết quả phát triển
  validation, chưa là bằng chứng chọn chính sách tốt trên dữ liệu độc lập.

Demo nạp artifact chuẩn bị trước. Thiếu/sai nguồn phải báo lỗi cụ thể,
không tự huấn luyện trong yêu cầu UI. Adapter nạp/kiểm tra và Streamlit
chưa được triển khai trong tuần 7.

## Thời điểm quyết định và đầu vào

Quyết định ở **cuối ngày t**, sau nhận hàng và đáp ứng nhu cầu ngày đó.
Đơn mới đến đầu ngày t+L. Đây là quy ước simulator, không phải mô tả
mọi doanh nghiệp. Người dùng chọn chuỗi/ngày t được hỗ trợ và nhập:

- `on_hand`: tồn cuối ngày t, nguyên không âm.
- `pending_orders`: ngày đến và lượng đang về, nguyên không âm; tại
  cuối ngày t chỉ giữ ngày đến >t. Xét cả hàng đang về khi đặt mới.
- Chính sách/tham số và kịch bản hỗ trợ. Calibration hiện có **L=3
  ngày theo giả định**, cover 1/3/7 ngày, q tổng 0,50/0,90/0,95. Không
  mở tùy ý L hoặc q khác khi chưa có artifact. q95 không bảo đảm
  fill rate 95%: một bên là phân vị nhu cầu, một bên là lượng đáp ứng.

Nếu mô phỏng từ đầu ngày, dùng `initial_stock`, `initial_orders` và
để simulator chạy đúng thứ tự. Không xử lý lại nhu cầu đã xảy ra khi
chuyển tồn cuối ngày sang đầu vào. Nhu cầu tương lai chỉ được bộ mô
phỏng dùng chấm kết quả, không được đưa vào lời gọi chính sách tại t.
Khi mô phỏng phần sau quyết định cuối ngày t, bắt đầu từ t+1 và đưa
đơn vừa đặt vào pipeline với ngày đến t+L; không đặt cùng đơn lần nữa.

## Dự báo và phạm vi ngày được hỗ trợ

**Phân vị ngày:** khóa `id, origin_day, day, horizon`, có `date`,
q05/q50/q90/q95 và `*_raw`; 28 ngày đích sau mốc phát hành. UI phải
ghi đúng mốc thật, không gán dự báo cũ thành dự báo mới.

**Phân vị tổng:** khóa `id, origin_day, period_days`, có `end_day`,
`fit_end_day`, `target="cumulative_demand"`, `q50_sum/q90_sum/q95_sum`
và bản raw. Kiểm tra `fit_end_day <= origin_day`,
`end_day = origin_day + period_days`; cần đủ L và L+cover cùng mô hình
tại t. Hiện có kỳ **3/4/6/10 ngày**. Không cộng phân vị ngày để thay
phân vị tổng. Nhánh tổng tuần 6 sắp thứ tự phân vị và ghi
`quantile_rearranged`; nhánh ngày tuần 7 chỉ chặn âm, chưa sắp thứ tự.

Dự báo ngày đã lưu phát hành ở d_1605/1633/1661/1689/1717/1745; cache
tổng có mốc quyết định d_1606–d_1773. Để dùng cả hai loại phát hành
đúng ngày t mà chưa chuẩn bị thêm, lựa chọn ban đầu giới hạn ở giao:
**d_1633/1661/1689/1717/1745**. Kiểm tra đủ khóa từng chuỗi khi nạp.
Ngày khác cần chuẩn bị dự báo offline và kiểm tra trước khi mở trong UI.

Đã kiểm tra dữ liệu hiện có: cả năm mốc trên có đủ 297 chuỗi × 28
ngày dự báo và 297 chuỗi × bốn kỳ tổng; cache khớp checksum/giao thức,
nguồn MLflow FINISHED. Kiểm tra này chưa thay cho adapter và UI.

Mô phỏng nhiều ngày cần dự báo tổng tại từng ngày ra quyết định, dù
UI chỉ cho chọn vài ngày bắt đầu. Mô hình tổng refit mỗi 28 ngày,
vẫn dùng lịch sử sẵn có tại từng mốc dự báo; giữ riêng cutoff học
`fit_end_day` và mốc phát hành `origin_day`.

## Đầu ra và thành phần dùng lại

Dùng [make_quantile_ss_policy](../src/simulation/quantile_policy.py):
`s = ceil(q_L * threshold_scale)`,
`S = max(s+1, ceil(q_(L+cover) * threshold_scale))`.
Với `IP = on_hand + on_order`, đặt `S-IP` nếu `IP <= s`, ngược lại 0.
Trả lượng nguyên không âm, ngày đến t+L, mốc/cutoff, s/S và mọi
điều chỉnh minimum-gap/horizon-crossing để giải thích quyết định.

Các nhánh còn lại dùng `FixedReorderPolicy`, `SSPolicy` ở
[policies.py](../src/simulation/policies.py), thống kê qua
[historical_policy.py](../src/simulation/historical_policy.py).
[simulate_inventory](../src/simulation/inventory.py) trả nhật ký nhận,
đáp ứng, thiếu, tồn cuối, đơn đặt và hàng đang về.
[evaluate_inventory](../src/simulation/metrics.py) chấm lượng đáp ứng,
ngày thiếu, lưu kho, phí đặt và tồn/pipeline cuối kỳ. Adapter phải bổ
sung cột ngày đóng cửa theo quy tắc có sẵn trước khi gọi hàm chấm.

## Chọn cấu hình và diễn giải

Phân biệt hai luồng khi triển khai:

1. **Replay nghiên cứu validation:** xem cấu hình tuần 6 chọn bằng cả
   validation. Không trình bày như khuyến nghị sinh ra ở ngày quá khứ
   mà chưa biết tương lai. Ghi cutoff hiệu chỉnh, không chỉ cutoff học.
2. **Đề xuất từ cấu hình đã cho:** người dùng chọn tham số hoặc dùng
   cấu hình công bố trước, không tự lấy cách rẻ nhất sau khi nhìn nhu
   cầu tương lai. Quy tắc chọn tự động phải được thiết kế/hiệu chỉnh
   trên lịch sử sẵn có, rồi đóng băng trước test; chưa coi là đã đạt.

Replay đạt 95% không bảo đảm trạng thái kho mới người dùng nhập cũng
đạt. Mô phỏng lại cho đầu vào mới và hiển thị mức đáp ứng thực tế.
Không tìm được cấu hình đạt trong lưới thì báo chưa tìm được; nhu cầu
bằng 0 thì fill rate không xác định, không tự gán 0 hoặc đánh dấu đạt.

Ba cách giữ cùng nhu cầu/trạng thái đầu/pipeline/L/phạm vi chi phí và
không đặt lại kho khi refit. Lưu kho 20%/năm, L=3 và giá bán M5 thay
giá trị hàng là giả định; chưa phải tổng chi phí kinh doanh. Hiển thị
chi phí cùng mức đáp ứng thực tế: cùng vượt ngưỡng chưa phải bằng
nhau. Dung sai/phương pháp ghép mức đáp ứng gần nhau cần chốt bằng
validation trước khi kết luận chi phí; tuần 7 chưa làm phần này.

## Thứ tự triển khai tuần 8

1. Adapter nạp artifact, kiểm tra khóa/nguồn, giới hạn ngày/kịch bản.
2. Một lời gọi đặt hàng từ tồn/pipeline, có giải thích và lỗi rõ.
3. Mô phỏng ba chính sách, kiểm tra vài quyết định bằng tay; đổi nhu
   cầu tương lai không được đổi quyết định đã xảy ra.
4. Streamlit: chọn chuỗi/ngày → nhập kho/hàng về → dự báo → lượng
   đặt/ngày về → nhật ký mô phỏng và chi phí–đáp ứng thực tế.
5. Kiểm tra đầu vào lỗi/thiếu dự báo/không có cấu hình đạt/không có
   nhu cầu; đo độ trễ toàn luồng, ngưỡng nghiệm thu chưa chốt.

Các mục trên chưa thực hiện trong tuần 7. Tuần 9 làm độ nhạy; tuần 10
đóng băng/test tồn kho chính; tuần 11 đóng gói/môi trường sạch.
