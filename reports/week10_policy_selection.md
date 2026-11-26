# Thử cải tiến 1 — Quy tắc chọn cấu hình trước kỳ

Ngày 26/11/2026. **Sinh viên đã xác nhận output và xem được báo cáo.**
[Giao thức ghi trước khi chạy](../docs/week10_policy_selection.md),
[lệnh chạy và kiểm tra](../docs/week10_policy_selection_results.md).

Quy tắc chọn trong cả ba họ chính sách **chưa đạt cổng cải tiến**:
tiền thấp hơn nhưng phục vụ ít lượng hàng hơn lịch sử. Vì vậy
chưa coi đây là tiết kiệm ở cùng mức đáp ứng và chưa thay demo.

## Thử nghiệm đã làm gì?

Chọn cấu hình trên 84 ngày đầu validation d_1606–d_1689; giữ lựa
chọn để chấm 84 ngày sau d_1690–d_1773. Chỉ chọn ứng viên đạt ít
nhất 95% lượng đáp ứng trong giai đoạn trước, ưu tiên tiền thấp.
So ba cách chọn trong từng họ và combined chọn trong cả 108 ứng
viên. Chưa thêm tham số, mô hình hoặc kiểu chính sách mới.

Hai episode có trạng thái kho đầu giả định riêng, tính từ quá
khứ trước mỗi episode và dùng chung cho các phương pháp; pipeline
đầu rỗng. Chưa phải vận hành một kho liên tục suốt 168 ngày. Giữ
L=3, lưu kho 20%/năm, phí đặt 0, giá bán tại d_1605 đại diện giá
trị hàng. Tất cả các tham số vận hành/giá trị hàng là giả định.

Ngày ra quyết định dùng dự báo/thống kê đã quan sát theo mốc của
nguồn. Thông tin sau ngày chọn không dùng để chọn cấu hình. Các
giai đoạn này đều thuộc validation phát triển đã được xem trước;
**không gọi 84 ngày sau là test độc lập mới**.

## Đủ trạng thái và hành vi dự phòng

Trên đủ 297 SKU:

- Combined có lựa chọn cho **282**, không khuyến nghị cho 15 SKU
  không có nhu cầu trong giai đoạn chọn; chọn 150 cấu hình cố
  định, 71 lịch sử, 61 phân vị.
- Chỉ lịch sử có lựa chọn cho **275**: 15 không có nhu cầu và
  bảy chưa có ứng viên đạt. Chỉ cố định chọn được 272; chỉ phân
  vị chọn được 282.
- Combined có thể dùng một họ khác khi họ đang xét không có ứng
  viên đạt. Không có bằng chứng đạt thì giữ candidate_id null,
  không biến một cấu hình chưa đạt thành khuyến nghị hợp lệ.

Việc có lựa chọn dựa trên quá khứ không bảo đảm tương lai đạt
95%. Ở 84 ngày sau, combined có **150 SKU đạt**, **128 chưa đạt**
và **bốn không có nhu cầu** trong 282 SKU được khuyến nghị.
Với lịch sử: 142 đạt, 129 chưa đạt, bốn không có nhu cầu trong 275.
Nhóm riêng khác nhau nên không lấy tổng tiền hai nhóm để so hiệu quả.

## So trên cùng 275 SKU đã chọn từ trước

Lấy giao SKU có cấu hình ở cả combined và lịch sử trước giai đoạn
chấm, giữ cả những SKU sau đó không đạt mục tiêu:

- **Tiền 84 ngày:** combined **303,472723 USD**, lịch sử
  **333,844389 USD**, thấp hơn khoảng **9,10%**.
- **Đáp ứng trung bình đều qua SKU có nhu cầu (macro):**
  combined **91,229941%**, lịch sử **91,968920%**;
  giảm **0,738979 điểm phần trăm**.
- **Đáp ứng gộp theo lượng (pooled):** combined **92,171279%**,
  lịch sử **93,972013%**; giảm **1,800733 điểm phần trăm**.
- **Số SKU đạt 95%:** combined **145**, lịch sử **142**. Mỗi
  phương pháp có bốn SKU không có nhu cầu; tỷ lệ đáp ứng các SKU
  đó null, nhưng tiền tồn kho của chúng vẫn nằm trong tổng.

