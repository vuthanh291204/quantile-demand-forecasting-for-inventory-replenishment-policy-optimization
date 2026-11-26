# Kết luận trên validation và giới hạn — Tuần 10, mục 3

Ngày 26/11/2026. Phần viết tổng hợp nguồn đã được sinh viên xác
nhận; **chưa là kết luận test tồn kho cuối cùng hoặc nghiệm thu
toàn bộ tuần 10**. [Số liệu và checksum](week10_validation_evidence.json).

## Trả lời câu hỏi nghiên cứu trong phạm vi đã đo

**Chưa có bằng chứng rằng cách đặt hàng dùng phân vị tổng luôn
tốn ít chi phí hơn thống kê lịch sử ở cùng mức đáp ứng.** Trong
kịch bản cơ sở, trên 264 SKU–cửa hàng đáp ứng đúng cùng lượng
nhu cầu suốt 168 ngày validation, phân vị đắt hơn lịch sử
**5,472703%**. Hiệu quả thay đổi theo giả định chi phí; chưa có
ưu thế ổn định trên toàn lưới đã khảo sát.

Đây là câu trả lời có điều kiện trên tập con, lưới ứng viên, quy
tắc ghép và validation đã dùng phát triển. Chưa suy thành kết
luận độc lập trên test tồn kho hoặc tiết kiệm trong doanh nghiệp.

## Bằng chứng chính

Cơ sở: L=3 ngày, lưu kho 20%/năm, phí đặt 0, mục tiêu đáp ứng
theo lượng 95%. Các mức này là **giả định thí nghiệm**, không có
trong dữ liệu M5. Giá bán M5 đại diện giá trị tồn kho.

- Ba cách cùng đáp ứng 106.414/107.489 đơn vị trong nhóm 264 SKU.
  Đáp ứng gộp theo lượng 98,999898%; trung bình đều tỷ lệ từng
  SKU 97,783363%. Hai số khác nhau vì khác trọng số.
- Tiền trung bình USD/SKU/168 ngày: cố định **3,363218**, lịch sử
  **3,498021**, phân vị **3,689457**. Tổng tiền lịch sử
  **923,477595 USD**, phân vị **974,016778 USD**.
- So lịch sử, phân vị rẻ hơn ở 124 SKU, hòa ba, đắt hơn 137.
  Số SKU thắng khác với giảm tổng tiền do quy mô và giá trị hàng khác nhau.
- Giữ 33 SKU ngoài nhóm so: 21 chưa đủ ba cách đạt mục tiêu, sáu
  chưa ghép được mức đáp ứng chung, sáu không có nhu cầu. Không
  gán chi phí so sánh 0 hoặc fill rate 100% cho các trường hợp đó.

Lưới độ nhạy có 81 kịch bản: L=3/7/14, lưu kho 10/20/30%/năm,
mục tiêu 90/95/98%, phí đặt 0/0,10/1 USD mỗi lần một SKU–cửa hàng
đặt dương. Phân vị rẻ hơn lịch sử trong **22 ô**, đắt hơn **59 ô**:

- Phí đặt 0: đắt hơn ở 27/27 ô. Đổi chung tỷ lệ lưu kho dương
  chỉ đổi thang tiền khi đường kho và các yếu tố khác giữ nguyên;
  chưa là kiểm tra độc lập đủ mạnh về thứ hạng.
- Phí 0,10: rẻ hơn ở 5/27 ô; phí 1: rẻ hơn ở 17/27 ô. Phí đặt
  làm số lần đặt có ý nghĩa trong đánh đổi, nhưng chưa suy thành
  quy tắc “phí cao thì luôn dùng phân vị”.

Các ô lặp lại cùng dữ liệu và có nhóm ghép khác nhau; 22/81 không
phải xác suất thắng ngoài thực tế. L thay đổi đi kèm tồn đầu thay
đổi; chưa tách tác động thuần của thời gian chờ.

## Nhóm sản phẩm và thời gian giải thích thêm điều gì?

Mức bán được chia từ train, mỗi nhóm 99 SKU. Ở cơ sở, trên nhóm
ghép được của từng mức, phân vị/lịch sử chênh **−0,28% ở nhóm
bán ít, −4,77% ở nhóm bán vừa, +10,85% ở nhóm bán nhiều**.
Theo cửa hàng, WI_1 rẻ hơn khoảng 0,49%, CA_3 và TX_2 đắt hơn.
Đó là mô tả validation, chưa là quy tắc chọn chính sách trước kỳ.

Nhóm nhiều ngày bán 0 dùng ngưỡng tự chọn >=50% ngày mở cửa từ
lần bán đầu trong train; không phải chuẩn phân loại ngắt quãng.
Mức bán và số ngày 0 là hai đặc điểm riêng. Ngày bán 0 của M5
có thể là không có nhu cầu hoặc hết hàng thật, chưa phân biệt được.

Chia thời gian giữ nguyên đường kho liên tục: giai đoạn đầu phân
vị có tiền thấp hơn lịch sử, các giai đoạn sau cao hơn. Cùng đáp
ứng cả kỳ không bảo đảm cùng đáp ứng từng 28 ngày, nên chưa gọi
đây là thắng/thua chi phí ở cùng service trong từng giai đoạn.

Phân rã chỉ chứng minh phần chênh tiền đến từ tồn đơn vị-ngày và
số lần đặt; chưa quy nguyên nhân riêng cho mô hình. q95 tổng,
hệ số ngưỡng, số ngày bù và quy tắc đặt hàng cùng ảnh hưởng kho.
q95 hoặc độ phủ dự báo không phải mức đáp ứng lượng hàng 95%.

