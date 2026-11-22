# Tuần 8, mục 2 — Ghép quyết định đặt hàng và mô phỏng

**Mục 2 đã được sinh viên xác nhận; commit trước khi làm mục 3.**
Mục 1 đã xác nhận và commit `3c4735d`
(`Export verified forecast bundles for the inventory demo`).
[Kế hoạch tuần 8](week8_integration.md), [bàn giao](week8_handoff.md),
[giả định](assumptions.md).

## Đầu vào và thời điểm

Người dùng nhập tồn **cuối ngày t**, sau nhận hàng và bán hàng ngày t;
không chạy lại nhu cầu ngày đó. Hàng đang về gồm ngày đến >t và số
lượng nguyên không âm. Các dòng cùng ngày được cộng lại; đơn có ngày
đến ≤t, lượng âm/lẻ hoặc tồn không nguyên bị từ chối.

Vị thế trước đặt = tồn hiện có + tổng hàng đang về. Quyết định tạo
đơn tại cuối t, về đầu t+L nếu lượng đặt >0. Hàm trả lượng nguyên
không âm, ngày về hoặc null nếu không đặt, r/s/S/Q tương ứng, mốc học/
khoảng lịch sử, phân vị tổng đã dùng và giải thích bằng tiếng Việt.

Code ở [planning.py](../src/simulation/planning.py):

- `InventoryPlanner(...)` giữ bản sao lịch sử tới t, nhận gói dự báo
  đã nạp ở mục 1 và cấu hình công bố trước.
- `planner.recommend(...)` quyết định một lần từ tồn/hàng đang về.
  Không có tham số nhu cầu tương lai. Trường `observed_demand` phục
  vụ cập nhật sau t, phải kết thúc đúng ngày quyết định đang xét.
- `simulate_plan(...)` đưa đơn tại t vào pipeline một lần, chạy
  simulator gốc từ t+1; trả nhật ký, các quyết định và mức đáp ứng.

Sau mỗi ngày, nhánh lịch sử chỉ nhận nhu cầu đã quan sát tới hết ngày
đó từ simulator. Giữ giả định quan sát đủ nhu cầu kể cả khi bán mất.
Ngày 25/12: nhu cầu mô phỏng bằng 0, không đặt mới, vẫn nhận hàng và
đếm ngày lịch. Không đặt lại tồn/pipeline khi mô hình tổng đổi cutoff.

## Ba cách được ghép

1. **Cố định:** tính r và Q từ train tại d_1605, giữ nguyên suốt kỳ.
   Dùng cùng công thức r như thống kê lịch sử; Q bằng khoảng bù
   `max(1, ceil(mean_daily * cover))`. Vị thế ≤r thì đặt đúng một Q.
2. **Lịch sử:** cập nhật W ngày lịch kết thúc tại mỗi ngày ra quyết
   định. `s=ceil(mean_L + k*std_L)`, `S=s+max(1,ceil(mean_daily*cover))`.
   Vị thế ≤s thì đặt S trừ vị thế; độ lệch chuẩn mẫu dùng ddof=1.
3. **Phân vị tổng LightGBM:** dùng đúng dự báo phát hành tại mỗi ngày,
   `s=ceil(q_L*scale)`, `S=max(s+1,ceil(q_(L+cover)*scale))`.
   Giữ cutoff, cờ sắp phân vị, horizon crossing và minimum-gap để giải
   thích. Không cộng phân vị ngày, không dùng GRU ngày làm backend tổng.

Các công thức dùng lại tuần 6. Cấu hình minh họa ở
[inventory_planning.toml](../configs/inventory_planning.toml), không đọc
bảng chính sách rẻ nhất chọn bằng toàn bộ validation. Chưa chọn tự
động chính sách hoặc hiệu chỉnh tham số từ kết quả mô phỏng mới.

## Kịch bản chạy mặc định — các số đầu vào là giả định

- Chuỗi `FOODS_2_148_WI_1_evaluation`, cuối d_1633.
- Tồn hiện có **5 đơn vị**; **4 đơn vị** đang về d_1635. M5 không có
  số tồn/pipeline thật; hai lượng này tự đặt để kiểm tra luồng.
- L=3; W=56; k=1; cover=7; phân vị tổng 0,95; scale=1.
- Mô phỏng 28 ngày d_1634–d_1661; mục tiêu lượng đáp ứng 95%.
- Giá bán M5 tại d_1605 **2,68 USD/đơn vị** làm giá trị hàng đại diện,
  giữ cố định như quy ước validation tuần 6. Lưu kho 20%/năm, 365
  ngày/năm, phí đặt 0 là giả định; chưa phải tổng chi phí kinh doanh.

