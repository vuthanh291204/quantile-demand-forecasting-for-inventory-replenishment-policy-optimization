# Tuần 10 — Thử cải tiến 2: lệnh chạy, kết quả và điểm dừng

[Giao thức ghi trước khi chạy](week10_service_buffer.md),
[cấu hình ba profile](../configs/inventory_service_buffer.toml).
Trial 1 commit `b8270d6` sau xác nhận sinh viên. Trial mới giữ
nguyên lịch sử và chỉ thay ngưỡng chấp nhận của giai đoạn chọn.

## Lệnh xác nhận

Từ gốc repo, `.venv` đã kích hoạt:

```powershell
python -m src.simulation.run_service_buffer
python -m pytest tests/test_service_buffer.py -q
python -m pytest -q
```

Không cần chạy lại trial 1, batch độ nhạy hoặc huấn luyện mô hình.
Lệnh đầu tạo run mới, giữ nguồn cũ, tái tạo profile 95% rồi chấm
mọi profile và đối chiếu simulator/metric gốc.

Kỳ vọng FINISHED: **297 chuỗi, ba profile, 3.564 dòng lựa chọn,
1.880 đường replay canonical, reference reproduced: True**.
`Passed development thresholds: []` là kết quả đo: chưa profile
nào đạt cổng; không phải lỗi chương trình.

Mở `report.html` theo đường dẫn chương trình in, xem đủ ba profile
và điều kiện coverage của mức 100%. Gửi output ba lệnh và xác
nhận xem được báo cáo; sau đối chiếu mới commit tiếng Anh.

## Kiểm tra cục bộ, chờ sinh viên

Run **`7f0b521e7e1741c58b646914518939df`** FINISHED,
[HTML](../reports/simulation/week10_service_buffer/7f0b521e7e1741c58b646914518939df/report.html),
[nhận xét nghiệp vụ](../reports/week10_service_buffer.md).

- Profile 95% khớp chính xác các lựa chọn, kết quả, summary và
  cổng cũ; không chỉnh mốc tham chiếu để tạo cải thiện.
- 11 tests mới đạt (2,40 giây), Ruff đạt trên ba file code/test mới.
  Có ca nhóm cố định, từ chối SKU làm tiền/mean trên nhóm con có
  vẻ tốt hơn nhưng không đạt cổng, giữ ca tương lai không đạt,
  no-demand, mẫu số 0, nguồn hỏng, thay lưới bị từ chối và đối
  chiếu số chưa làm tròn.
- 16 artifact khớp checksum, tám liên kết HTML và đủ ba bảng;
  đủ 297 SKU mỗi phương pháp/profile và 275 dòng mỗi bảng baseline.
  Mức 100% giữ nguyên một dòng không khuyến nghị, tỷ lệ tiền null.
- 1.880 đường không lặp đối chiếu khớp simulator/metric gốc. Hash
  lựa chọn giữ nguyên trước/sau khi chấm và nguồn cũ không thay đổi.

HTML được kiểm tra cấu trúc và liên kết; chưa ghi nhận agent đã
xem bố cục qua trình duyệt hoặc sinh viên đã chạy/xem trial 2.
Toàn repo **760 passed, 1 warning in 100.97s**; cảnh báo
SQLAlchemy/MLflow cũ. Kiểm tra cục bộ tắt plugin cache pytest vì
quyền cache trong sandbox, không bỏ test.
[Biên bản kiểm tra riêng](../reports/simulation/week10_service_buffer_verification.json).

## Điểm dừng sau trial

Cả ba cổng false. Mức 98% tăng số SKU đạt 95% ở giai đoạn sau
nhưng tiền tăng và pooled fill vẫn thấp hơn baseline; mức 100%
không giữ được toàn bộ coverage baseline. Không đưa profile mới
vào demo và không biến kết quả âm thành kết luận có tiết kiệm.

Đã chạy đủ ngân sách ba profile; chưa mở rộng thêm ngưỡng.
Sau xác nhận/commit cần tổng hợp kết luận và chốt kế hoạch đóng
băng/tái tạo/test tồn kho chính theo mục tiêu tuần 10. Quy tắc
chưa đủ bằng chứng phải giữ nhãn thử nghiệm; không dùng test để
chọn cách sửa, không tự đánh dấu tiêu chí khuyến nghị hiệu quả
đã đạt. PyTorch vẫn là ứng viên; chưa có GRU tổng cho trial này.
## Sinh viên xác nhận trial 2

Ngày 26/11/2026: run `8521a75e4ee945ba8df3fb941e6c7274` FINISHED,
đúng nguồn và các số đếm, reference reproduced True, danh sách
profile đạt rỗng. **16 artifact khớp từng byte** bản tham chiếu.
Sinh viên xác nhận xem được báo cáo; không suy ra đã làm thêm
kiểm tra thủ công. 11 tests đạt (2,20 giây), toàn repo **760 passed,
1 warning in 70.99s**, cảnh báo SQLAlchemy/MLflow cũ.

[Biên bản xác nhận riêng](../reports/simulation/week10_service_buffer_student_confirmation.json).
Giữ nguyên metadata lúc xuất. Chốt trial 2 để commit tiếng Anh,
rồi tổng hợp kết luận validation và kế hoạch đóng băng/tái tạo/test.

Đã commit trial 2: `af8d57e`. Phần tiếp theo là
[kết luận validation](../reports/week10_validation_conclusions.md) và
[kế hoạch đóng băng](week10_freeze_plan.md).