Macro là tính tỷ lệ riêng từng SKU rồi lấy trung bình đều. Pooled
là cộng lượng đáp ứng rồi chia tổng nhu cầu: SKU bán nhiều có
trọng số lớn hơn. Trong CSV/HTML chúng ở thang 0–1, ví dụ 0,95 là
95%. Một cách có thể tăng số SKU vượt mục tiêu nhưng phục vụ ít
tổng lượng hơn nếu một số SKU mất nhiều lượng bán; đây là lý do
cổng theo dõi đồng thời các chỉ số.

Cổng đã đặt trước có năm điều kiện. Ba điều kiện đạt: giao nhóm
không rỗng, số SKU đạt không ít hơn, tổng tiền thấp hơn. Hai điều
kiện không đạt: macro fill và pooled fill không thấp hơn. Giữ
`passed = false`; không đổi phép chấm để tạo kết luận tích cực.

## Điều có thể kết luận và bước tiếp

Chọn cấu hình rẻ nhất vừa đạt 95% trên một giai đoạn quá khứ chưa
đủ ổn định cho giai đoạn kế tiếp trong trial này. Chưa tách ảnh
hưởng chọn tham số, thay nhu cầu và trạng thái kho đầu episode;
không quy nguyên nhân duy nhất cho LightGBM hoặc cách phân vị.

Kết quả này bổ sung một quy tắc chọn trước kỳ đã được thử, có
trạng thái từ chối rõ ràng, nhưng **chưa đủ bằng chứng để tích hợp
thành khuyến nghị tốt hơn**. Cần thử biện pháp ổn định mức đáp ứng
trên validation với tiêu chí/ngân sách ghi trước. Chưa mở test để
chọn cách sửa; các kết quả cũ giữ nguyên. PyTorch vẫn là ứng viên,
GRU ngày chưa có đích tổng và đánh giá kho tương ứng.

Chưa có khoảng tin cậy, kiểm định độ chắc chắn hoặc xác nhận trong
kho thật. Chi phí chưa gồm mua hàng, lợi nhuận, phạt thiếu,
pipeline hoặc thanh lý cuối kỳ. Các con số không so trực tiếp với
bảng 168 ngày tuần 9 vì khác độ dài, trạng thái đầu và cách chọn.

## Truy vết

Run cục bộ `9836c4fc9f994dda9019d7ed66b4f5f8`, nguồn
`3e40465ccffa4361b773822d313f623e`; đủ 32.076 lượt ứng viên,
1.188 dòng lựa chọn/trạng thái và 829 đường replay canonical.

- [HTML](simulation/week10_policy_selection/9836c4fc9f994dda9019d7ed66b4f5f8/report.html).
- [Lựa chọn khóa trước khi chấm](simulation/week10_policy_selection/9836c4fc9f994dda9019d7ed66b4f5f8/frozen_choices.csv).
- [Kết quả và trạng thái đầy đủ](simulation/week10_policy_selection/9836c4fc9f994dda9019d7ed66b4f5f8/evaluation.csv).
- [Bảng cùng nhóm từ trước](simulation/week10_policy_selection/9836c4fc9f994dda9019d7ed66b4f5f8/common_summary.csv)
  và [cổng phát triển](simulation/week10_policy_selection/9836c4fc9f994dda9019d7ed66b4f5f8/gate.json).
- [Giao thức](simulation/week10_policy_selection/9836c4fc9f994dda9019d7ed66b4f5f8/protocol.json)
  và [metadata/checksum](simulation/week10_policy_selection/9836c4fc9f994dda9019d7ed66b4f5f8/run_info.json).

Run sinh viên `a48d318569c64a8db7245e06947ae9b7` FINISHED, 20 artifact
khớp từng byte bản tham chiếu; 11 tests mới/toàn repo 749 tests
đạt, một cảnh báo MLflow cũ. [Báo cáo sinh viên đã xem](simulation/week10_policy_selection/a48d318569c64a8db7245e06947ae9b7/report.html),
[biên bản xác nhận](simulation/week10_policy_selection_student_confirmation.json).
