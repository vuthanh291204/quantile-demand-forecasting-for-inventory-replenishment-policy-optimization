# Tuần 8 — Tiến độ ghép mô hình và demo

**Ngày 22/11/2026: mục 1 đã được sinh viên xác nhận; tiếp theo là mục 2.**

Đã có phần nền tuần 1–7: tập con 297 chuỗi FOODS tại CA_3/TX_2/WI_1,
baseline, LightGBM ngày/phân vị tổng, GRU ngày, ba chính sách, simulator,
hàm chi phí và kết quả validation. Quyết định tuần 7 giữ LightGBM
cho demo ban đầu; GRU để đối chiếu, chưa làm backend đặt hàng.

## Mục 1 — Xuất và nạp dự báo

Bundle tham chiếu:
[`babcdaa30ee24d699f31d567fc83f8c7`](demo/forecast_bundles/babcdaa30ee24d699f31d567fc83f8c7/manifest.json).
Nguồn ghim và lệnh ở [hướng dẫn tuần 8](../docs/week8_integration.md).

- LightGBM ngày: 49.896 dòng, SHA-256
  `c5ceb1afbddf76b317e7540f72237a3afe275734855630aa4b43be27f8a674f8`.
- GRU ngày: 49.896 dòng, SHA-256
  `b9112715209760bd129d1b8318f910d42bdf1eaac908e526374bce44a0db4f2a`.
- LightGBM tổng: 199.584 dòng, SHA-256
  `e49510a34d89f27b3d70e7ca17fa6fe51997900d4538c41ebc135b6e0be80341`.

Cả 297 chuỗi đủ khóa; ngày phát hành chung cho lựa chọn demo là
d_1633/1661/1689/1717/1745. Chỉ hỗ trợ L=3, số ngày bù 1/3/7, các
phân vị tổng 0,50/0,90/0,95 theo artifact hiện có. Đây là giới hạn
triển khai ban đầu và giả định vận hành, chưa là cấu hình tối ưu.

Đã kiểm tra nguồn FINISHED/validation-only, checksum dữ liệu và
artifact, LightGBM trong bảng so sánh khớp nguồn gốc, mốc học không
vượt mốc phát hành, đủ khóa/ngày và phép hậu xử lý raw. File tổng
khớp từng byte nguồn; hai file ngày giữ nguyên các giá trị khi chuyển
từ CSV sang Parquet. Gói không chứa nhãn nhu cầu hoặc cấu hình chính
sách chọn bằng toàn bộ validation. Nạp lại không cần MLflow/PyTorch.

Kiểm thử mới **41 passed**; Ruff đạt. Toàn repo **538 passed, 2 warnings
in 121.21s**. Sau lần bổ sung kiểm tra cấu trúc manifest, 41 tests liên
quan chạy lại đạt trong 6,35 giây. Hai cảnh báo khi chạy toàn repo là
deprecation SQLAlchemy trong MLflow và quyền ghi cache pytest trong
sandbox; kiểm thử không thất bại.

Các ca kiểm tra gồm thiếu/trùng khóa, sai ngày/cutoff/horizon, NaN/Inf,
sai biến đổi phân vị/cờ sửa, nguồn failed/deleted/test, sai checksum,
thiếu file, sai số dòng và kịch bản không có dự báo. Vòng xuất/nạp
kiểm tra không ghi đè nguồn hoặc lần xuất trước; dữ liệu trả cho một
lựa chọn có mốc chính xác và là bản sao, không dùng dự báo của ngày khác.

## Phần chưa thực hiện

Chưa có lời gọi đề xuất lượng đặt từ tồn người dùng nhập, vòng mô
phỏng mới, ghép mức đáp ứng thực tế, bảng chi phí mới hoặc Streamlit.
Chưa đánh giá test tồn kho. Số test phần mềm đạt không chứng minh
giảm chi phí kho; kết quả và các giới hạn tuần 6–7 được giữ nguyên.

Sinh viên gửi bundle
[`9c94cca2343a4e209d031079f5c34766`](demo/forecast_bundles/9c94cca2343a4e209d031079f5c34766/manifest.json).
Ba file dự báo khớp từng byte tham chiếu, manifest chỉ khác mã bundle.
Kiểm thử sinh viên: **41 passed in 5.06s**, toàn repo **538 passed,
1 warning in 55.05s**; cảnh báo deprecation MLflow đã biết. Mục 1 được
xác nhận; commit tiếng Anh trước khi ghép quyết định và mô phỏng.
