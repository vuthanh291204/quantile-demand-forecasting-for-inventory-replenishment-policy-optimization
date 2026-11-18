# Hướng dẫn làm việc trong dự án

Trước khi lập kế hoạch hoặc triển khai đầu mục mới, đọc
[mục tiêu sản phẩm](docs/project_objectives.md),
[giả định](docs/assumptions.md) và tài liệu tiến độ tuần liên quan.

- Mục tiêu chính là sản phẩm hỗ trợ bổ sung hàng chạy ổn, có ích và
  được kiểm chứng trong mô phỏng; thực nghiệm phục vụ mục tiêu đó.
- Chủ động thử cải tiến có đo lường. Giữ PyTorch là ứng viên cần đánh
  giá để tăng hiệu quả; quyết định tích hợp theo kết quả và khả năng
  vận hành, không mặc định bỏ hoặc mặc định mô hình học sâu tốt hơn.
- Giữ khung 12 tuần với ưu tiên cập nhật trong tài liệu mục tiêu: demo
  tối thiểu ở tuần 8, hoàn thiện/đóng gói ở tuần 11. Không chỉ trả lời
  câu hỏi nghiên cứu rồi xem như đã đủ sản phẩm.
- Trao đổi tiếng Việt, giải thích nghiệp vụ đơn giản, ghi rõ giả định;
  báo đúng kết quả, không hứa mức cải thiện chưa được đo.
- Với đầu mục có code: kiểm tra cục bộ, gửi lệnh chạy, chờ sinh viên
  gửi output/xác nhận, commit tiếng Anh rồi mới làm mục tiếp theo.
- Hiệu chỉnh bằng validation; không dùng nhu cầu tương lai để đề xuất
  hoặc chọn tham số theo kết quả test. Lịch sử kết quả đã lưu phải giữ
  nguyên; các cải tiến là thí nghiệm mới.
