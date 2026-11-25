# Tuần 9, mục 3 — Biểu đồ độ nhạy

**Sinh viên đã xác nhận output và xem được report.html; đã đối
chiếu artifact, chốt mục 3 để commit trước mục 4.** Mục 2 đã xác nhận và commit **`16cb2e5`** —
`Run and validate the full inventory sensitivity scenario grid`.

Nguồn ghim ở
[inventory_sensitivity_plots.toml](../configs/inventory_sensitivity_plots.toml):
run sinh viên **`3e40465ccffa4361b773822d313f623e`**. Không tự lấy
thư mục mới nhất, không huấn luyện, mô phỏng, chọn lại chính sách
hoặc đọc nhu cầu test. Giữ nguyên run nguồn và mọi lịch sử trước.

## Cách tạo hình đã chọn trước khi diễn giải kết quả

- Phần chi phí chính dùng **ghép đúng**, dung sai 0: ba cách có
  cùng lượng đáp ứng trên cùng nhu cầu trong từng chuỗi/kịch bản.
- Trong mỗi khung đường cong, lấy **giao định danh chuỗi** qua mọi
  giá trị trục x trước khi tính trung bình. Không lấy mỗi điểm một
  nhóm thành công riêng. Ghi số chuỗi và lưu danh sách/hash nhóm.
- Hình theo lưu kho giữ **mục tiêu cơ sở 95%**; hình theo phí đặt,
  thời gian chờ và mục tiêu đáp ứng giữ **lưu kho cơ sở 20%/năm**.
  Các lát cắt đọc từ giao thức đã chốt, không chọn theo cách thắng.
- Chi phí trung bình đều qua chuỗi, đơn vị **USD/chuỗi/168 ngày**.
  Mức đáp ứng trên hình là trung bình đều các tỷ lệ lượng đáp ứng/
  nhu cầu của từng chuỗi. Tỷ lệ gộp theo tổng lượng có cột riêng
  trong CSV, không tráo với tỷ lệ trung bình này.
- Cùng nhóm qua các điểm x chưa nghĩa service thực tế bằng nhau
  qua các điểm. Do đó có hình service đi kèm L và mục tiêu; đường
  thực tế của ba cách trùng nhau trong từng điểm vì đang ghép đúng.
- Khi đổi L, tồn đầu cũng đổi theo cùng công thức train; hình
  chưa cô lập tác động thuần của thời gian chờ.
- Phép ghép tìm mức đáp ứng chung nhỏ nhất đạt mục tiêu, rồi chọn
  ứng viên rẻ nhất tại mức đó. Đây không phải cực tiểu trên mọi
  mức đáp ứng. Không ép đường chi phí tăng theo mục tiêu hoặc sửa
  số quan sát để khớp kỳ vọng. Giữ phân biệt với kiểm tra minimum
  feasible cost tuần 6.
- Không có giao chuỗi thì không vẽ số 0. Tỷ lệ chênh chi phí có
  mẫu số lịch sử bằng 0 thì không xác định. Không đưa khoảng tin
  cậy tự giả định vào hình.
- Bản đồ màu phủ đủ **81 kịch bản**, dùng nhóm ghép riêng của mỗi
  kịch bản và ghi số chuỗi; không suy chênh giữa nhóm khác nhau
  thành tác động riêng của tham số.
- Bảng độ bao phủ giữ đủ ca chưa đạt, chưa có service chung và
  không nhu cầu. Chỉ gộp các mức lưu kho/phí đặt sau khi kiểm tra
  định danh/trạng thái thật sự giống nhau. Dung sai 0,005 là bổ
  sung về số chuỗi so được, không gọi là cùng service tuyệt đối.

Tất cả L, tỷ lệ lưu kho, phí đặt và mục tiêu là **giả định vận
hành**. Đây là mô tả hậu kiểm validation đã dùng phát triển, chưa
phải bằng chứng trên test độc lập hoặc tiền tiết kiệm ở kho thật.

## Tám hình xuất PNG và SVG

1. `cost_by_holding_rate`: chi phí theo 10/20/30% mỗi năm; chín
   khung L × phí đặt, mục tiêu 95%.
2. `cost_by_order_fee`: chi phí theo phí 0/0,10/1 USD mỗi lần đặt;
   chín khung L × mục tiêu, lưu kho 20%.
3. `cost_by_lead_time`: chi phí theo L=3/7/14; chín khung phí đặt
   × mục tiêu, lưu kho 20%, giao chuỗi qua cả ba L.
4. `service_by_lead_time`: mức đáp ứng thực tế và mục tiêu trên
   đúng các nhóm của hình 3.
5. `cost_by_service_target`: chi phí theo 90/95/98%; chín khung
   L × phí đặt, lưu kho 20%, giao chuỗi qua cả ba mục tiêu.
6. `service_by_service_target`: mức đáp ứng thực tế và mục tiêu
   trên đúng các nhóm của hình 5.
7. `cost_gap_all_scenarios`: 81 ô, chênh tổng chi phí phân vị so
   lịch sử theo phần trăm trên nhóm ghép đúng trong từng ô. Dương
   là đắt hơn, âm là rẻ hơn; hiển thị thêm độ chính xác gần 0 để
   tránh biến chênh nhỏ thành vẻ ngoài bằng nhau.
8. `coverage_and_tolerance`: giữ bốn trạng thái trên đủ 297 chuỗi
   và so số ghép đúng với dung sai 0,5 điểm phần trăm. Hai nhóm
   có thể khác nhau, không dùng làm hiệu ứng chi phí của dung sai.

