# Tuần 9 — Phân tích độ nhạy

**Bắt đầu ngày 25/11/2026. Mục 1 đã được sinh viên xác nhận và
commit `c804ce4`; mục 2 đã được sinh viên xác nhận output/artifact,
commit `16cb2e5`. Mục 3 đã được sinh viên xác nhận output và xem
được report.html, commit `53deb0e`. Mục 4 đã được sinh viên xác
nhận output/báo cáo và commit `7d78fa3`. Mục 5 đã viết, đối chiếu
cục bộ; chờ sinh viên đọc/góp ý nội dung tổng hợp.**

Đọc [mục tiêu sản phẩm](project_objectives.md),
[giả định](assumptions.md) và [báo cáo Mốc 2](../reports/week8_milestone2.md).
Tuần này kiểm tra hệ thống phù hợp trong điều kiện giả định nào để
làm căn cứ thiết kế cảnh báo/giới hạn sử dụng. Kết quả vẫn thuộc
validation dùng phát triển, chưa phải test độc lập hay tiền tiết kiệm
đã đạt trong kho thật.

## Hiện trạng đã đối chiếu

- Dữ liệu đã xử lý có 576.477 dòng, 297 chuỗi FOODS tại CA_3, TX_2,
  WI_1; mỗi chuỗi đủ d_1–d_1941, không trùng khóa id/ngày. Danh sách
  khớp `configs/subset_ids.csv`. Hai notebook khám phá đã có output.
- Train kết thúc d_1605; validation d_1606–d_1773 dài 168 ngày. Giữ
  tập con và giới hạn chọn mẫu từ toàn giai đoạn đã công bố.
- Đã có ba chính sách, mô phỏng lost sales theo ngày, chi phí, hiệu
  chỉnh validation, ghép mức đáp ứng và demo Streamlit đã xác nhận.
- So sánh chính tuần 8: 264 chuỗi ghép đúng cùng mức đáp ứng, phân vị
  đắt hơn lịch sử khoảng 5,47%. Đây là mốc cần tái tạo, chưa là kết
  luận độ nhạy. Giữ nguyên báo cáo và artifact cũ.
- GRU đã thử ở tuần 7, còn thiếu dự báo phân vị tổng và đánh giá kho
  tương ứng. Giữ LightGBM tổng làm backend hiện tại; việc đổi mô hình
  không nằm trong lưới giả định vận hành của mục 1 này.
- Tại đầu tuần 9, cache chỉ có các kỳ tổng 3/4/6/10 cho L=3 với
  số ngày bù 1/3/7. Mục 2 đã bổ sung bộ kỳ phù hợp L=7/14; demo
  hiện tại vẫn chỉ hỗ trợ L=3 theo phạm vi đã xác nhận.
- Báo cáo Mốc 2 đã chuẩn bị, chưa có thông tin sinh viên đã gửi/trình
  bày hay phản hồi giảng viên. Việc bắt đầu tuần 9 không thay trạng
  thái giao tiếp đó.

## Năm đầu mục và điểm dừng

1. **Chọn lưới tham số:** cấu hình riêng, lý do/giới hạn và kiểm tra
   tương thích trước khi chạy; sinh viên đã xác nhận output.
2. **Chạy hàng loạt và lưu:** viết runner, chuẩn bị dự báo tổng còn
   thiếu, mô phỏng/chấm/ghép validation, kiểm tra tái tạo cơ sở và
   ghi MLflow/nguồn/checksum trong thư mục run mới; triển khai ở
   [mục 2](week9_batch.md), sau commit mục 1 `c804ce4`.
3. **Vẽ chi phí theo tham số:** trình bày cùng mức đáp ứng thực tế,
   nhóm chuỗi so được và số trường hợp thất bại; không trộn các nhóm
   khác nhau thành hiệu ứng riêng của một tham số. Xem
   [giao thức và lệnh mục 3](week9_plots.md).
