# Tuần 8, mục 5 — Bảng so sánh tổng hợp

**Mục 5 đã được sinh viên xác nhận; commit trước khi làm Streamlit.**
Mục 4 đã xác nhận output và hình, commit `c66f0c6`
(`Review inventory decisions with train-selected diagnostic cases`).
Xem [kế hoạch tuần 8](week8_integration.md), [mục tiêu](project_objectives.md)
và [giả định](assumptions.md).

## Đầu ra của mục này

Gom kết quả đã xác nhận thành báo cáo HTML và các CSV để đưa vào báo
cáo đồ án/demo. Không chạy thêm mô hình, mô phỏng, chọn tham số hoặc
đọc nhãn test. Nguồn ghim trong
[inventory_comparison.toml](../configs/inventory_comparison.toml):

- Ghép mức đáp ứng, run sinh viên mục 3: `e096f815d616436290d860909d7f536f`.
- Kiểm tra ba sản phẩm, run sinh viên mục 4: `05f34781b07d4c55af54359505f9cc0d`.

Exporter kiểm tra checksum artifact/snapshot, trạng thái nguồn, biên
bản sinh viên đã xem hình; tính lại tổng hợp từ bảng cấu hình được
ghép và đối chiếu JSON nguồn. Đây là tổng hợp nguồn đã có, không phải
một thí nghiệm mô hình mới hoặc một đánh giá độc lập.

Code ở [comparison_report.py](../src/simulation/comparison_report.py) và
[run_comparison_report.py](../src/simulation/run_comparison_report.py).

## Đọc ba phần so sánh

1. **Phần chính:** 264 chuỗi có đúng cùng mức đáp ứng thực tế giữa ba
   cách trong từng chuỗi. Trung bình đều theo chuỗi 97,783363%; gộp
   theo lượng 98,999898%, cùng giá trị ở cả ba cách. Chi phí trung
   bình USD/chuỗi/168 ngày: cố định 3,363218, lịch sử 3,498021, phân
   vị 3,689457. Các số này giữ nguyên kết quả mục 3.
2. **Dung sai 0,5 điểm phần trăm:** 269 chuỗi ghép được. Đây là mức
   đáp ứng gần nhau, không hoàn toàn bằng nhau; nhóm khác phần chính.
3. **Dung sai trên đúng nhóm 264 chuỗi của phần chính:** giữ cùng tập
   chuỗi để tránh đổi thành phần nhóm. Tuy nhiên mức đáp ứng được
   phép đổi trong dung sai, nên giảm chi phí ở đây cũng không được
   gọi là cải thiện mô hình hoặc so sánh ở cùng service tuyệt đối.

Trung bình đều: mỗi chuỗi có trọng số ngang nhau. Gộp theo lượng là
tổng đáp ứng chia tổng nhu cầu, nên chuỗi bán nhiều ảnh hưởng lớn hơn.
Giữ cả hai để tránh đánh tráo cách tổng hợp. Phân vị cao hơn lịch sử
5,47% theo tổng chi phí của nhóm ghép đúng, chưa cho ưu thế tổng thể
theo lưới/quy tắc đã công bố. Không kết luận mọi chuỗi đều kém hơn.

Bảng chỉ có ba cách: cố định/lịch sử không dùng mô hình dự báo;
phân vị dùng LightGBM tổng. GRU chưa có phân vị tổng nên không có
dòng chi phí GRU. Không cộng phân vị ngày hoặc nhân bản baseline thành
các cặp mô hình giả để làm bảng đầy hơn.

## Trường hợp không so được và giới hạn

Độ bao phủ giữ đủ 297 chuỗi cho mỗi dung sai. Phần chính: ghép được
264, chưa đủ cách đạt mục tiêu 21, chưa có cùng service trong lưới 6,
không nhu cầu 6. Phần dung sai: 269/21/1/6. Không có nhu cầu thì fill
rate không xác định; chưa ghép được thì chi phí so sánh để trống,
không gán 0. Có bảng rộng từng chuỗi để tìm những trường hợp này.

Giữ giả định tuần 6: L=3, lưu kho 20%/năm, 365 ngày/năm, giá bán M5
tại d_1605 đại diện giá trị hàng, phí đặt 0 nên chi phí chỉ gồm lưu
kho. Trạng thái đầu và pipeline theo calibration tuần 6. Ba ví dụ
28 ngày ở mục 4 có trạng thái đầu khác, được liên kết để xem riêng,
không gộp vào bảng 168 ngày.

Kết quả là đối chiếu hậu kiểm validation đã dùng phát triển. Không
đưa cấu hình biết trước cả kỳ này vào `planner.recommend`, chưa coi
là quy tắc khuyến nghị đã được kiểm chứng. Demo Streamlit tối thiểu
thuộc mục 6, Mốc 2 sản phẩm chưa hoàn tất chỉ bằng bảng tổng hợp này.

## Lệnh chạy và số dòng mong đợi

Tại thư mục gốc trong `.venv`:

```powershell
python -m src.simulation.run_comparison_report
python -m pytest tests/test_comparison_report.py -q
python -m pytest -q
```

Mỗi lần tạo thư mục mới `reports/simulation/week8_comparison/<run_id>/`:

- `comparison_costs.csv`: **9 dòng** = ba cách × ba phần so sánh.
- `coverage.csv`: **8 dòng** = bốn trạng thái × hai dung sai.
- `paired_costs.csv`: **6 dòng** = hai baseline × ba phần so sánh.
- `series_comparison.csv`: **594 dòng** = 297 chuỗi × hai dung sai.
- `report.html`: các bảng và giải thích tiếng Việt, liên kết CSV và
  báo cáo ba ví dụ đã xác nhận. Mở bằng trình duyệt.
- `run_info.json`, `snapshot/`: nguồn/checksum, giả định, code/cấu hình.

Run tham chiếu **`4b355c9d6efa445e98e8366bfd30aefb`**,
[báo cáo HTML](../reports/simulation/week8_comparison/4b355c9d6efa445e98e8366bfd30aefb/report.html).
CSV giữ số chưa làm tròn; HTML chỉ định dạng số để đọc. Chạy lại cùng
nguồn phải giữ bảng số; mỗi lần có run_id mới, không ghi đè lịch sử.

Đã kiểm tra bốn bảng HTML có số dòng/cột đúng, các liên kết CSV/nguồn
tồn tại; tính lại số liệu khớp nguồn, giữ đủ 297 chuỗi và không biến
chi phí thiếu thành 0. 15 tests mới, Ruff đạt; toàn repo **628 passed,
2 warnings in 96.98s**, hai cảnh báo cũ MLflow/cache pytest.

Gửi output ba lệnh để đối chiếu trước commit mục 5; sau đó mới làm
Streamlit. Không cần gửi ảnh lại cho mục 4 đã được xác nhận.

## Xác nhận mục 5

Run sinh viên `daceb4362aa04535ac455b88df36a966`: bốn CSV, HTML và
snapshot giống từng byte tham chiếu; metadata chỉ khác run_id.
15 tests mới đạt (4,25 giây), toàn repo 628 passed (79,41 giây), một
cảnh báo deprecation MLflow đã biết. Sinh viên yêu cầu tiếp tục mục 6.
