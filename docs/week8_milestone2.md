# Tuần 8, mục 7 — Chuẩn bị báo cáo Mốc 2

Mục 6 đã commit `ff7dfcc` — `Add the validated Streamlit inventory
planning demo`. Sinh viên gửi output 26/654 tests đạt và xác nhận đã
xem được giao diện ngày 24/11/2026. Mục 7 là phần tài liệu và chuẩn
bị trình bày; không thay code hoặc chạy thêm thí nghiệm.

## Tài liệu dùng để báo cáo

[Báo cáo Mốc 2](../reports/week8_milestone2.md) tổng hợp phần đã làm,
kết quả chính, ví dụ, giả định/giới hạn, kế hoạch tiếp theo và câu hỏi
xin góp ý. Dùng bản này để gửi hoặc trình bày; các run/checksum kỹ
thuật đã có liên kết về nguồn, không cần đọc toàn bộ báo cáo kỹ thuật
[week8_integration.md](../reports/week8_integration.md) với giảng viên.

Nội dung chính cần nói: đã có demo tích hợp chạy được; phần so sánh
chính giữ đúng service trong từng chuỗi; phân vị hiện đắt hơn lịch sử
khoảng 5,47% trên nhóm 264 chuỗi. Chưa có kết luận độ nhạy hoặc test
tồn kho chính; sản phẩm tiếp tục cần cải tiến và đóng gói.

## Kịch bản trình bày đề xuất

Thời lượng **5–7 phút là gợi ý**, chưa phải yêu cầu từ giảng viên.

1. Nêu đề tài và mục tiêu: hỗ trợ lượng đặt từ dự báo bất định,
   đánh giá chi phí ở cùng mức đáp ứng thay vì chỉ so lỗi dự báo.
2. Mở Streamlit tại tab lập kế hoạch. Giữ ví dụ mặc định
   `FOODS_2_148_WI_1_evaluation / d_1633`, tồn 5, 4 đang về d_1635,
   cover=7, q=0,95 và 28 ngày; bấm **Đề xuất và mô phỏng**.
3. Giải thích vị thế 9, ngưỡng phân vị s=15, S=24 nên đặt 15, về
   d_1636; mở biểu đồ và nhật ký để chỉ ra nhận hàng/biến động tồn.
   Nhấn mạnh tồn/pipeline, L và chi phí là giả định.
4. Mở tab đối chiếu validation, nạp bảng: 264 chuỗi ghép đúng,
   service trung bình 97,783363%, chi phí 3,363218 / 3,498021 /
   3,689457 USD/chuỗi/168 ngày. Đây là kết quả khác phạm vi ví dụ
   28 ngày vừa chạy; không dùng để tự chọn chính sách trước kỳ.
5. Nếu đủ thời gian, cho xem ca không có nhu cầu hoặc chưa đạt mục
   tiêu theo [hướng dẫn demo](week8_streamlit.md). GRU chỉ đối chiếu
   dự báo ngày, chưa có đánh giá chi phí kho tương ứng.
6. Nêu việc tiếp theo ở tuần 9 và hỏi các câu trong báo cáo. Ghi
   nhận góp ý, không tự sửa thí nghiệm lịch sử để khớp kỳ vọng.

Trước buổi báo cáo, mở sẵn ứng dụng bằng lệnh sau từ thư mục gốc,
với `.venv` đã kích hoạt và dữ liệu đã chuẩn bị:

```powershell
python -m streamlit run app/streamlit_app.py
```

Kiểm tra trước ví dụ mặc định, đường dẫn báo cáo HTML và dữ liệu.
Nếu thiếu thời gian mở ứng dụng, có thể trình bày HTML kết quả và
ba hình chẩn đoán đã lưu; đó là phương án trình bày dự phòng, không
phải bằng chứng đã demo trực tiếp hoặc đã khắc phục lỗi môi trường.

## Trạng thái Mốc 2 và ghi nhận phản hồi

- [x] Phần kỹ thuật mục 1–6 đã được sinh viên xác nhận và commit.
- [x] Đã chuẩn bị báo cáo, kịch bản demo và câu hỏi xin góp ý.
- [ ] Sinh viên gửi hoặc trình bày với giảng viên.
- [ ] Ghi lại phản hồi và thống nhất điều chỉnh ưu tiên nếu có.

Khi đã trao đổi, bổ sung ngày gửi/trình bày, nhận xét thực tế của
giảng viên và hành động thống nhất vào mục này. Hiện chưa có dữ liệu
để điền các thông tin đó. Checklist trong file tiến độ nguồn không
thay xác nhận thực tế về việc gửi và nhận phản hồi.

Phần chuẩn bị mục 7 đã hoàn tất; bước giao tiếp Mốc 2 còn chờ sinh
viên. Không đặt lịch báo cáo, tự gửi tin hoặc đánh dấu giảng viên đã
chấp thuận thay sinh viên. Chưa triển khai tuần 9 trong đầu mục này.
