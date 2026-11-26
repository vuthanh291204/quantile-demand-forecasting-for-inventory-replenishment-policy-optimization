# Tuần 10, mục 2 — Phân nhóm theo mức bán và ngày bán 0 từ train

## Đầu vào đã chốt

Mục 1 được sinh viên xác nhận run `9424b03964d54553a3babb626773b088`,
xem được báo cáo, 16 tests mới/toàn repo 724 tests đạt. Đã đối chiếu
14 artifact giống từng byte bản tham chiếu rồi commit **`75c87fd` —
`Analyze validated inventory errors by product group and period`**.

Mục 2 đọc [mục tiêu](project_objectives.md), [giả định](assumptions.md)
và [kế hoạch tuần 10](week10_error_analysis.md) trước triển khai.
Chỉ dùng train để tạo nhóm, sau đó tổng hợp kết quả validation đã lưu.
Chưa thực hiện cải tiến mô hình/quy tắc, đánh giá test hoặc gắn tag.

## Quy tắc mô tả, khai báo trước lần chạy

Cấu hình [inventory_segmentation.toml](../configs/inventory_segmentation.toml)
ghim batch tuần 9 `3e40465ccffa4361b773822d313f623e` và run mục 1
của sinh viên `9424b03964d54553a3babb626773b088`.

- Train d_1–d_1605. Bắt đầu tính từ lần bán dương đầu tiên của mỗi
  chuỗi trong train. Loại ngày 25/12 giả định đóng cửa khỏi cả mẫu
  số trung bình và tỷ lệ ngày 0; giữ ngày mở cửa có doanh số 0.
- **Mức bán:** sắp 297 chuỗi theo số bán trung bình train rồi id,
  chia ba phần low/middle/high, mỗi phần 99 chuỗi. Đây là thứ hạng
  tương đối trong tập con, không phải ngưỡng nghiệp vụ chuẩn ngành.
  Giá trị bằng nhau tại ranh giới có thể khác nhóm do phá hòa theo id.
- **Nhiều ngày bán 0:** tỷ lệ ngày 0 >= 0,50; phần còn lại < 0,50.
  Ngưỡng **tự chọn để mô tả**, không phải chuẩn phân loại ngắt quãng
  hoặc giá trị được tối ưu bằng chi phí validation. M5 không phân
  biệt không có nhu cầu với thiếu hàng thật dẫn tới bán 0.
- Phân tích hai đặc điểm riêng và kết hợp thành sáu ô. Một sản phẩm
  có thể bán nhiều nhưng nhiều ngày 0 nếu mỗi ngày có bán lại bán
  lượng lớn. Không biến “ít/nhiều/ngắt quãng” thành ba nhóm loại trừ nhau.
- Chỉ yêu cầu đọc các cột id/ngày/ngày lịch/doanh số train từ parquet.
  Không dùng `volume_group`, `mean_live` hoặc thống kê EDA toàn kỳ.
  Hash cả file để truy vết không phải dùng nhãn validation/test để chia nhóm.

## So sánh và kiểm tra

Tái dùng nhóm ghép đúng, cấu hình và chi phí của batch đã xác nhận.
Không huấn luyện, chạy simulator, mở lưới hoặc chọn lại chính sách.
Mỗi nhóm giữ cả matched, unmatched_target, unmatched_service, no_demand.

- Tổng 297 chuỗi vẫn giữ trong coverage. So chi phí chỉ trên các
  chuỗi có đúng cùng lượng đáp ứng cả 168 ngày giữa ba cách.
  Báo số chuỗi rẻ/hòa/đắt hơn, hai thành phần tiền, tổng tiền,
  chênh trung bình theo chuỗi và mức đáp ứng trung bình đều.
- Tỷ lệ chênh là `(tổng phân vị − tổng baseline) / tổng baseline`,
  không là trung bình các tỷ lệ SKU. Mẫu số tiền 0 thì tỷ lệ null.
- Giữ đủ mọi ô rỗng: số chuỗi bằng 0, tiền và tỷ lệ so sánh null.
  Các nhóm chưa ghép được cũng có tiền so sánh null, không gán 0.
- Mỗi phân hoạch riêng phải cộng lại khớp toàn tập về số chuỗi,
  trạng thái, số thắng/hòa/thua và các thành phần chi phí ở đủ 81 ô.
  Không cộng tiền ba phân hoạch hoặc 81 kịch bản thành một hóa đơn.
- Dự báo dùng điểm từng chuỗi của mục 1, ghép với nhóm train mới.
  Giữ kỳ tổng/phân vị/cửa sổ/L riêng; trung bình đều qua chuỗi có
  điểm xác định, báo đầy đủ n_scored/n_unscored. Không lấy nhãn mới
  ngoài validation hoặc sửa điểm nguồn. Nhóm rỗng vẫn null.

