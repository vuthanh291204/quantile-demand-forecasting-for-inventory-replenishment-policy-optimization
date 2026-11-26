# Tuần 10 — Thử cải tiến 1: chạy, kiểm tra và điểm dừng

[Giao thức viết trước lần chạy](week10_policy_selection.md),
[cấu hình](../configs/inventory_policy_selection.toml).
Mục phân nhóm đã commit `263f2de` sau xác nhận sinh viên; đây là
thí nghiệm phát triển mới, không sửa bảng tuần 6–9 hoặc mục 1–2.

## Lệnh xác nhận

Từ gốc repo, `.venv` đã kích hoạt:

```powershell
python -m src.simulation.run_policy_selection
python -m pytest tests/test_policy_selection.py -q
python -m pytest -q
```

Lệnh đầu không học mô hình, mở test hay chạy lại batch độ nhạy.
Nó tái dùng ngưỡng đã xác nhận, chạy episode chọn và episode chấm
đúng giao thức, tạo run mới và giữ lịch sử cũ.

Kỳ vọng FINISHED, 297 chuỗi, 32.076 lượt ứng viên giai đoạn chọn,
1.188 dòng lựa chọn/trạng thái và **829 đường replay canonical**.
`Development adoption gate passed: False` là kết quả đo đã đối chiếu,
**không phải lỗi chương trình**. Không sửa cổng hoặc nới điều kiện
để đổi thành True sau khi đã xem số liệu.

Mở `report.html` theo đường dẫn output, xem bảng giao nhóm và các
điều kiện của cổng; gửi output ba lệnh cùng xác nhận xem được báo cáo.
Sau xác nhận mới commit tiếng Anh rồi làm bước tiếp theo.

## Kiểm tra cục bộ

Run `9836c4fc9f994dda9019d7ed66b4f5f8` FINISHED,
[HTML](../reports/simulation/week10_policy_selection/9836c4fc9f994dda9019d7ed66b4f5f8/report.html),
[nhận xét nghiệp vụ](../reports/week10_policy_selection.md).

- 11 tests mới đạt (2,43 giây), Ruff đạt cho ba file code/test mới.
- Toàn repo **749 passed, 1 warning in 98.24s**. Cảnh báo
  SQLAlchemy/MLflow cũ; tắt plugin cache pytest ở lần kiểm tra cục
  bộ do quyền cache trong sandbox, không bỏ test.
- 20 artifact khớp checksum, 10 liên kết HTML hợp lệ và đủ bốn
  bảng. Đã kiểm tra đủ 297 SKU mỗi phương pháp, đúng trạng thái từ
  chối và hash lựa chọn giữ nguyên trước/sau khi chấm.
- 829 đường được chạy lại bằng simulator/metric gốc, đối chiếu
  số nguyên tồn/lượng đáp ứng/đơn/ngày thiếu/pipeline cuối và tiền
  với phép tính lô. Không thêm MLflow run huấn luyện mô hình.
- Có test đổi toàn bộ nhãn/ngưỡng giai đoạn sau mà kết quả chọn
  và tồn đầu giai đoạn trước không đổi; có ví dụ tính tay, fallback
  sang họ khác, không đủ bằng chứng, service giảm dù tiền giảm,
  giữ ca thất bại trong giao nhóm và no-demand vẫn có tiền.

HTML được kiểm tra cấu trúc/liên kết; chưa ghi nhận agent đã xem
bố cục qua trình duyệt hoặc sinh viên đã chạy/xem trial này.
[Biên bản kiểm tra riêng](../reports/simulation/week10_policy_selection_verification.json).

## Điểm dừng

Cổng chưa đạt: tiền thấp hơn nhưng macro/pooled fill thấp hơn lịch
sử trên giao 275 SKU đã chọn từ trước. Chưa đưa quy tắc combined
vào planner/Streamlit và chưa tự đánh dấu tiêu chí sản phẩm đã đạt.

Một hướng cần thử tiếp trên validation là độ ổn định mức đáp ứng
khi chuyển giai đoạn, thay vì chọn chỉ theo tiền thấp nhất vừa đạt
ngưỡng. Đây là giả thuyết, chưa là nguyên nhân được chứng minh;
thí nghiệm tiếp cần ngân sách/tiêu chí riêng trước chạy, không dùng test.
Giữ PyTorch là ứng viên nhưng chưa có phân vị tổng GRU cho kho.
Chưa làm kết luận cuối, đóng băng, test tồn kho chính hoặc gắn tag.

## Sinh viên xác nhận trial 1

Ngày 26/11/2026: run `a48d318569c64a8db7245e06947ae9b7` FINISHED,
đúng nguồn/số đếm và giữ cổng false. **20 artifact khớp từng byte**
bản tham chiếu. Sinh viên xác nhận xem được báo cáo; không suy ra
đã làm thêm kiểm tra thủ công. 11 tests mới đạt (2,91 giây), toàn
repo **749 passed, 1 warning in 74.11s**; cảnh báo MLflow cũ.

[Biên bản xác nhận riêng](../reports/simulation/week10_policy_selection_student_confirmation.json).
Giữ metadata lúc xuất. Chốt trial 1 để commit tiếng Anh, không
tích hợp quy tắc chưa đạt vào demo; thử tiếp cần giao thức riêng.

Đã commit trial 1: `b8270d6`. Trial 2 có
[giao thức riêng](week10_service_buffer.md) và
[lệnh chạy/kết quả](week10_service_buffer_results.md).