4. **Phân tích trường hợp phân vị thua:** dùng kết quả đã lưu và
   nhật ký để kiểm tra tồn, số đơn, lượng thiếu, độ thưa, phân vị;
   phân biệt quan sát được với giả thuyết nguyên nhân. Rút ra điều
   kiện cần cảnh báo, chưa gọi là quy tắc tự chọn đã kiểm chứng.
   Xem [giao thức, ca minh họa và lệnh mục 4](week9_loss_analysis.md).
5. **Viết kết quả/độ nhạy:** số đo có nguồn, giới hạn, hàm ý cho sản
   phẩm và hướng cải tiến validation tuần 10 trước đóng băng/test.
   Xem [mục 5](week9_results.md) và [phần viết báo cáo](../reports/week9_sensitivity.md).

Mỗi mục có code: kiểm tra cục bộ → gửi lệnh → chờ sinh viên gửi
output/xác nhận → commit tiếng Anh → mới bắt đầu mục kế tiếp. Tài
liệu này không đánh dấu đã hoàn tất các mục chưa có kết quả.

## Mục 1 — Lưới giả định đã khai báo

Cấu hình mới [inventory_sensitivity.toml](../configs/inventory_sensitivity.toml),
không sửa cấu hình hoặc kết quả tuần 6–8:

- **Lưu kho 10%, 20%, 30%/năm:** ba mức tự chọn quanh cơ sở 20%,
  không phải khoảng chi phí ngành hoặc số đo Walmart. Cùng 365
  ngày/năm, cùng giá bán M5 tại d_1605 đại diện giá trị hàng.
- **Thời gian chờ L=3, 7, 14 ngày lịch:** giữ trường hợp cơ sở và
  hai mức dài hơn như file tiến độ gợi ý. Nhà cung cấp giao đủ,
  đặt cuối t, nhận đầu t+L; chưa có chậm giao ngẫu nhiên.
- **Mục tiêu 90%, 95%, 98%:** giữ lưới đã công bố tuần 6. Đo bằng
  tổng lượng đáp ứng / tổng nhu cầu, không phải tỷ lệ đơn khách được
  giao đủ; q95 cũng không có nghĩa đạt mức đáp ứng 95%.
- **Phí đặt 0; 0,10; 1 USD/lần:** bổ sung giả định để khảo sát sự
  đánh đổi giữa tồn nhiều và đặt nhiều lần. Mức 0 là bỏ thành phần
  phí đặt; hai mức dương là bước khảo sát tự chọn theo thang gấp 10,
  chưa được hiệu chỉnh từ dữ liệu doanh nghiệp. Một lần tính theo
  một SKU–cửa hàng có lượng đặt dương trong một ngày, chưa gộp đơn
  nhà cung cấp nhiều SKU. Không diễn giải các mức này thành bảng giá.

Tích đầy đủ có **81 kịch bản** = 3 mức lưu kho × 3 mức L × 3 mục
tiêu × 3 mức phí đặt. Ba cách đặt hàng được so bên trong mỗi kịch
bản. Ghép chính dung sai 0; phần bổ sung dung sai 0,005 tương đương
0,5 điểm phần trăm, tổng **162 lượt ghép kịch bản–dung sai**. Dung
sai không phải một giả định chi phí mới và không được gọi là bằng
nhau tuyệt đối.

Trường hợp cơ sở là L=3, lưu kho 20%, phí đặt 0 và mục tiêu 95%.
Nguồn đã xác nhận ghim ở phần `reference`: calibration
`6be854e71682474087dd3a4cb24f825b`, matching
`e096f815d616436290d860909d7f536f`. Mục 2 phải kiểm tra checksum/giao
thức và đối chiếu số cơ sở với nguồn, không chỉ thấy run id là tin.
Lệnh mục 1 chưa kiểm tra các artifact nguồn này.

### Vì sao cần phí đặt dương?

Với một ứng viên có H đơn vị-ngày tồn, giá đại diện p và N lần đặt:

```text
chi phí = H * p * tỷ_lệ_lưu_kho / 365 + N * phí_mỗi_lần_đặt
```

