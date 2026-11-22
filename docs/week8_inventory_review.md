# Tuần 8, mục 4 — Kiểm tra vài sản phẩm bằng hình và nhật ký

**Mục 4 đã được sinh viên xác nhận output và đã xem cả ba hình.**
Commit mục 4 trước khi làm mục 5. Mục 3 đã xác nhận và commit `0343c1c`
(`Compare inventory costs at matched attained service levels`).
[Kế hoạch tuần 8](week8_integration.md), [mục tiêu](project_objectives.md),
[giả định](assumptions.md).

## Chọn trường hợp trước khi xem kết quả

Giữ bundle sinh viên mục 1, ngày cuối d_1633, chạy d_1634–d_1661
(20/07–16/08/2015). Cấu hình W=56, k=1, cover=7, q tổng 0,95, scale=1,
L=3 như mục 2. Không huấn luyện mô hình hoặc chọn lại tham số.

Ba chuỗi lấy từ trung bình nhu cầu trong **56 ngày train cuối**, kết
thúc d_1605: thấp nhất tại WI_1, hạng giữa tại TX_2, cao nhất tại CA_3.
Sắp theo trung bình rồi id để phá hòa; hạng giữa lấy `(n-1)//2`. Không
dùng nhãn mức bán từ EDA toàn kỳ, giá trị validation/test hoặc kết quả
chi phí để chọn ví dụ. Mẫu này để chẩn đoán, không đại diện 297 chuỗi.

Tồn cuối ngày t và hàng đang về là **giả định**, không có trong M5:

```text
on_hand = ceil(mean_train56 * (L+7) + 2 * std_L_train56)
pending_quantity = ceil(mean_train56 * L), đến t+2; bỏ nếu lượng bằng 0
```

Độ lệch chuẩn lấy từ tổng L ngày chồng lấn, ddof=1. Hai hệ số 7 và 2
tự chọn theo quy tắc khởi tạo tuần 6. Đây là trạng thái giả định tại t,
không phải tồn thật hoặc kết quả một kho đã chạy từ đầu validation.
Giữ giá tại d_1605, lưu kho 20%/năm, 365 ngày/năm, phí đặt 0. L vẫn
là giả định; ba cách dùng cùng nhu cầu/trạng thái đầu/giá/L trong mỗi
chuỗi. Mức đáp ứng thực tế có thể khác, không so như cùng service.

## File để xem và đối chiếu

Code ở [inventory_review.py](../src/simulation/inventory_review.py) và
[run_inventory_review.py](../src/simulation/run_inventory_review.py),
cấu hình [inventory_review.toml](../configs/inventory_review.toml).

Run tham chiếu **`79d264eeb15c4775ad01583e1a901d45`**:

- [Báo cáo HTML và các quyết định tính tay](../reports/simulation/week8_inventory_review/79d264eeb15c4775ad01583e1a901d45/report.html).
- [Hình chuỗi thấp](../reports/simulation/week8_inventory_review/79d264eeb15c4775ad01583e1a901d45/low.png),
  [hình chuỗi giữa](../reports/simulation/week8_inventory_review/79d264eeb15c4775ad01583e1a901d45/middle.png),
  [hình chuỗi cao](../reports/simulation/week8_inventory_review/79d264eeb15c4775ad01583e1a901d45/high.png).
- [Biên bản xem hình cục bộ](../reports/simulation/week8_inventory_review/visual_review.json).

Mỗi hình có ba cột tương ứng ba chính sách; ba hàng là tồn/hàng đang
về, đáp ứng/bán mất, nhận/đặt theo ngày. Các cột dùng chung trục tung
trong từng hàng để so được lượng; không đổi tỷ lệ riêng để làm một
cách có vẻ ít tồn hơn. Màu xanh: tồn/đáp ứng/nhận; nét đứt hoặc cột
xám: hàng đang về/đặt; cam: bán mất. Quyết định tại t ở CSV, hình nhật
ký bắt đầu t+1; đơn t được nhận theo đúng t+L, không đặt lại lần hai.

Thư mục kết quả chứa 252 dòng `daily.csv`, 261 dòng `decisions.csv`,
252 dòng `ledger_checks.csv` và 9 dòng `focus_decisions.csv` (quyết định
đặt dương đầu tiên của từng cách, hoặc quyết định đầu nếu không đặt).
`summary.json` giữ đủ chín cặp chuỗi–chính sách; `run_info.json` và
`snapshot/` lưu nguồn, đầu vào và code/cấu hình liên quan.

## Những gì quan sát được

**Chuỗi thấp `FOODS_1_105_WI_1_evaluation`:** trung bình train gần đây
bằng 0, tồn đầu 0, không có pipeline. Trong 28 ngày mô phỏng cũng không
có nhu cầu. Cố định/lịch sử đặt 1 và giữ 1; phân vị đặt 5 và giữ 5.
Với hai cách đầu, mức bù tối thiểu 1 khiến vẫn đặt khi vị thế chạm 0.
Nhánh phân vị dự báo tổng dương nên tạo ngưỡng cao hơn. Các đơn này
tạo tồn không bán được trong kỳ; không được ghi fill rate 100%.