Ba cách giữ cùng nhu cầu, tồn, pipeline, L và định giá. Có mục tiêu
95% không bảo đảm đạt; kết quả trả `target_met`, `below_target` hoặc
`no_demand`. Không có nhu cầu thì mức đáp ứng/trạng thái đạt là null.
Một cấu hình không đạt chưa có nghĩa mọi cấu hình đều không khả thi.

Hàm mô phỏng từ chối ngày cuối vượt validation. Chưa đánh giá test
tồn kho, chưa huấn luyện trong lệnh hoặc trong lời gọi đặt hàng.

## Phạm vi chi phí và phí đặt đầu tiên

`evaluate_inventory` giữ nguyên: nhật ký/chỉ số/`total_cost` tính cho
t+1..ngày cuối; phí đặt đếm các đơn phát sinh trong đoạn đó. Đơn tại t
đã có trong pipeline đầu mô phỏng, nên phí của nó được ghi riêng:

- `initial_decision_ordering_cost`: phí nếu có đơn mới tại t.
- `decision_and_future_total_cost`: `total_cost` + phí trên; dùng khi
  trình bày chi phí của cả quyết định ban đầu và phần mô phỏng sau nó.
- `order_count_including_decision`, `ordered_units_including_decision`:
  tính cả đơn tại t; `n_orders`, `total_ordered` giữ phạm vi nhật ký cũ.

Không tính thêm lưu kho ngày t hoặc phí cho hàng người dùng nhập đã
đặt trước đó. Với phí đặt 0 của thiết lập cơ sở, hai tổng chi phí bằng
nhau. Có kiểm thử phí dương để tránh bỏ sót/đếm đôi quyết định đầu tiên.

## Chạy và đối chiếu

Từ thư mục gốc trong `.venv`:

```powershell
python -m src.simulation.run_planning
python -m pytest tests/test_inventory_planning.py -q
python -m pytest -q
```

Lệnh chạy tạo thư mục mới `reports/simulation/week8_planning/<run_id>/`:

- `daily.csv`: 84 dòng = ba cách × 28 ngày, nhận/bán/thiếu/tồn/đặt/phí.
- `decisions.csv`: 87 dòng = ba cách × (quyết định ban đầu + 28 ngày).
- `summary.json`: ba bản tổng hợp, mức đáp ứng/trạng thái và chi phí.
- `run_info.json`: đầu vào, giả định, nguồn/checksum, pipeline cuối.
- `snapshot/`: cấu hình thực dùng, manifest dự báo và code liên quan.

Tham chiếu `76d2f5f528064bd68554ec2eefc5993e`; nguồn bundle sinh viên
được ghim rõ, không tìm run mới nhất. Mỗi lần chạy có mã khác, ba file
CSV/JSON kết quả phải giống tham chiếu khi cùng đầu vào.

Kết quả cần thấy: đơn ban đầu cố định/lịch sử/phân vị là **0/0/15**;
đơn phân vị tới d_1636. Cả ba có nhu cầu 21, đáp ứng 21, fill rate 100%.
Chi phí lần lượt **0,318663013699 / 0,284887671233 / 0,599145205479 USD**.
Đây là một kịch bản minh họa, không phải kết luận tổng thể về ba cách.

Kiểm tra độc lập cục bộ đã đối chiếu đủ 84 dòng nhật ký, 87 quyết định,
nhận hàng/pipeline, ngưỡng lịch sử và phân vị, chi phí và snapshot hash.
Các tests có ca tính tay, ngày đóng cửa, pipeline trùng ngày, đổi nhu
cầu tương lai không đổi quyết định trước đó, no-demand và thiếu dữ liệu.

Gửi output ba lệnh để đối chiếu. Chờ xác nhận rồi commit mục 2;
việc ghép mức đáp ứng thực tế và tổng hợp nhiều chuỗi thuộc mục 3–5.

## Xác nhận mục 2

Run sinh viên `1cd78628bb794db5988970ed41351af3`: ba file kết quả và
toàn bộ snapshot giống từng byte tham chiếu; metadata chỉ khác run_id.
33 tests mới đạt (4,73 giây), toàn repo 571 passed (55,72 giây), một
cảnh báo deprecation MLflow đã biết. Mục 2 được xác nhận.