Khi phí đặt bằng 0, đổi một tỷ lệ lưu kho chung dương chỉ nhân
chi phí của mọi ứng viên với cùng hệ số. Nhu cầu, mức đáp ứng và
nhóm ghép không đổi, nên thứ hạng/chi phí tương đối cũng không đổi
về mặt toán học. Biểu đồ đó là kiểm tra nhất quán công thức, chưa
chứng minh hệ thống bền vững trước thay đổi vận hành. Không làm tròn
tiền trước lựa chọn; cần kiểm tra sai số số thực khi tái chấm.

Khi có phí đặt dương, cách tồn ít nhưng đặt nhiều có thể đắt lên.
Chưa có số đo để khẳng định phân vị sẽ thắng hoặc thứ hạng sẽ đổi.
Tổng chi phí mô hình chỉ gồm lưu kho và phí đặt đang bật, không gồm
giá mua, lợi nhuận hoặc tiền phạt thiếu hàng.

## Giữ phép so sánh công bằng khi triển khai mục 2

- Giữ 36 ứng viên mỗi cách từ
  [inventory_calibration.toml](../configs/inventory_calibration.toml):
  cố định/lịch sử cùng W=28/56/112, k=0/1/2/4, bù=1/3/7; phân vị
  q=0,50/0,90/0,95, bù=1/3/7, scale=0,50/1/1,50/2. Không mở lưới
  sau khi thấy kết quả để ép phân vị thắng.
- Cùng chuỗi/L, mọi ứng viên dùng cùng nhu cầu, tồn đầu và pipeline.
  Khởi tạo theo train56 bằng `ceil(mean_daily*(L+7)+2*std_L)`, không
  có hàng đang về đầu kỳ. Giữ kho liên tục qua 168 ngày và các mốc
  học lại, không reset mỗi 28 ngày.
- Công thức khởi tạo giữ nguyên nhưng **giá trị tồn đầu đổi theo L**.
  Vì vậy so giữa L là so các kịch bản có cùng quy tắc chuẩn bị hàng,
  chưa tách riêng tác động thuần của độ trễ. Phải ghi tồn đầu và tồn/
  pipeline cuối kỳ; chưa có warm-up hoặc tính thanh lý cuối kỳ.
- Mô hình tổng giữ cấu hình `inventory_quantile.toml`: 500 cây, seed
  29, bốn luồng CPU, mốc train cách 28 ngày và refit 28 ngày. Mỗi L
  dùng riêng bộ kỳ {L, L+1, L+3, L+7}: L=3 cần **3/4/6/10**;
  L=7 cần **7/8/10/14**; L=14 cần **14/15/17/21**.
- Chỉ tái dùng cache khi dữ liệu/code/cấu hình/kỳ tổng/phiên bản/hash
  khớp giao thức. Với L=7/14 cần mô hình/cache mới. Không gộp tất cả
  kỳ vào một mô hình rồi coi đó là cùng trường hợp cơ sở: thay bộ kỳ
  làm đổi tập train. Không cộng phân vị ngày thành phân vị tổng.
- Cắt nhu cầu đầu vào thí nghiệm tại d_1773; mỗi lần fit/đặt chỉ dùng
  lịch sử tới mốc. Lịch ngày đích được giả định biết trước. Có thể
  phát hành dự báo có ngày kết thúc sau d_1773 để tính ngưỡng cuối kỳ,
  nhưng không lấy nhãn test để học, chấm chẩn đoán hoặc chọn tham số.
  Test tồn kho chính vẫn sau đóng băng ở tuần 10.
- Tham số chi phí/mục tiêu không đi vào quy tắc của một ứng viên đã
  cố định. Có thể tái dùng đường mô phỏng **trong cùng L**, rồi tính
  lại chi phí cho **toàn bộ** ứng viên và chọn/ghép lại mỗi kịch bản.
  Không chỉ đổi phí trên các cấu hình thắng ở phí 0 rồi coi là đã
  khảo sát cả lưới. Có 96.228 đường chuỗi–ứng viên trên ba L trước
  các lần replay kiểm chứng; đây là số lượt dự kiến, chưa chạy.
- Dùng quy tắc ghép tuần 8: cận lượng đáp ứng chung nhỏ nhất đạt mục
  tiêu, từng cách chọn chi phí nhỏ nhất trong cửa sổ ghép; phá hòa
  lượng đáp ứng thấp hơn, ít đơn hơn, rồi mã ứng viên. Đây không phải
  cực tiểu trên mọi mức đáp ứng có thể có, không nội suy service.