Các tham số ngoài trục x được ghi trên chính hình. Thang chi phí
thích ứng từng khung và bắt đầu từ 0; không so độ dốc bằng mắt giữa
hai khung có thang khác nhau. Dùng SVG khi chèn báo cáo cần phóng to.

## Chạy và kiểm tra

Từ thư mục gốc trong `.venv`:

```powershell
python -m src.simulation.run_sensitivity_plots
python -m pytest tests/test_sensitivity_plots.py -q
python -m pytest -q
```

Lệnh đầu tạo thư mục mới
`reports/simulation/week9_sensitivity_plots/<run_id>/`, gồm 8 PNG,
8 SVG, `report.html`, metadata/snapshot và năm CSV:

- `plot_points.csv`: **324 dòng**, bốn họ đường cong × chín khung
  × ba điểm × ba cách; giữ chi phí, service trung bình và gộp.
- `plot_panels.csv`: **36 dòng** mô tả khung/nhóm chuỗi.
- `plot_cohorts.csv`: từng định danh trong giao nhóm; số dòng tùy
  các nhóm thực tế, không phải nhân trọng số theo lượng bán.
- `grid_overview.csv`: **81 dòng**, đủ nhóm và chênh chi phí từng
  kịch bản, bao gồm mẫu số và tổng chi phí của ba cách.
- `plot_coverage.csv`: **72 dòng**, bốn trạng thái × chín cặp
  L/mục tiêu × hai dung sai sau kiểm tra tính bất biến theo tiền.

Mở `report.html` từ đường dẫn cuối output để xem đủ tám hình và
bảng 81 kịch bản. Kiểm tra chữ/đơn vị/nguồn không bị cắt và đọc rõ
nhãn giả định; gửi output ba lệnh cùng xác nhận đã xem hình. Không
cần chụp lại toàn bộ nếu bạn đã mở/xem được và không có lỗi bố cục.

Trường `human_visual_confirmation` của exporter giữ `pending`:
phần mềm không tự nhận đã có người xem hình. Sau xác nhận sẽ ghi
nhận trong tài liệu, commit tiếng Anh rồi mới làm mục 4 về ca thua.

## Bản đã kiểm tra cục bộ

Run cuối **`fc4b72d5c22b4c9598934d23e503d8d3`** FINISHED:
[mở đủ tám hình](../reports/simulation/week9_sensitivity_plots/fc4b72d5c22b4c9598934d23e503d8d3/report.html),
[metadata và checksum](../reports/simulation/week9_sensitivity_plots/fc4b72d5c22b4c9598934d23e503d8d3/run_info.json).

- 8 PNG + 8 SVG; năm CSV đúng **324/36/9.023/81/72 dòng** theo
  thứ tự mô tả trên. Có đủ 36 khung đường cong và nhóm định danh
  tương ứng; HTML đủ 81 dòng tổng quan và các liên kết file hợp lệ.
- Đã đối chiếu tổng hợp với nguồn, kiểm tra checksum 27 artifact
  của bản xuất và nguồn không bị thay đổi. Các lần tinh chỉnh chữ/
  bố cục giữ nguyên cả năm CSV; lịch sử bản xuất trước vẫn giữ.
- Agent đã xem cả tám PNG cuối, kiểm tra nhãn/đơn vị/nguồn/giả
  định/số chuỗi/chú giải và chữ không bị cắt. Biên bản riêng ở
  [week9_plot_visual_review.json](../reports/simulation/week9_plot_visual_review.json),
  có hash từng PNG; chưa thay xác nhận xem hình của sinh viên.
- **9 tests mới đạt**, Ruff đạt. Toàn repo **693 passed, 2 warnings
  in 171.33s**; hai cảnh báo cũ SQLAlchemy/MLflow và cache pytest
  trong sandbox. Sau khi thêm dòng nhắc giả định vào hai hình,
  chạy lại 9 tests đạt **33,88 giây**, hai hình được xem lại và
  xác nhận sáu PNG còn lại/năm CSV không đổi từng byte.

Các tests kiểm tra giao nhóm bằng số tự đặt có đáp án độc lập,
nhóm rỗng/mẫu số chi phí 0, trạng thái phụ thuộc tiền không được
tự gộp, nguồn hỏng/thiếu khóa/sai tổng hợp/sai service bị từ chối,
và xuất hình không gọi huấn luyện/mô phỏng. Kiểm thử không tự chứng
minh lợi ích nghiệp vụ; phân tích nguyên nhân ca thua ở mục 4.

Gửi output ba lệnh và xác nhận đã mở/xem đủ hình; mục 3 chưa commit.

## Sinh viên xác nhận mục 3

Ngày 25/11/2026: run **`f238d1c7d22a4a5594b750916e954935`** FINISHED,
nguồn đúng `3e40465ccffa4361b773822d313f623e`; đủ 8 PNG/8 SVG,
324 điểm và 81 kịch bản. Cả **27 artifact khớp từng byte** bản đã
được agent kiểm tra hình. Sinh viên xác nhận đã xem được
`report.html`; không suy ra đã làm thêm toàn bộ ca kiểm tra thủ công.

9 tests mới đạt **19,10 giây**; toàn repo **693 passed, 1 warning
in 146.18s**, cảnh báo deprecation SQLAlchemy/MLflow đã biết.
Xác nhận lưu ở [biên bản riêng](../reports/simulation/week9_plot_student_confirmation.json).
Trường pending trong metadata run giữ đúng thời điểm xuất ban đầu;
không sửa artifact bất biến để cập nhật xác nhận về sau.

Mục 3 commit `53deb0e` — `Export validated sensitivity figures on
common series cohorts`. Phần tiếp theo ở [mục 4](week9_loss_analysis.md).