Nhóm ghép có thể đổi giữa kịch bản; bảng đủ 81 ô chưa phải so tác
động riêng của tham số trên cùng nhóm. Chưa có kiểm định độ chắc
chắn hoặc quy tắc tự chọn trước kỳ. Mẫu ban đầu 297 chuỗi được
chọn bằng thống kê toàn kỳ vẫn là hạn chế cũ của dự án.

## Lệnh xác nhận mục 2

Từ gốc repo, `.venv` đã kích hoạt:

```powershell
python -m src.simulation.run_segmentation
python -m pytest tests/test_segmentation.py -q
python -m pytest -q
```

Không cần chạy lại batch độ nhạy, mục 1, huấn luyện hoặc mở MLflow.
Lệnh đầu chỉ đọc nguồn ghim và tạo thư mục run mới, giữ nguyên lịch sử.
Kỳ vọng FINISHED:

- 297 chuỗi, 81 kịch bản, low/middle/high mỗi nhóm 99.
- fewer_zero_days 154 chuỗi; many_zero_days 143 chuỗi.
- `segment_profile.csv`: 11 dòng = ba mức bán + hai nhóm ngày 0
  + sáu ô kết hợp; có một ô rỗng low|fewer_zero_days.
- `segment_comparisons.csv`: 1.944 dòng = 81 × hai baseline ×
  12 nhóm kể cả toàn tập và ô rỗng.
- `forecast_segments.csv`: 2.592 dòng, các L/kỳ tổng/phân vị/cửa
  sổ/nhóm được giữ riêng; `training_segments.csv`: 297 dòng.
- PNG/SVG, `report.html`, protocol, snapshot và checksum.

Mở `report.html` theo đường dẫn chương trình in ra, xem hình và
các bảng. Gửi output ba lệnh cùng xác nhận xem được báo cáo; sau
đối chiếu mới commit tiếng Anh và làm bước tiếp theo.

## Kết quả cục bộ, chờ sinh viên xác nhận

Run **`94fc4902f68846639ae6daf34c1573bb`** FINISHED, đúng số đếm.
[HTML](../reports/simulation/week10_segmentation/94fc4902f68846639ae6daf34c1573bb/report.html),
[nhận xét và giới hạn](../reports/week10_segmentation.md).

14 tests mới đạt (3,69 giây); Ruff đạt cho ba file code/test mới.
Các tests có đáp án tính tay cho trung bình/tỷ lệ 0, ngày bắt đầu
bán, đóng cửa, giá trị bằng ngưỡng, phá hòa ổn định; thay nhãn sau
train và thêm chuỗi chỉ xuất hiện sau train không đổi nhóm. Có ca
đầu vào sai, ô rỗng/no-demand, nhãn vượt ranh giới, nguồn hỏng và
exporter không gọi fit/simulator/matcher.

Đã kiểm tra 15 checksum artifact, chín liên kết HTML; số đếm và
chi phí từng phân hoạch khớp toàn tập qua 81 kịch bản. Số nhãn dự
báo cũng cộng lại khớp theo mọi L/kỳ tổng/phân vị/cửa sổ. Agent đã
xem PNG: nhãn, tiêu đề, đơn vị, số mẫu và chú thích đọc được.
Chưa thay xác nhận chạy/xem của sinh viên; chưa commit mục 2.

Toàn repo **738 passed, 1 warning in 95.87s**. Cảnh báo
SQLAlchemy/MLflow cũ; kiểm tra cục bộ dùng `-p no:cacheprovider`
vì cache cũ bị hạn chế quyền trong sandbox, không bỏ test.
[Biên bản kiểm tra cục bộ](../reports/simulation/week10_segmentation_visual_review.json).

Sau xác nhận và commit, thí nghiệm cải tiến/quy tắc dự phòng trên
validation cần có giao thức và tiêu chí đo riêng trước chạy; bảng
phân nhóm hiện tại chưa được đưa vào planner như năng lực khuyến nghị.

## Sinh viên xác nhận mục 2

Ngày 26/11/2026: run `c6fe9dc5f5ce4027941dc667966521a3` FINISHED,
đúng nguồn và số đếm; **15 artifact khớp từng byte** bản tham chiếu
đã kiểm tra hình. Sinh viên xác nhận xem được báo cáo; không suy ra
đã làm thêm các kiểm tra thủ công khác. 14 tests đạt (3,20 giây),
toàn repo **738 passed, 1 warning in 62.91s**; cảnh báo MLflow cũ.

[Biên bản xác nhận riêng](../reports/simulation/week10_segmentation_student_confirmation.json).
Giữ nguyên metadata các run lúc xuất. Chốt mục 2 để commit tiếng
Anh trước khi bắt đầu giao thức thí nghiệm cải tiến validation.

Mục 2 đã commit `263f2de`. Bước tiếp có
[giao thức riêng](week10_policy_selection.md) và
[lệnh chạy/kết quả trial 1](week10_policy_selection_results.md).
