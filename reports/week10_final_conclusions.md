# Kết luận thí nghiệm tuần 10 và tài liệu Mốc 3

Ngày 26/11/2026. Kết quả test tồn kho chính đã được sinh viên chạy lại
và xác nhận xem được báo cáo. [Số liệu trích xuất và checksum](week10_final_evidence.json),
[HTML đầy đủ](simulation/week10_test/f7b92cd5328643a7a806b13fd0d3b2c4/report.html),
[729 dòng tổng hợp](simulation/week10_test/f7b92cd5328643a7a806b13fd0d3b2c4/summary.csv),
[324 dòng so sánh](simulation/week10_test/f7b92cd5328643a7a806b13fd0d3b2c4/paired_summary.csv).

## Trả lời câu hỏi nghiên cứu

**Chưa có bằng chứng để kết luận đặt hàng bằng phân vị tổng giảm chi
phí ổn định so với thống kê lịch sử ở cùng mức đáp ứng trên toàn tập.**
Kết quả phụ thuộc giả định chi phí và nhóm sản phẩm được so sánh.
Ở cơ sở, trong nhóm test có đúng cùng lượng đáp ứng ở cả ba cách,
phân vị đắt hơn lịch sử **13,699672%**, nhưng nhóm này chỉ có **12 SKU**.
Không thể suy rộng kết quả đó cho 297 SKU hoặc cho kho thực tế.

Trên giao nhóm khuyến nghị đã xác định bằng validation, chi phí và mức
đáp ứng thực tế trên test khác nhau. Đây là bằng chứng về đánh đổi và
khả năng duy trì service, chưa phải so sánh chi phí ở cùng service.
Cùng mục tiêu hiệu chỉnh 95% không bảo đảm đạt 95% trong kỳ sau.

## Thiết kế và phạm vi đã khóa

297 chuỗi FOODS tại CA_3/TX_2/WI_1; train d_1–d_1605, validation
d_1606–d_1773, test tồn kho chính d_1774–d_1941, mỗi kỳ chấm 168 ngày.
LightGBM học trực tiếp các phân vị tổng nhu cầu; không cộng phân vị
từng ngày. Giữ seed 29, 500 cây, bốn luồng, q50/q90/q95, refit 28 ngày.

Chọn min chi phí đạt mục tiêu trong 36 ứng viên/họ bằng toàn validation,
khóa riêng từng SKU/họ/kịch bản. Không nhu cầu hoặc không ứng viên đạt
thì không khuyến nghị, không gán cấu hình chưa đạt là hợp lệ. Test chỉ
mô phỏng các lựa chọn này; không matcher/chọn lại theo kết quả test.

Đủ 81 giả định: L=3/7/14 ngày, lưu kho 10/20/30% năm, phí đặt
0/0,10/1 USD mỗi lần đặt dương, mục tiêu đáp ứng theo lượng 90/95/98%.
Giá bán d_1773 đại diện giá trị hàng trong test, tồn đầu tính từ 56
ngày quá khứ, pipeline đầu rỗng. Đây là **giả định mô phỏng**, không
tham số kho doanh nghiệp hoặc kết quả tiết kiệm thực tế.

R/Q cố định tính trước test, (s,S) lịch sử và phân vị cập nhật theo
thông tin tới cuối ngày đặt. Mỗi refit chỉ học nhãn kết thúc trước/tại
cutoff; các mốc sau sử dụng quan sát test đã xảy ra theo giao thức.
Đây là backtest có cập nhật, không phải mô hình chỉ học một lần rồi
không quan sát kỳ sau. Calendar/SNAP/sự kiện tương lai biết trước là
giả định; không dùng điểm test để chọn mô hình hoặc tham số.

## Kết quả cơ sở trên test

Cơ sở L=3, lưu kho 20% năm, phí đặt 0, mục tiêu 95%. Trên **270 SKU
có khuyến nghị ở cả ba họ từ validation**, giữ cả ca test hụt mục tiêu:

- Cố định: 695,723025 USD; pooled fill 89,900797%, macro fill 86,227281%;
  118 SKU đạt, 151 hụt mục tiêu, một không có nhu cầu test.
- Lịch sử: 695,817068 USD; pooled fill 94,878931%, macro fill 93,157679%;
  143 đạt, 126 hụt, một không có nhu cầu.
- Phân vị: 711,524258 USD; pooled fill 94,658375%, macro fill 92,938025%;
  119 đạt, 150 hụt, một không có nhu cầu.