## Đã chủ động thử cải tiến nào?

**Trial 1:** chọn bằng 84 ngày validation đầu, khóa cấu hình rồi
chấm 84 ngày sau; thử chọn riêng từng họ và chọn trong cả 108
ứng viên. Trên cùng 275 SKU đã có lựa chọn từ trước, combined
giảm tiền 9,10% nhưng macro fill giảm 0,739 điểm phần trăm,
pooled fill giảm 1,801 điểm phần trăm. Cổng cải tiến không đạt.

**Trial 2:** chỉ tăng ngưỡng chọn quá khứ lên 98% hoặc 100%, mục
tiêu chấm sau vẫn 95%. Ngưỡng 98% tăng số SKU đạt nhưng tiền tăng
4,06% và pooled fill vẫn thấp hơn lịch sử. Ngưỡng 100% không còn
khuyến nghị cho một trong 275 SKU baseline. Cả ba profile 95/98/100%
chưa đạt cổng; giữ kết quả và kết thúc ngân sách ba profile đã khai báo.

Các trial có hai snapshot kho riêng, không ghép thành một kho
liên tục 168 ngày. Toàn bộ vẫn thuộc validation phát triển đã
được xem trước; việc chia lại không tạo một test độc lập mới.
Chưa đưa combined/biên mới vào demo như khuyến nghị tốt hơn.

PyTorch đã được thử có kiểm soát ở tuần 7 và tiếp tục là ứng viên.
GRU hiện xuất phân vị ngày, chưa có backend phân vị tổng/đánh giá
kho tương ứng. Kết quả hiện có chưa đủ để thay LightGBM tổng; không
cộng phân vị ngày để thay phân vị của tổng nhu cầu.

## Giới hạn phải đi kèm kết luận

- Chỉ 297 chuỗi FOODS, ba cửa hàng bán mạnh, sản phẩm có lịch sử
  dài. Chọn tập con ban đầu dùng thống kê cả giai đoạn là hạn chế
  có nhìn validation/test; nhóm phân tích mới từ train không xóa hạn chế đó.
- Doanh số đại diện nhu cầu, quan sát đủ nhu cầu kể cả lượng mất,
  lost sales, giao đúng/đủ, giá bán đại diện giá trị hàng và tham
  số chi phí/L là các giả định. Tiền chưa gồm mua hàng, lợi nhuận,
  phạt thiếu, pipeline hoặc thanh lý cuối kỳ.
- Không warm-up, tồn đầu giả định, tồn/pipeline cuối kỳ và độ dài
  kỳ chấm ảnh hưởng chi phí. Không so trực tiếp trial 84 ngày với
  bảng 168 ngày như thay đổi hiệu quả của cùng một vận hành.
- Tối ưu trong lưới 36 ứng viên/họ, chưa phải tối ưu toàn cục.
  Ghép theo service dùng kết quả cả validation là hậu kiểm; nhóm
  ghép có thể thiên về SKU dễ có service chung.
- Chưa có kiểm định độ chắc chắn; SKU cùng cửa hàng/ngày và các
  tổng chồng lấn không độc lập. Chưa đo hiệu quả ở kho doanh nghiệp.
- Một số kết quả test dự báo ở tuần 2/4 đã được xem riêng. Chưa
  đánh giá test tồn kho chính sau đóng băng; không gọi toàn bộ
  test của dự án là chưa từng dùng.

## Quyết định cho sản phẩm và phần việc còn lại

Giữ backend LightGBM tổng và ba cách đặt hàng để so sánh/giải
thích trong demo. Không tự chọn cấu hình theo kết quả tương lai;
cấu hình chưa có bằng chứng đạt hoặc không có nhu cầu phải có
trạng thái rõ ràng. Tính năng tự chọn có hiệu quả vẫn chưa nghiệm thu.
Hoàn thiện trải nghiệm và đóng gói tuần 11 vẫn là mục tiêu sản phẩm.

Bước tiếp khóa quy tắc/cấu hình và các lựa chọn từ toàn validation,
kiểm tra tái tạo rồi mới đánh giá test tồn kho chính. Báo cả chi
phí lẫn đáp ứng thực tế, không đổi tham số theo test. Kết luận cuối
cần cập nhật từ đánh giá đã khóa, giữ các kết quả validation này.

[Kế hoạch đóng băng và đánh giá](../docs/week10_freeze_plan.md).

## Nguồn đã đối chiếu

202 artifact của bảy run FINISHED đã được kiểm tra checksum; dữ
liệu tổng hợp trong [evidence](week10_validation_evidence.json).

- [Tuần 9: kết quả và độ nhạy](week9_sensitivity.md).
- [Mục 1: nhóm hàng/cửa hàng/thời gian](week10_error_analysis.md).
- [Mục 2: nhóm từ train](week10_segmentation.md).
- [Trial 1](week10_policy_selection.md), [trial 2](week10_service_buffer.md).

Bằng chứng kiểm thử gần nhất sinh viên xác nhận: **760 passed,
1 warning in 70.99s**. Kiểm thử hỗ trợ độ tin cậy code, không thay
bằng chứng hiệu quả đặt hàng. Chưa xác nhận đã trình bày bảng cuối
với giảng viên hoặc tạo tag cuối; checkbox file tiến độ không thay
cho bằng chứng số liệu, Git và nghiệm thu tương ứng.
