# Tuần 9, mục 4 — Giải thích các ca phân vị tốn hơn

Mục 3 đã được sinh viên xác nhận output và xem được HTML, commit
`53deb0e`. Mục này đọc kết quả đã lưu để phân tích chi phí và quyết
định; chưa thay mô hình, lưới hoặc cách chọn chính sách. Viết phần
kết quả tổng hợp của báo cáo là mục 5, sau xác nhận và commit mục này.

Đọc [mục tiêu sản phẩm](project_objectives.md),
[giả định](assumptions.md), [lưới tuần 9](week9_sensitivity.md) và
[cách đọc biểu đồ](week9_plots.md). Các giá trị chi phí, thời gian
chờ và giá trị hàng đại diện tiếp tục là **giả định**. Số tiền dưới
đây là kết quả trong mô phỏng, chưa phải tiết kiệm thực tế.

## Nguồn và phép đối chiếu

Cấu hình [inventory_loss_analysis.toml](../configs/inventory_loss_analysis.toml)
ghim batch `3e40465ccffa4361b773822d313f623e` và bản hình sinh viên
`f238d1c7d22a4a5594b750916e954935`. Chỉ nhận nguồn FINISHED đúng
giao thức, kiểm tra checksum và tổng hợp trước đọc. Giữ nguồn cũ
bất biến; mỗi lần chẩn đoán có thư mục run mới.

Với từng chuỗi/kịch bản, so nhánh phân vị với cố định và lịch sử:

```text
chênh tổng chi phí = chênh tồn đơn vị-ngày * giá trị hàng * tỷ lệ năm / 365
                  + chênh số lần đặt dương * phí mỗi lần đặt
```

Một “tồn đơn vị-ngày” là giữ một đơn vị hàng qua một ngày; cộng tồn
cuối ngày qua cả kỳ ra đại lượng này. Phí đặt tính theo SKU–cửa hàng,
mỗi ngày có đặt dương là một lần, chưa gộp nhiều SKU thành đơn nhà
cung cấp. Không tính giá mua, lợi nhuận, phạt thiếu hay thanh lý.

- Dùng đủ **83.448 cặp** được ghép ở hai dung sai; phân rã được
  kiểm tra theo tồn/số đơn nguyên và đối chiếu **324 dòng tổng hợp**
  kịch bản–dung sai–baseline với bảng nguồn. Giữ dấu chưa làm tròn
  khi đếm thắng/hòa/thua. Sai số số thực chỉ dùng kiểm tra đẳng thức,
  không biến ca chênh nhỏ thành hòa.
- Phần chính ghép đúng lượng đáp ứng của từng chuỗi; phần dung sai
  0,005 lưu riêng. Cùng tỷ lệ lượng không đồng nghĩa cùng số ngày
  thiếu hoặc cùng trải nghiệm giao đơn khách.
- Giữ trạng thái chưa đạt/chưa ghép/không nhu cầu trong coverage.
  Nhóm không so được để null; mẫu số chi phí 0 không tạo tỷ lệ giả.
  Không cộng tiền của 81 kịch bản thành một hóa đơn hay coi các lượt
  lặp của cùng chuỗi là các mẫu độc lập.

Phân rã chứng minh **phần nào tạo chênh chi phí**. Nó chưa chứng
minh nguyên nhân gốc do mô hình, phân vị, hệ số hay quy tắc ghép.

## Chọn và kiểm tra sáu ca minh họa

Quy tắc công khai trong cấu hình: với kịch bản/baseline/hướng đã
khai báo, lấy chuỗi có chênh tuyệt đối USD lớn nhất; hòa thì theo
id. Chỉ lấy phần ghép đúng. Khi không có ca đúng hướng, ghi skipped,
không thay hướng để tạo ví dụ. Bao gồm cơ sở so với hai baseline,
phí đặt dương, L dài, kịch bản phí cao/L dài và một ca phân vị rẻ hơn.

Đây là **chọn ca hậu kiểm bằng kết quả validation** để giải thích,
không phải mẫu đại diện hoặc quy tắc đề xuất trước kỳ. Việc chọn và
ghép tham số nguồn cũng thuộc phát triển trên validation.

Với mỗi ca, chương trình:

1. Đọc đủ nhật ký 168 ngày, tính lại chi phí bằng bộ chấm gốc;
   đối chiếu tồn đầu, nhu cầu/đáp ứng, tồn đơn vị-ngày, số lần/lượng
   đặt, tồn và pipeline cuối, ngày thiếu, tổng chi phí với ứng viên.