Phân vị đắt hơn lịch sử **2,257373%** và pooled fill thấp hơn **0,220556
điểm phần trăm** ở nhóm này. Không có ưu thế đồng thời tiền/service
trong cơ sở. Pooled fill lấy tổng lượng đáp ứng chia tổng nhu cầu;
macro fill lấy trung bình tỷ lệ của các SKU có nhu cầu, nên hai số khác nhau.

Nhóm **12 SKU có nhu cầu dương và đúng cùng lượng đáp ứng** ở cả ba
họ chỉ được lọc thụ động sau chấm, không đổi lựa chọn. Tiền cố định
22,977868 USD, lịch sử 19,134104 USD, phân vị 21,755414 USD; pooled
fill chung 98,726115%, macro fill 98,227087%, 10 đạt/2 hụt mục tiêu.
Giữ hai ca hụt này, không chỉ báo các SKU đạt. Nhóm nhỏ và được xác
định sau chấm, không phải quy tắc chọn SKU trước khi triển khai.

Nhóm khuyến nghị riêng ở cơ sở là 270/279/291 SKU cho cố định/lịch sử/
phân vị. Không lấy tổng tiền của ba nhóm khác nhau để suy ra tiết kiệm.
SKU đã có lựa chọn nhưng test không nhu cầu vẫn có tiền; fill/đạt mục
tiêu không xác định. SKU không có khuyến nghị giữ kết quả test null.

## Độ nhạy trên đủ 81 kịch bản test

Trên giao nhóm khuyến nghị từ validation, mỗi ô có 244–272 SKU:

- So lịch sử, phân vị rẻ hơn ở **30 ô**, đắt hơn **51 ô**. Phí đặt
  0/0,10/1 USD tương ứng rẻ hơn 3/0/27 trong mỗi nhóm 27 ô.
- Chênh tiền phân vị/lịch sử trải từ −37,75% tới +19,02%; chênh pooled
  fill từ −0,834 tới +7,082 điểm phần trăm. Không tách số tiền khỏi
  service hoặc gọi 30 ô là so sánh cùng service.
- So ngưỡng cố định, phân vị rẻ hơn 36 ô, đắt hơn 45 ô; pooled fill
  phân vị cao hơn trong lưới này. Chi phí thấp của cách cố định có thể
  đi cùng mất bán nhiều hơn, như cơ sở đã cho thấy.

Trong nhóm lọc thụ động đúng cùng lượng đáp ứng cả ba họ, mỗi ô chỉ
còn **4–36 SKU**, không có ô rỗng:

- So lịch sử, phân vị rẻ hơn **53 ô**, đắt hơn **28 ô**; theo phí đặt
  0/0,10/1 là rẻ hơn 9/17/27 trong mỗi nhóm 27 ô. Chênh tiền từ
  −51,05% tới +29,69%; cơ sở vẫn đắt hơn lịch sử 13,70%.
- So ngưỡng cố định, phân vị rẻ hơn 74 ô, đắt hơn bảy ô.

Các con số này mô tả kết quả có điều kiện của các đường đã khóa. Không
có ưu thế đồng nhất, nhưng có các kịch bản phân vị có lợi trong phạm
vi đo. **Không suy ra quy tắc “phí cao thì luôn chọn phân vị”** hoặc
tự đổi tham số theo test. Các ô dùng lại cùng dữ liệu, nhóm SKU có thể
khác nhau; 53/81 hay 30/81 không phải xác suất thắng, và 81 ô không
phải 81 thí nghiệm độc lập. L thay đổi đi kèm tồn đầu thay đổi.

## Liên hệ kết quả validation và các thử cải tiến

[Kết luận validation](week10_validation_conclusions.md) giữ nguyên:
trên nhóm ghép đúng cùng lượng đáp ứng 264 SKU, phân vị đắt hơn lịch
sử 5,472703%; rẻ hơn ở 22/81 ô độ nhạy validation. Không so trực tiếp
22 ô validation với 53 ô test thành mức cải thiện: cách chọn, nhóm so,
kỳ nhu cầu, tồn đầu và giá trị hàng khác nhau. Test dùng cấu hình khóa,
không dùng matcher chọn lại để làm cho đáp ứng bằng nhau.

Trial combined giảm tiền nhưng service giảm; trial biên chọn 98%/100%
chưa đạt cổng phát triển. Giữ kết quả âm, không nhận chúng làm cải tiến
đã chứng minh. PyTorch/GRU ngày đã thử ở tuần 7; chưa có backend GRU
tổng phù hợp cho kho, tiếp tục là ứng viên cho nghiên cứu sau, không
mặc định bỏ hoặc coi học sâu tốt hơn. Sau test này không tiếp tục tìm
tham số trên cùng test; cải tiến mới cần giao thức và dữ liệu đánh giá mới.

