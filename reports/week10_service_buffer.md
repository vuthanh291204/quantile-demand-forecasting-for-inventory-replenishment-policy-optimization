# Thử cải tiến 2 — Biên đáp ứng khi chọn cấu hình

Ngày 26/11/2026. **Sinh viên đã xác nhận output và xem được báo cáo.**
[Giao thức ghi trước khi chạy](../docs/week10_service_buffer.md),
[lệnh chạy và kiểm tra](../docs/week10_service_buffer_results.md).

Tăng ngưỡng chọn từ 95% lên 98% cải thiện số SKU đạt mục tiêu ở
giai đoạn sau, nhưng **chưa tạo cải thiện đồng thời tiền và mức
đáp ứng theo cổng đã khai báo**. Cả ba profile 95/98/100% đều
chưa đạt cổng; không thay quy tắc trong demo.

## Thay đúng một yếu tố

Mỗi SKU vẫn chọn ứng viên rẻ nhất đạt ngưỡng trong 84 ngày đầu
validation, rồi khóa cấu hình cho 84 ngày sau. Chỉ thay ngưỡng
chấp nhận quá khứ: **95%, 98%, 100%**; mục tiêu chấm tương lai
luôn 95%. Đây là ba giả định thí nghiệm, không phải chuẩn ngành.
100% quá khứ không có nghĩa 100% tương lai.

Giữ 108 ứng viên, bốn phương pháp lựa chọn, dự báo tổng và ngưỡng
đúng mốc. Giữ L=3, lưu kho 20%/năm, phí đặt 0, giá bán d_1605
đại diện giá trị hàng; hai snapshot kho đầu riêng có pipeline
rỗng theo trial 1. Đây là giả định vận hành, chưa phải kho thật
chạy liên tục 168 ngày. Không học thêm hoặc dùng nhãn test.

Toàn bộ d_1606–d_1773 là validation phát triển đã được xem. Trial
2 được thiết kế sau khi biết trial 1, nên không mô tả việc chấm
lại 84 ngày sau thành một test độc lập mới.

## Baseline và nhóm so giữ cố định

Baseline là **lịch sử chọn với ngưỡng 95%** từ trial 1; không nâng
ngưỡng baseline theo profile mới. Giữ đủ **275 SKU baseline đã có
lựa chọn từ trước**, kể cả profile mới không khuyến nghị hoặc
tương lai không đạt. Tiền giảm do bỏ SKU không được coi là lợi ích.

Baseline có tiền **333,844389 USD/84 ngày**; mức đáp ứng trung
bình đều qua SKU có nhu cầu **91,968920%**, gộp theo lượng
**93,972013%**, **142 SKU đạt 95%**, bốn không có nhu cầu.

Macro fill là trung bình đều tỷ lệ từng SKU; pooled fill là tổng
đáp ứng chia tổng nhu cầu, nên SKU bán nhiều có trọng số lớn hơn.
CSV/HTML giữ tỷ lệ ở thang 0–1, ví dụ 0,95 = 95%.

## Kết quả đủ ba profile

**Ngưỡng chọn 95% — tái tạo trial 1:**

- Khuyến nghị đủ 275 SKU baseline; tiền **303,472723 USD**,
  thấp hơn **9,097552%**.
- Macro **91,229941%**, pooled **92,171279%**, **145 SKU đạt**.
- Cổng false vì macro/pooled thấp hơn baseline. Profile này tái
  tạo chính xác lựa chọn, trạng thái, kết quả và cổng nguồn đã xác nhận.

**Ngưỡng chọn 98%:**

- Khuyến nghị đủ 275 SKU baseline; tiền **347,407452 USD**,
  cao hơn **13,563063 USD**, tương đương **4,062690%**.
- Macro **93,161055%**, tăng **1,192135 điểm phần trăm** so
  baseline; pooled **93,707467%**, giảm **0,264545 điểm phần trăm**.
- **176 SKU đạt 95%**, **95 chưa đạt**, bốn không có nhu cầu.
- Cổng false vì pooled thấp hơn và tiền cao hơn. Số SKU đạt tăng
  chưa đồng nghĩa mức đáp ứng gộp theo lượng cũng tăng.