2. Dựng vị thế kho trước đặt = vị thế đã lưu − lượng đặt. Kiểm tra
   mọi ngày theo r/Q hoặc s/S và quy tắc ngày đóng cửa. Không chạy
   lại simulator để thay đường tồn đã chọn.
3. Đối chiếu s và S với phân vị tổng đúng mốc/ngày/kỳ, hệ số, làm
   tròn và khoảng cách tối thiểu. Kiểm tra ngày kết thúc fit không
   sau mốc dự báo. Không cộng phân vị từng ngày thành phân vị tổng.
4. Tính tổng nhu cầu **sau mốc** từ nhật ký validation để xem lại.
   Tổng nào vượt d_1773 để trống; không đọc nhãn test. Đường nhu cầu
   hậu kiểm không đi vào quyết định đặt hàng đã lưu.
5. Xuất nhật ký, dự báo/nhãn chẩn đoán, ví dụ quyết định, ngày nhu
   cầu 0, lượng/ngày thiếu và hình bốn khung. S là ngưỡng vị thế
   kho của chính sách, không phải khoảng tin cậy hoặc giá trị nhu
   cầu trung bình được dự đoán. Nhân scale không tạo một phân vị
   xác suất mới đã được hiệu chỉnh.

## Những ca đã đo được

- **Cơ sở, so lịch sử:** `FOODS_3_090_CA_3_evaluation`, cả hai đáp
  ứng đủ 19.783 đơn vị. Tồn trung bình phân vị **681**, lịch sử
  **405,179** đơn vị; chênh lưu kho **+37,578214 USD**. Phí đặt
  bằng 0 nên toàn bộ chênh đến từ giữ hàng. Ứng viên phân vị được
  chọn là q50, scale 1,5, bù 1 ngày; không suy chất lượng mô hình
  chỉ từ mức tồn hoặc từ tên “phân vị”.
- **Phí đặt 1 USD/lần, L=3, mục tiêu 95%:**
  `FOODS_2_299_CA_3_evaluation`, cùng đáp ứng **623/645** đơn vị.
  Phân vị giữ ít hàng hơn, tiết kiệm **1,487123 USD** lưu kho,
  nhưng đặt **103 lần**, lịch sử **18 lần**: thêm **85 USD** phí
  đặt, tổng **+83,512877 USD**. Cùng thiếu 22 đơn vị nhưng phân vị
  thiếu trong 11 ngày, lịch sử 6 ngày; phép ghép bảo đảm tỷ lệ lượng,
  không bảo đảm cùng thời điểm thiếu.
- **L=14, phí đặt 0:** ca `FOODS_3_090_CA_3_evaluation` đáp ứng đủ
  như lịch sử, nhưng tồn trung bình **1.257,673** so **808,179**,
  chênh **+61,239562 USD**. Hai chính sách trong cùng kịch bản có
  cùng tồn đầu; so ca này với L=3 vẫn lẫn thay đổi tồn đầu theo L.
- **L=14, phí đặt 1 USD, mục tiêu 98%:**
  `FOODS_3_668_TX_2_evaluation`, cùng đáp ứng **680/682** đơn vị;
  phần lưu kho **−1,473797**, phí đặt **+82**, tổng **+80,526203 USD**.
- **Ca rẻ hơn trong chính kịch bản trên:**
  `FOODS_3_441_CA_3_evaluation`, cùng đáp ứng đủ **831** đơn vị,
  lưu kho **−81,0888**, phí đặt **−12**, tổng **−93,0888 USD**.
  Có **103/168 ngày** nhu cầu 0. Một ca này chưa chứng minh cả nhóm
  hàng ngắt quãng sẽ phù hợp với phân vị.

Các số đã làm tròn để đọc; CSV/parquet giữ độ chính xác gốc. HTML
có đủ sáu ca, kể cả cơ sở so cố định (**+22,590882 USD**). Ca được
chọn lớn nhất theo tiền có thể lặp lại một SKU bán mạnh; không dùng
tần suất xuất hiện trong sáu ca làm tỷ lệ toàn tập.

## Giả thuyết và hàm ý sản phẩm

Ngưỡng dự báo × hệ số/bù hàng có thể tạo mức tồn và số lần đặt khác;
quy tắc ghép tại cận service chung cũng ràng buộc lựa chọn. Hình và
nhật ký cho biết hành vi thực tế, chưa tách ảnh hưởng riêng từng yếu
tố. Tuần 10 cần thử thay từng yếu tố trên validation, đo lại chi phí,
service và độ bao phủ trước đóng băng. Cấu hình cũ giữ nguyên.