## Bằng chứng tái tạo và giới hạn

Nguồn 4A `efd45220cfcd4f38a6b6780a2db19d4e`, fresh validation 4B
`4cf55a8e69904d84a62f4f970bace175`, mã thực thi test `2236da6`.
Seal/snapshot 175 file được lưu trước nạp nhãn test; không sửa code sau
khóa. 54 lần fit validation mới tái tạo dự báo/ngưỡng/đường/lựa chọn.

Hai run test chính `87b7843ad72a4eff84a0b12736e7c27a` và
`f7b92cd5328643a7a806b13fd0d3b2c4` đều FINISHED: 54 mô hình,
598.752 dự báo tổng, 14.993 đường, 2.518.824 dòng ngày, 72.171 dòng
kết quả/trạng thái. **193/196 artifact giống từng byte**; ba khác biệt
chỉ là metadata run mô hình mới. Dự báo/ngưỡng/nhật ký/kết quả/seal khớp.
Sinh viên xác nhận xem báo cáo. Bộ **826 tests đạt**, một cảnh báo cũ,
đã xác nhận trên cùng mã; số tests không thay cho bằng chứng hiệu quả.

Các giới hạn cần giữ khi trình bày:

- Tập con chỉ ba cửa hàng, FOODS, chuỗi có lịch sử dài; bước chọn tập
  con ban đầu dùng thống kê cả kỳ nên có nhìn validation/test.
- Một số điểm test dự báo đã xem ở tuần 2/4; không gọi toàn bộ test là
  chưa từng được sử dụng. Phép chấm tồn kho chính mới được khóa sau
  các trial validation, nhưng không xóa giới hạn lịch sử đó.
- Sales đại diện nhu cầu, quan sát đủ nhu cầu kể cả phần mất bán,
  lost sales/giao đúng đủ/đóng cửa 25/12 là giả định. Không biết chắc
  ngày sales=0 của M5 do không nhu cầu hay hết hàng tại kho thật.
- Tiền chỉ gồm lưu kho trên tồn cuối ngày và phí đặt, chưa gồm mua
  hàng, lợi nhuận, phạt thiếu, vốn hàng đang về hoặc thanh lý. Tồn/
  pipeline cuối kỳ vẫn giữ nhật ký; chưa có warm-up hoặc kiểm định
  độ chắc chắn. Các SKU/ngày/nhãn tổng chồng lấn không độc lập.
- Tối ưu trong lưới giới hạn, chưa tối ưu toàn cục; nhóm cùng service
  test nhỏ và hậu kiểm. Không khẳng định hiệu quả ở doanh nghiệp.

## Quyết định sản phẩm và bàn giao Mốc 3

Giữ LightGBM tổng và ba cách đặt hàng để giải thích/so sánh trong demo.
Không mặc định phân vị tốt hơn hoặc lấy cách rẻ nhất trên test làm bộ
khuyến nghị. Tự chọn/dự phòng có hiệu quả chưa nghiệm thu; cấu hình chưa
đạt phải được cảnh báo hoặc từ chối, không gán thành khuyến nghị hợp lệ.

Tuần 11 ưu tiên trải nghiệm, trạng thái lỗi/từ chối rõ, tải sẵn artifact,
đo phản hồi, Docker/README và kiểm tra môi trường sạch. Giữ khung 12
tuần; kết luận nghiên cứu không có nghĩa sản phẩm đã hoàn tất.

Bộ Mốc 3 đã có bảng đầy đủ, độ nhạy, kết luận, bằng chứng tái tạo và
nguồn để sinh viên báo giảng viên. **Chưa ghi nhận đã gửi/trình bày hoặc
có phản hồi giảng viên.** Sinh viên có thể báo: đã khóa mô hình/quy tắc,
chạy đủ 81 kịch bản và tái tạo được; chưa có bằng chứng giảm tiền ổn
định ở cùng service toàn tập; cần hoàn thiện quy tắc từ chối/dự phòng
và đóng gói demo tuần 11. Không tự gửi liên lạc thay sinh viên.

Phiên bản thí nghiệm chốt bằng tag `v1.0-experiments` trên commit gồm
nguồn/kết quả đã xác nhận và kết luận này. Mã thực thi vẫn là `2236da6`,
commit kết quả test là `bdf6088`; tag không làm thay đổi các seal cũ.