**Ngưỡng chọn 100%:**

- Chỉ còn khuyến nghị **274/275 SKU baseline**. Một SKU không
  có ứng viên đạt 100% quá khứ trong lưới; giữ không khuyến nghị.
- Trong nhóm được khuyến nghị có 187 SKU đạt, 83 chưa đạt, bốn
  không có nhu cầu. Tiền **386,489901 USD**, macro **93,585162%**,
  pooled **94,617393%** là mô tả **nhóm con 274 SKU**.
- Chênh tiền/tỷ lệ theo toàn nhóm baseline để **null**, không so
  số nhóm con như đã phục vụ đủ 275 SKU. Cổng false vì coverage
  không được giữ; chưa gọi đây là lựa chọn tốt hơn baseline.

Các cổng và bảng riêng của bốn phương pháp đều được lưu. Trên đủ
297 SKU, combined có lựa chọn cho **282/281/280 SKU** ở các
ngưỡng 95/98/100%. Coverage thay đổi được báo riêng; không lấy
tổng tiền trên các nhóm riêng để xếp hạng.

## Có thể rút ra gì?

Biên cao hơn khi chọn trong quá khứ giúp tăng số SKU đạt mục tiêu
trong trial này, đi kèm tăng tiền và có thể giảm coverage. Biện
pháp này chưa giải quyết đồng thời yêu cầu tiền–mức đáp ứng của
cổng. Không quy kết nguyên nhân riêng cho LightGBM: quy tắc min
tiền, dạng chính sách, giới hạn lưới và đổi nhu cầu cùng tác động.

Đã thử hết ngân sách ba profile; không tự thêm mức sau khi xem số.
Giữ nguyên kết quả hai trial để tổng hợp kết luận, thiết kế giới
hạn sử dụng và chốt giao thức đóng băng/test tồn kho chính.
Chưa có bằng chứng để tự đưa combined hoặc một profile mới vào
demo như khuyến nghị tốt hơn. PyTorch vẫn là ứng viên, nhưng GRU
ngày chưa có đích tổng/đánh giá kho tương ứng trong các trial này.

Chưa bảo đảm cùng service từng SKU, chưa có khoảng tin cậy hoặc
kiểm định độ chắc chắn. Chi phí chưa gồm mua hàng, lợi nhuận,
phạt thiếu, pipeline hoặc thanh lý cuối kỳ. Không coi số tiền
mô phỏng là tiết kiệm thực tế hoặc so trực tiếp với bảng 168 ngày.

## Nguồn truy vết

Run cục bộ `7f0b521e7e1741c58b646914518939df`, trial 1 sinh viên
`a48d318569c64a8db7245e06947ae9b7`, batch
`3e40465ccffa4361b773822d313f623e`.

- [HTML đủ ba profile](simulation/week10_service_buffer/7f0b521e7e1741c58b646914518939df/report.html).
- [Lựa chọn khóa trước chấm](simulation/week10_service_buffer/7f0b521e7e1741c58b646914518939df/frozen_choices.csv).
- [Kết quả đủ trạng thái](simulation/week10_service_buffer/7f0b521e7e1741c58b646914518939df/evaluation.csv).
- [Nhóm baseline cố định](simulation/week10_service_buffer/7f0b521e7e1741c58b646914518939df/reference_summary.csv)
  và [mọi cổng](simulation/week10_service_buffer/7f0b521e7e1741c58b646914518939df/profile_gates.json).
- [Giao thức](simulation/week10_service_buffer/7f0b521e7e1741c58b646914518939df/protocol.json)
  và [metadata/checksum](simulation/week10_service_buffer/7f0b521e7e1741c58b646914518939df/run_info.json).

Run sinh viên `8521a75e4ee945ba8df3fb941e6c7274` FINISHED, 16 artifact
khớp từng byte bản tham chiếu; 11 tests mới/toàn repo 760 tests
đạt, một cảnh báo MLflow cũ. [Báo cáo sinh viên đã xem](simulation/week10_service_buffer/8521a75e4ee945ba8df3fb941e6c7274/report.html),
[biên bản xác nhận](simulation/week10_service_buffer_student_confirmation.json).
