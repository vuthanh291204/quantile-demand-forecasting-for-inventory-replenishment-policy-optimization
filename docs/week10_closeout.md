# Chốt phần thí nghiệm tuần 10

Đã hoàn tất và có output sinh viên xác nhận: phân tích lỗi, phân nhóm
từ train, hai trial cải tiến validation, khóa lựa chọn/trạng thái đầu
test, fresh training validation để tái tạo, kiểm tra mã thực thi, seal
và test tồn kho chính đủ 81 kịch bản. Mã thực thi commit `2236da6`,
kết quả test commit `bdf6088`; phiên bản thí nghiệm dùng tag
`v1.0-experiments` trên commit kèm kết luận cuối.

[Báo cáo kết luận và tài liệu Mốc 3](../reports/week10_final_conclusions.md)
có liên kết toàn bộ bảng test, độ nhạy và evidence. Kết luận: chưa
chứng minh giảm chi phí ổn định ở cùng mức đáp ứng trên toàn tập;
hiệu quả có điều kiện theo chi phí/nhóm, không áp dụng mặc định phân vị.
Kết quả validation cũ vẫn giữ, không đổi tham số theo điểm test.

Sinh viên đã xác nhận chạy/xem báo cáo; chưa ghi nhận đã gửi/trình
bày kết quả cuối với giảng viên hoặc nhận phản hồi. Checkbox ở file
Downloads không thay cho xác nhận giao tiếp thực tế đó; không sửa file
gốc hoặc tự gửi liên lạc. Tài liệu Mốc 3 đã sẵn để sinh viên sử dụng.

Tuần 11 còn phải hoàn thiện sản phẩm theo mục tiêu đã thống nhất:

- Quy tắc từ chối/dự phòng rõ ràng, không trình bày cấu hình chưa có
  bằng chứng đạt như khuyến nghị. Không lấy tiền test thấp nhất làm
  bộ chọn chính sách; quy tắc mới cần đánh giá hợp lệ riêng.
- Hoàn thiện luồng demo/giải thích quyết định, lỗi và giới hạn kịch bản;
  chỉ hỗ trợ kịch bản backend thực sự có và tải sẵn artifact khi demo.
- Đo thời gian phản hồi, kiểm tra cài/chạy, Docker và môi trường sạch;
  tái tạo thí nghiệm hiện tại chưa phải nghiệm thu môi trường sạch.
- Chuẩn bị bằng chứng demo và hướng dẫn sử dụng. Giữ PyTorch là ứng
  viên, không mở tìm tham số mới trên test đã chấm.

Chưa tự coi sản phẩm hoàn tất hoặc có hiệu quả tại kho doanh nghiệp.
Không có thay đổi code sau khóa ở lượt tổng hợp này nên giữ bằng
chứng 826 tests đã được sinh viên xác nhận, không chạy lại huấn luyện
hoặc chấm test chỉ để viết kết luận.