- Chi phí so ba cách trên cùng nhóm ghép; báo cả mức đáp ứng trung
  bình theo chuỗi và gộp theo lượng. Khi so tham số, báo nhóm từng
  kịch bản và nhóm giao với cơ sở cho cặp đang so; nhóm giao rỗng
  thì để trống kết quả. Không gọi chênh giữa nhóm khác nhau là hiệu
  ứng riêng của tham số hoặc khẳng định các mức mục tiêu có cùng
  service thực tế.
- Giữ đủ 297 chuỗi với `matched`, `unmatched_target`,
  `unmatched_service`, `no_demand`. Không có nhu cầu thì tỷ lệ không
  xác định; không ghép được thì chi phí so sánh null, không gán 0.
- Chọn/ghép trên cả validation là đối chiếu hậu kiểm phục vụ phát
  triển, chưa là quy tắc tự khuyến nghị tại đầu kỳ. Không tự đưa các
  kịch bản mới vào Streamlit trước khi backend/artifact được kiểm tra.

## Lệnh xác nhận mục 1

Từ thư mục gốc với `.venv` đã kích hoạt:

```powershell
python -m src.simulation.sensitivity_plan
python -m pytest tests/test_sensitivity_plan.py -q
python -m pytest -q
```

Lệnh đầu chỉ đọc cấu hình và danh sách định danh, kiểm tra lưới,
khả năng lấy thống kê lịch sử, phân vị/kỳ tổng phù hợp và trường hợp
cơ sở còn trong lưới. Không đọc doanh số, huấn luyện, mô phỏng, tạo
run MLflow hay kết quả độ nhạy. Không có tùy chọn chạy test.

Các số cần đối chiếu: **297 × 168**, **81 kịch bản**, **162 lượt
ghép**, **36 ứng viên mỗi cách**, **96.228 đường dự kiến**, ba bộ kỳ
tổng ở trên và dòng cuối `model_trained=false;
inventory_simulated=false; test_evaluated=false`.

Gửi output ba lệnh; sau khi đối chiếu và sinh viên xác nhận sẽ
commit mục 1 bằng tiếng Anh, rồi mới viết runner mục 2. Thời gian
chạy hàng loạt và kết quả thắng/thua chưa được đo trong mục này.

## Kiểm tra cục bộ trước khi gửi sinh viên

Ngày 25/11/2026: lệnh kiểm tra kế hoạch cho đúng các số trên;
**16 tests mới đạt**, Ruff đạt. Toàn repo **670 passed, 2 warnings
in 113.00s**: cảnh báo deprecation SQLAlchemy/MLflow đã biết và
quyền ghi cache pytest trong sandbox. Không có test thất bại.

Các ca mới kiểm tra chặn chế độ test, lưới không hợp lệ, thiếu trường
hợp cơ sở, L không đủ lịch sử, kỳ tổng vượt phạm vi đã khai báo,
thiếu phân vị và lưới mục tiêu không khớp. Có kiểm tra lệnh kế hoạch
không đọc parquet doanh số, gọi huấn luyện/mô phỏng hoặc mở run
MLflow. Đã kiểm tra 49 liên kết nội bộ trong README, tài liệu tuần 9
và file giả định, không có liên kết thiếu.

Đây là kiểm tra của agent; chưa thay xác nhận output của sinh viên,
chưa commit và chưa có kết quả chạy hàng loạt.

## Sinh viên xác nhận mục 1

Ngày 25/11/2026: output kế hoạch khớp toàn bộ lưới/số lượt dự kiến,
16 tests mới đạt (3,65 giây), toàn repo **670 passed, 1 warning in
65.10s**. Cảnh báo còn lại là deprecation SQLAlchemy/MLflow đã biết.
Sinh viên xác nhận output ổn và yêu cầu tiếp tục; chạy đủ **81 kịch
bản**, không cần chọn riêng một kịch bản. Mục 1 được chốt để commit
bằng tiếng Anh trước khi triển khai runner mục 2.
