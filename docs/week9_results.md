# Tuần 9, mục 5 — Phần kết quả và độ nhạy

Mục 4 được sinh viên xác nhận output, 708 tests đạt và xem được báo
cáo; commit `7d78fa3` — `Explain inventory sensitivity losses from
validated saved decisions`.

Mục 5 hoàn thành bản viết tại [báo cáo tuần 9](../reports/week9_sensitivity.md),
kèm [số liệu và hash nguồn](../reports/week9_sensitivity_evidence.json).
Đây là tài liệu trong repo theo định dạng các báo cáo trước. Không
thêm code ứng dụng, mô hình, mô phỏng hoặc thay cấu hình đã xác nhận.

## Nội dung đã tổng hợp

- Câu trả lời cho câu hỏi nghiên cứu trong phạm vi validation,
  tái tạo cơ sở và phân biệt tổng chi phí với số chuỗi thắng/thua.
- Đủ bốn tham số giả định, lưới 81 kịch bản, ghép đúng làm chính,
  dung sai 0,5 điểm phần trăm làm bổ sung.
- Chi phí khi đổi lưu kho, phí đặt, L và mục tiêu; các lát cắt chỉ
  dùng giao nhóm, kèm số chuỗi và service thực tế.
- Độ bao phủ đủ trạng thái, cả sáu chuỗi không có nhu cầu; phân rã
  chi phí và các ca thắng/thua có nhật ký.
- Giới hạn của mẫu, giá đại diện/chi phí giả định, tồn đầu/cuối kỳ,
  lưới/ghép hậu kiểm, kết quả chưa có kiểm định độ chắc chắn và phạm
  vi demo hiện tại. Các hàm ý sản phẩm và hướng thử validation tuần
  10 giữ PyTorch là ứng viên cải thiện có đo lường.

Số liệu chính: ở cơ sở phân vị đắt hơn lịch sử 5,472703%; phí đặt
0 đắt hơn ở 27/27 ô, phí 0,10 rẻ hơn ở 5/27 ô, phí 1 rẻ hơn ở
17/27 ô. Tổng lưới ghép đúng là 22 ô rẻ hơn lịch sử và 59 ô đắt hơn.
Các số đếm không là xác suất thắng hoặc mẫu độc lập. Đổi chung tỷ
lệ lưu kho dương khi phí 0 chỉ đổi thang chi phí.

## Truy vết và kiểm tra

Nguồn ghim là batch sinh viên `3e40465ccffa4361b773822d313f623e`,
hình `f238d1c7d22a4a5594b750916e954935`, chẩn đoán
`db79ffdd998e49bf942c19e4bd86c232`. Trước tổng hợp đã kiểm tra
137 artifact của ba run khớp checksum; trạng thái đều FINISHED.
Lịch sử thí nghiệm và các báo cáo tuần 6–8 giữ nguyên.

File evidence chứa:

- 162 dòng so cặp phần chính = 81 kịch bản × hai baseline;
- 162 dòng bổ sung dung sai trên nhóm riêng;
- ba dòng chi phí cơ sở, bốn dòng so cặp cơ sở qua hai dung sai;
- ba dòng đếm dấu theo phí và chín dòng coverage L–mục tiêu;
- 36 điểm chính sách trong bốn lát cắt của báo cáo, cùng hash/
  định danh giao nhóm ở nguồn và mọi hash artifact.

Đã đối chiếu bảng và số trong phần viết với nguồn chưa làm tròn;
kiểm tra liên kết nội bộ và xác nhận nguồn không đổi sau tổng hợp.
Sáu bảng số liệu có 24 dòng đã khớp nguồn; có
[biên bản kiểm tra phần viết](../reports/week9_report_verification.json).
Không thêm code nên không yêu cầu sinh viên chạy lại huấn luyện hoặc
toàn bộ kiểm thử. Bằng chứng code gần nhất vẫn là **708 passed,
1 warning in 97.10s** sinh viên đã gửi cho mục 4. Cảnh báo
SQLAlchemy/MLflow cũ được ghi trong tài liệu mục 4.

## Điểm dừng cuối tuần 9

Đã đủ năm đầu mục: lưới, batch, biểu đồ, ca thua và phần viết kết
quả. Mục 1–4 có xác nhận chạy của sinh viên; mục 5 là bản tài liệu
đã kiểm tra cục bộ, chờ sinh viên đọc/góp ý nội dung. Chưa ghi nhận
việc gửi/trình bày với giảng viên hoặc phản hồi.

Mở [reports/week9_sensitivity.md](../reports/week9_sensitivity.md)
bằng Markdown Preview để đọc. Các hình và HTML đã xác nhận được
liên kết trực tiếp trong báo cáo. Mục tiếp theo theo tiến độ là cải
thiện trên validation trước đóng băng/test tồn kho chính ở tuần 10;
chỉ bắt đầu sau khi sinh viên đã xem phần tổng hợp tuần 9.
