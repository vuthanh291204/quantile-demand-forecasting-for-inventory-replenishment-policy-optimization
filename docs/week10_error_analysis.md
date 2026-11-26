# Tuần 10, mục 1 — Nhóm sản phẩm và giai đoạn thắng/thua

## Đối chiếu dự án trước tuần 10

Đã đọc mục tiêu sản phẩm, giả định, file tiến độ sinh viên cung cấp ở
`D:\Downloads\do_an_3_tien_do.md`, các báo cáo/nguồn tuần 6–9 và các
phần code liên quan tới chia dữ liệu, dự báo tổng, ghép mức đáp ứng,
nhật ký kho và demo. File tiến độ là tài liệu tham chiếu cho phạm vi;
không tự ghi nhận sinh viên đã gửi báo cáo hoặc nhận phản hồi giảng viên.

- Tập con cố định: 297 chuỗi FOODS, CA_3/TX_2/WI_1, 99 chuỗi/cửa hàng.
  Chọn mẫu ban đầu dùng thống kê toàn giai đoạn là hạn chế đã được ghi;
  giữ tập con để so nhất quán, không dùng nhóm mức bán EDA làm đầu vào mới.
- Train d_1–d_1605; validation d_1606–d_1773; test d_1774–d_1941.
  Một số kết quả test dự báo đã được xem trước; test tồn kho chính
  chưa hoàn tất theo kế hoạch đóng băng tuần 10.
- Đã có baseline, LightGBM ngày/tổng, simulator lost sales và ba
  chính sách. GRU ngày đã thử nhưng chưa đủ bằng chứng để thay backend
  LightGBM tổng. Không cộng phân vị ngày thành phân vị tổng.
- Demo Streamlit tối thiểu tuần 8 đã được sinh viên xác nhận; hiện
  hỗ trợ L=3, chưa có quy tắc tự chọn/dự phòng đã kiểm chứng.
- Tuần 9 có đủ lưới 81 kịch bản, batch, hình, phân rã chi phí và
  phần viết kết quả. Nguồn kỹ thuật đã có xác nhận sinh viên, giữ bất biến.
  Việc sinh viên yêu cầu bắt đầu tuần 10 cho phép tiến hành mục 1;
  không suy ra sinh viên đã duyệt từng nhận xét trong báo cáo tuần 9.

## Thứ tự thực hiện tuần 10

1. **Mục hiện tại:** phân tích theo cửa hàng, nhóm FOODS_1/2/3 và
   giai đoạn; bổ sung chẩn đoán chất lượng phân vị tổng.
2. Chia theo mức bán và mức ngắt quãng **tính từ train**; so cả
   chi phí, mức đáp ứng và tỷ lệ ghép được. Bán ít và ngắt quãng là
   hai đặc điểm khác nhau, không mặc định là ba nhóm loại trừ nhau.
   Dựa vào chẩn đoán để thử cải tiến/quy tắc dự phòng có ngân sách
   và tiêu chí đo trước trên validation, ghi thành thí nghiệm mới.
3. Viết kết luận và giới hạn theo bằng chứng. Trước test chỉ là
   kết luận validation; bổ sung kết luận cuối sau đánh giá đã đóng băng.
4. Khóa seed, mô hình, cấu hình, quy tắc lựa chọn/dự phòng và giao
   thức đánh giá; sau đó mới chạy test tồn kho chính, kiểm tra tái tạo
   và các ca lỗi sản phẩm. Không dùng kết quả test để chọn tham số
   hoặc dùng matcher hậu kiểm trên test làm quy tắc khuyến nghị trước kỳ.
5. Gắn tag Git phiên bản cuối sau khi các bước chạy/xác nhận hoàn tất.
6. Chuẩn bị bảng so sánh cuối và độ nhạy cho Mốc 3; sinh viên tự
   gửi/trình bày, chỉ ghi nhận đã báo khi có xác nhận thực tế.

Mỗi mục có code: kiểm tra cục bộ → sinh viên chạy/gửi output và xác
nhận → commit tiếng Anh → mục tiếp. Hiện chưa làm mục 2 hoặc khóa/tag/test.
Giữ ưu tiên hoàn thiện và đóng gói demo ở tuần 11.

## Giao thức mục 1

Cấu hình ở [inventory_error_analysis.toml](../configs/inventory_error_analysis.toml),
ghim batch sinh viên `3e40465ccffa4361b773822d313f623e`.
Chỉ đọc artifact đã xác thực checksum và nhãn validation đúng checksum
đầu vào của nguồn. Metadata chỉ lấy `id`, `store_id`, `dept_id` từ
snapshot nguồn; không đọc thống kê mức bán toàn kỳ làm biến phân nhóm.

- Ghép đúng là phần chính, không phân tích gộp với dung sai 0,005.
  Mỗi nhóm/kịch bản vẫn giữ đủ matched, unmatched_target,
  unmatched_service, no_demand; tiền chưa so được để null.
- Phân tích thời gian chia đường kho liên tục thành sáu đoạn 28 ngày.
  Không reset tồn/pipeline, chọn lại tham số hay chạy lại simulator.
  Tổng đoạn phải khớp toàn kỳ, cả tồn đơn vị-ngày, lượng đáp ứng,
  số lần đặt, số ngày thiếu và tiền. Cùng service cả kỳ chưa bảo đảm
  cùng service trong từng đoạn, nên đây là phân rã chi phí theo thời gian.