**Chuỗi giữa `FOODS_3_493_TX_2_evaluation`:** trung bình train 0,714286
đơn vị/ngày, tồn đầu 10 và 3 đang về d_1635. Không có nhu cầu trong
28 ngày đang xem. Hàng về làm tồn tăng 10→13 rồi giữ nguyên; cả ba
không đặt thêm. Giữ trạng thái `no_demand`, fill rate/target_met null.
Không suy ra sản phẩm đã ngừng kinh doanh hoặc nhu cầu thật bằng 0;
chỉ biết doanh số quan sát và giả định doanh số đại diện nhu cầu.

**Chuỗi cao `FOODS_3_090_CA_3_evaluation`:** trung bình train 65,75,
tồn đầu 1.086, 198 đang về d_1635. Nhu cầu mô phỏng 3.155 đơn vị.
Cố định đáp ứng 3.128, bán mất 27; lịch sử và phân vị đáp ứng đủ.
Tồn trung bình lần lượt 406,357 / 660,714 / 1.077 đơn vị. Hình thể
hiện nhánh phân vị có đợt nhận lớn và giữ đệm cao; đây là đánh đổi
trong trường hợp này, không chứng minh phương pháp tốt nhất chung.

## Một quyết định phân vị tính bằng tay

Chuỗi cao, cuối **d_1638**, tồn 586, hàng đang về 0:

```text
IP = 586 + 0 = 586
q95 tổng 3 ngày = 1154,055624 -> s = ceil(...) = 1155
q95 tổng 10 ngày = 2454,255520 -> S = max(s+1, ceil(...)) = 2455
IP <= s -> đặt S-IP = 2455-586 = 1869
Ngày về = 1638+3 = d_1641
```

Số hiển thị ở trên đã làm tròn để đọc; code dùng số chưa làm tròn.
Đối chiếu `focus_decisions.csv`, `decisions.csv` và cột nhận hàng ở
d_1641. Không cộng q95 từng ngày để tạo hai phân vị tổng này.

Kiểm tra độc lập đã dựng lại toàn bộ nhận hàng/tồn/pipeline và mọi
lượng đặt từ các sự kiện; kiểm tra riêng công thức ngưỡng phân vị và
ngày về. 252 dòng đều đạt; hình đã xem bằng mắt và lưu hash vào biên
bản riêng. Cờ `visual_review` trong run_info vẫn là trạng thái lúc xuất
file: phần mềm không tự nhận là đã có người xem hình. Bảo toàn số học
đúng chưa có nghĩa lượng đặt đã tối ưu hoặc hợp lý về nghiệp vụ.

17 tests mới và Ruff đạt; toàn repo **613 passed, 2 warnings in 83.39s**.
Hai cảnh báo cũ MLflow/cache pytest; lần xuất cuối không có cảnh báo
concat mới. Chỉ chỉnh cách trình bày hình và ghép bảng sau lần test
toàn repo, đã chạy lại xuất và xem cả ba hình cuối.

## Lệnh sinh viên chạy

Trong `.venv`, tại thư mục gốc:

```powershell
python -m src.simulation.run_inventory_review
python -m pytest tests/test_inventory_review.py -q
python -m pytest -q
```

Lệnh đầu in thư mục mới. Mở **`report.html` bằng trình duyệt**, giữ
các PNG cạnh file HTML. Cần thấy đúng ba chuỗi trên, 252 dòng kiểm tra
đạt và 9 quyết định để tính tay. Hai chuỗi đầu phải hiện `no_demand`;
chuỗi cao lần lượt 3.128/3.155, 3.155/3.155 và 3.155/3.155.

Gửi output ba lệnh và xác nhận đã xem cả ba hình, đặc biệt đơn 1/1/5
của chuỗi thấp, tồn 10→13 của chuỗi giữa và đơn 1.869 về d_1641 của
chuỗi cao. Sau xác nhận mới commit mục 4 rồi sang bảng tổng hợp mục 5.

## Xác nhận mục 4

Run sinh viên `05f34781b07d4c55af54359505f9cc0d`: tất cả CSV/JSON/HTML,
ba PNG và snapshot khớp từng byte tham chiếu; metadata chỉ khác run_id.
17 tests mới đạt (3,48 giây), toàn repo 613 passed (79,53 giây), một
cảnh báo MLflow đã biết. Sinh viên xác nhận đã xem các hình; không cần
gửi lại ảnh vì ba PNG khớp đúng ảnh đã được kiểm tra cục bộ.
[Biên bản xác nhận](../reports/simulation/week8_inventory_review/student_confirmation.json).