Sản phẩm cần hiển thị cả hai thành phần chi phí, số lần đặt và service
thực tế; cảnh báo kịch bản phí đặt dương với hành vi đặt thường xuyên.
Chưa đưa các ca thắng hậu kiểm thành tính năng tự chọn chính sách.
PyTorch tiếp tục là ứng viên cải thiện, cần dự báo tổng và đánh giá
kho tương ứng trước tích hợp. Mục này chưa mở rộng Streamlit sang L mới.

## Lệnh xác nhận mục 4

Từ gốc repo, `.venv` đã kích hoạt:

```powershell
python -m src.simulation.run_loss_analysis
python -m pytest tests/test_loss_analysis.py -q
python -m pytest -q
```

Lệnh đầu chỉ đọc nguồn đã xác nhận và tạo
`reports/simulation/week9_loss_analysis/<run_id>/report.html`, kèm
6 PNG/6 SVG, từng cặp/tổng hợp/coverage, các ca và snapshot/checksum.
Không huấn luyện, mô phỏng mới hoặc đánh giá test. Không cần chạy lại
batch 81 kịch bản hay huấn luyện các mô hình nguồn.

Cần đối chiếu: FINISHED, đúng nguồn `3e40465ccffa4361b773822d313f623e`,
83.448 cặp, 324 dòng tổng hợp, 6 ca, 0 skipped. Mở HTML xem các ca,
gửi output ba lệnh và xác nhận xem được báo cáo. Sau xác nhận mới
commit tiếng Anh, rồi làm phần kết quả tổng hợp mục 5.

## Bản kiểm tra cục bộ, chờ sinh viên

Run **`31a4f797f26c455a9027e838d25b0154`** FINISHED;
[mở báo cáo sáu ca](../reports/simulation/week9_loss_analysis/31a4f797f26c455a9027e838d25b0154/report.html),
[metadata/checksum](../reports/simulation/week9_loss_analysis/31a4f797f26c455a9027e838d25b0154/run_info.json).
Đủ 83.448 cặp/324 tổng hợp/6 ca, không bỏ quy tắc nào. Agent đã xem
sáu PNG, sửa khoảng cách tiêu đề trong một run mới; giữ bản trước,
các bảng số liệu và nguồn không đổi. Biên bản xem hình riêng ở
[week9_loss_visual_review.json](../reports/simulation/week9_loss_visual_review.json).

**15 tests mới đạt (8,81 giây)**, toàn repo **708 passed, 2 warnings
in 126.67s**. Hai cảnh báo cũ là SQLAlchemy/MLflow và quyền ghi cache
pytest trong sandbox. Ruff đạt cho ba file code/test mới; quét cả
repo báo 14 lỗi có sẵn ở notebook, evaluation và snapshot cũ, không
chỉnh sửa các bản lịch sử trong mục này.

Các tests dùng ví dụ tự đặt có đáp án tính tay: phân rã tồn/số đơn,
hai thành phần đổi ngược chiều, ghép đúng khác ghép dung sai, nhóm
rỗng và mẫu số 0, chọn ca hậu kiểm ổn định, ngưỡng đúng mốc và ranh
giới nhãn. Có test từ chối nguồn hỏng và xác nhận exporter không gọi
huấn luyện, simulator hay tạo run MLflow. Chưa thay xác nhận chạy của
sinh viên; mục 4 chưa commit, chưa làm mục 5.

## Sinh viên xác nhận mục 4

Ngày 25/11/2026: run **`db79ffdd998e49bf942c19e4bd86c232`**
FINISHED, đúng nguồn và đủ 83.448 cặp/324 tổng hợp/6 ca/0 skipped.
Cả **42 artifact khớp từng byte** bản tham chiếu đã kiểm tra hình.
Sinh viên xác nhận xem được báo cáo; không suy ra đã làm thêm toàn
bộ kiểm tra thủ công. **15 tests đạt (5,52 giây)**; toàn repo
**708 passed, 1 warning in 97.10s**, cảnh báo SQLAlchemy/MLflow cũ.

Xác nhận lưu ở [biên bản riêng](../reports/simulation/week9_loss_student_confirmation.json).
Giữ nguyên metadata các run ở thời điểm xuất. Mục 4 được chốt để
commit tiếng Anh trước khi viết kết quả tổng hợp mục 5.

Mục 4 commit `7d78fa3` — `Explain inventory sensitivity losses
from validated saved decisions`. Phần tiếp theo ở [mục 5](week9_results.md).