- Điểm dự báo chấm các phân vị tổng **chưa nhân hệ số chính sách**,
  theo từng chuỗi/kỳ tổng/cửa sổ mốc dự báo. Báo pinball, tỷ lệ
  `actual <= q` và `actual < q`, sai lệch `q - actual` trung bình,
  số chấm được và số vượt ranh giới. Tổng chỉ lấy o+1..o+h, không gồm o.
- Nhãn vượt d_1773 không chấm. Đọc parquet chỉ yêu cầu id/ngày/lịch/
  doanh số validation; hash cả file để truy vết không phải dùng nhãn
  test. Điểm trung bình đều qua chuỗi; không gộp các kỳ tổng hoặc coi
  các tổng chồng lấn là mẫu độc lập.
- Giữ mọi giả định tiền và vận hành của nguồn. Không huấn luyện,
  mô phỏng, chọn tham số/quy tắc hay đánh giá test mới trong mục này.

## Đầu ra và lệnh xác nhận

Từ gốc repo, đã kích hoạt `.venv`:

```powershell
python -m src.simulation.run_error_analysis
python -m pytest tests/test_error_analysis.py -q
python -m pytest -q
```

Lệnh đầu tạo thư mục mới
`reports/simulation/week10_error_analysis/<run_id>/`:

- `group_comparisons.csv`: 1.134 dòng, đủ 81 kịch bản × hai baseline
  × bảy nhóm (toàn tập, ba cửa hàng, ba nhóm hàng).
- `period_comparisons.csv`: 972 dòng, 81 × hai baseline × sáu giai đoạn.
- `period_pairs.parquet`: 248.076 cặp chuỗi/cửa sổ của nhóm ghép đúng.
- `forecast_per_series.parquet`: 64.152 dòng điểm, ba L × 297 chuỗi
  × bốn kỳ tổng mỗi L × ba phân vị × sáu cửa sổ.
- `forecast_summary.csv`: 1.512 dòng; hình PNG/SVG, HTML,
  protocol, snapshot code/test/cấu hình và metadata/checksum.

Các dòng điểm không phải số dự báo hay số mẫu độc lập. Một kỳ tổng
có thể xuất hiện trong hai L; không cộng các lần đó thành bằng chứng mới.

Mở `report.html` bằng trình duyệt, xem hình và các bảng cơ sở;
gửi output ba lệnh cùng xác nhận xem được báo cáo. Chưa cần huấn luyện
lại hoặc chạy lại batch 81 kịch bản. Sau khi đối chiếu output mới commit.

## Kiểm tra cục bộ, đang chờ sinh viên

Run `17248132643643738ccf7e5da0d70e4d` FINISHED, đúng số dòng ở trên.
[Báo cáo HTML](../reports/simulation/week10_error_analysis/17248132643643738ccf7e5da0d70e4d/report.html),
[nhận xét nghiệp vụ](../reports/week10_error_analysis.md).

16 tests mới đạt, Ruff đạt trên ba file code/test mới. Tests dùng
đáp án tính tay cho chi phí, dịch lượng thiếu qua ranh giới cửa sổ,
ca nhóm rỗng/no-demand/mẫu số 0, tổng tương lai đúng ngày, nhãn vượt
validation, nguồn sai mốc và đối chiếu nhật ký. Test xuất báo cáo
chặn gọi fit/simulator/matcher và kiểm tra nguồn không đổi.

Đã kiểm tra 14 checksum artifact và 10 liên kết HTML; mọi phân hoạch
cửa hàng/nhóm hàng cộng lại khớp toàn tập qua đủ 81 kịch bản. Agent đã
xem PNG: tiêu đề, nhãn, đơn vị và chú thích đọc được. Đây không thay
xác nhận chạy/xem của sinh viên. Toàn repo **724 passed, 1 warning
in 113.44s**; cảnh báo SQLAlchemy/MLflow đã có từ trước. Kiểm tra
cục bộ tắt plugin cache pytest vì thư mục cache cũ bị hạn chế quyền;
không bỏ test. Chưa commit mục 1, chưa có xác nhận chạy của sinh viên.

[Biên bản kiểm tra cục bộ và hình](../reports/simulation/week10_error_visual_review.json).

## Sinh viên xác nhận mục 1

Ngày 26/11/2026: run `9424b03964d54553a3babb626773b088` FINISHED,
đúng nguồn và các số đếm. **14 artifact khớp từng byte** bản tham
chiếu đã kiểm tra hình; metadata run chỉ khác định danh run.
Sinh viên xác nhận xem được báo cáo; không suy ra đã thử thêm các
ca thủ công khác. 16 tests đạt (3,14 giây), toàn repo **724 passed,
1 warning in 69.33s**; cảnh báo SQLAlchemy/MLflow cũ.

[Biên bản xác nhận riêng](../reports/simulation/week10_error_student_confirmation.json).
Giữ nguyên metadata các run lúc xuất. Mục 1 đủ điều kiện commit
tiếng Anh trước khi bắt đầu phân nhóm theo train ở mục 2.

Đã commit mục 1: `75c87fd`. [Mục 2 và lệnh xác nhận riêng](week10_segmentation.md).
