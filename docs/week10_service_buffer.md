# Tuần 10 — Giao thức thử cải tiến 2: biên đáp ứng khi chọn cấu hình

Ghi trước khi chạy. Trial 1 được sinh viên xác nhận run
`a48d318569c64a8db7245e06947ae9b7`, 20 artifact khớp tham chiếu,
749 tests đạt; commit `b8270d6`. Giữ nguyên kết quả cổng false.
Đọc mục tiêu, giả định và tài liệu tuần 10 trước trial mới.

## Một yếu tố thay đổi, ngân sách giới hạn

Chỉ thay **ngưỡng chấp nhận trong giai đoạn chọn**: 95% (tái tạo
mốc), 98%, 100%. Mức 100% nghĩa là ứng viên đáp ứng đủ lượng đã
quan sát trong episode chọn; không bảo đảm tương lai đáp ứng đủ.
Đây là ba lựa chọn thí nghiệm tự đặt, không phải khuyến nghị ngành.
Ngân sách cố định ba profile; không thêm mức sau khi xem kết quả.

Giữ toàn bộ phần còn lại của trial 1: chọn d_1606–d_1689, chấm
d_1690–d_1773; 108 ứng viên, bốn phương pháp lựa chọn, hai snapshot
tồn đầu riêng có pipeline rỗng, giá tại d_1605, L=3, lưu kho
20%/năm, phí đặt 0. Dự báo/thống kê hằng ngày vẫn đúng mốc nguồn.
Không học mô hình, đổi lưới hoặc dùng test. Cả hai episode đã
thuộc validation phát triển được xem; không tạo test độc lập mới.

Với mỗi ngưỡng, từng SKU chọn ứng viên rẻ nhất trong quá khứ đạt
ngưỡng, cùng quy tắc phá hòa. Giữ không khuyến nghị nếu không nhu
cầu hoặc không có ứng viên đạt. Ngưỡng chấm tương lai luôn **95%**.
Không chọn lại cấu hình theo kết quả 84 ngày sau. Lưu mọi lựa chọn
và hash trước khi chấm các profile.

## Đối chứng và phạm vi kết luận

- Tái tạo profile 95% đúng lựa chọn, trạng thái, kết quả, summary
  và cổng của run sinh viên trial 1 trước khi đọc kết luận profile mới.
- Baseline chính luôn là **lịch sử chọn với 95%** của trial 1.
  Không đổi baseline lên 98/100% để tạo lợi thế tương đối.
- Nhóm tham chiếu cố định là 275 SKU baseline đã có lựa chọn từ
  trước. Mọi profile giữ đủ 275 dòng, kể cả không còn khuyến nghị
  hoặc tương lai chưa đạt. Báo riêng coverage trên đủ 297 SKU.
- Cổng vẫn yêu cầu không ít hơn số SKU đạt 95%, macro/pooled fill
  không thấp hơn và tiền thấp hơn lịch sử. Thêm điều kiện **còn
  khuyến nghị đủ toàn nhóm baseline**; nếu thiếu bất kỳ SKU nào thì
  cổng không đạt, chênh tổng tiền của nhóm tham chiếu để null.
  Không diễn giải tiền giảm do từ chối SKU như cải tiến.
- Không có nhu cầu trong episode chấm thì fill rate/đạt mục tiêu
  null, vẫn tính tiền nếu đã có khuyến nghị. Nhóm so không rỗng
  mới chấm được; chưa bảo đảm cùng service trong từng SKU.
- Báo đủ kết quả mọi profile. Gate đạt chỉ là tín hiệu validation;
  chưa chứng minh 95% mọi SKU, độ chắc chắn thống kê hoặc chi phí
  cùng service/test độc lập. Không sửa gate trial 1 hoặc lịch sử cũ.

Đối chiếu simulator/metric gốc cho hợp các đường được chọn không
lặp của ba profile. Dùng chung tồn đầu của trial 1 đã kiểm tra,
giữ tồn và pipeline cuối episode; không chuyển snapshot thành kho
liên tục. Chỉ đổi ngưỡng chọn nên chưa đánh giá tác động riêng của
đổi khởi tạo, refit, mô hình hoặc dạng chính sách.

## Sau lần chạy

Đây là phép thử có giới hạn để kiểm tra độ ổn định mức đáp ứng.
Không hứa tăng hiệu quả, không tự đưa profile thắng vào demo, đóng
băng hoặc mở test tồn kho. Các bước có code vẫn chờ sinh viên
chạy/xem/xác nhận rồi commit trước bước tiếp. Giữ PyTorch là ứng
viên đã thử ngày; backend tổng trong trial này vẫn là LightGBM.
