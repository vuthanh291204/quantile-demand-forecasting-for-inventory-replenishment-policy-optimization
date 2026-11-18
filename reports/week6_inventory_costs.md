# Tuần 6 — Chi phí tồn kho sơ bộ

**Trạng thái:** tuần 6 hoàn tất ngày 18/11/2026. Người thực hiện đã gửi
output mục 9, các bảng/hình và kiểm thử khớp tham chiếu. Đây là kết quả
validation đã dùng chọn cấu hình, chưa là đánh giá test tồn kho.

## Bảng và hình để đọc trước

- [Báo cáo HTML: bảng ba cách, hình và nhận xét](simulation/week6_cost_report/158ddb0fe0bf4fe4b95afde4552c232a/report.html).
- [Bảng chi phí chính ở mục tiêu 95% — CSV](simulation/week6_cost_report/158ddb0fe0bf4fe4b95afde4552c232a/costs_primary.csv).
- [Chi phí và đáp ứng thực tế — PNG](simulation/week6_cost_report/158ddb0fe0bf4fe4b95afde4552c232a/primary_costs_and_service.png).
- [Chi phí theo mục tiêu trên cùng nhóm chuỗi — PNG](simulation/week6_cost_report/158ddb0fe0bf4fe4b95afde4552c232a/cost_by_service_target.png).
- [Cấu hình/trạng thái từng chuỗi — CSV](simulation/week6_cost_report/158ddb0fe0bf4fe4b95afde4552c232a/selected_policies_primary.csv),
  [mức bao phủ toàn bộ tập con — CSV](simulation/week6_cost_report/158ddb0fe0bf4fe4b95afde4552c232a/coverage_by_target.csv),
  [so sánh ghép cặp — CSV](simulation/week6_cost_report/158ddb0fe0bf4fe4b95afde4552c232a/paired_costs_primary.csv).

Trong cùng thư mục có SVG của hai hình, CSV cho nhóm cố định qua các
mục tiêu và `run_info.json` ghi nguồn/checksum/giả định. Bản HTML mở
bằng trình duyệt; giữ các file hình cạnh nó khi sao chép báo cáo.

## Kết quả chính và cách hiểu

Chạy trên **297 chuỗi sản phẩm–cửa hàng**, validation d_1606–d_1773,
168 ngày. Mỗi cách thử 36 cấu hình, tổng 108 cấu hình và 32.076 lượt
cấu hình–chuỗi. Chọn cấu hình rẻ nhất trong lưới có unit fill rate ≥95%.
Unit fill rate là tổng lượng được đáp ứng / tổng nhu cầu, không phải
tỷ lệ số đơn khách hàng hoặc độ phủ khoảng dự báo.

Ở mục tiêu 95%, cách cố định có ứng viên đạt cho 270 chuỗi, lịch sử
279, phân vị 291. Có 6 chuỗi không phát sinh nhu cầu validation, giữ
mức đáp ứng không xác định. Không có ứng viên đạt không có nghĩa rằng
mọi cấu hình có thể nghĩ ra đều bất khả thi; chỉ là chưa tìm thấy trong
lưới đang thử. Không xóa những chuỗi này khỏi bảng trạng thái.

Bảng chi phí chính giữ **cùng 270 chuỗi** có ứng viên đạt ở cả ba cách.
Chi phí trung bình mỗi chuỗi cho **cả kỳ 168 ngày**, theo giả định lưu
kho hiện tại:

- Ngưỡng cố định: **2,374788 USD**; đáp ứng trung bình đều **96,769873%**.
- Thống kê lịch sử (s,S): **2,448050 USD**; đáp ứng **96,521918%**.
- Dự báo phân vị: **2,600599 USD**; đáp ứng **96,633852%**.

Chi phí trong thiết lập cơ sở **chỉ gồm lưu kho**. Các con số nhỏ vì
chưa gồm tiền mua hàng, lợi nhuận, phí đặt hay tiền phạt thiếu hàng.
Không diễn giải đây là tổng chi phí kinh doanh thực tế.

Tổng lưu kho trên cùng 270 chuỗi lần lượt khoảng 641,192679 / 660,973567 /
702,161721 USD. Phân vị cao hơn lịch sử khoảng **6,23%**, cao hơn cố định
**9,51%**. So từng chuỗi, phân vị rẻ hơn lịch sử ở 111 chuỗi, bằng ở 3,
đắt hơn ở 156. Với cố định: rẻ hơn 103, bằng 2, đắt hơn 165. Có chuỗi
hưởng lợi không đồng nghĩa phương pháp có chi phí tổng thấp hơn.

**Kết quả sơ bộ chưa cho thấy cách phân vị giảm chi phí trong thiết lập
này.** Tuy nhiên, cùng vượt ngưỡng 95% chưa bảo đảm mức đáp ứng thực tế
bằng nhau. Chênh cao nhất–thấp nhất trong mỗi chuỗi trung bình khoảng
1,53 điểm phần trăm, lớn nhất khoảng 4,88 điểm. Không dùng chênh lệch
chi phí này làm kết luận cuối cho câu hỏi “ở cùng mức đáp ứng thực tế”.

Bảng còn báo tỷ lệ gộp theo lượng: cố định khoảng 96,5730%, lịch sử
96,5711%, phân vị 96,8584%. Đây là tổng lượng đáp ứng chia tổng nhu cầu
của nhóm, ưu tiên chuỗi bán nhiều; khác trung bình đều tỷ lệ từng chuỗi
ở trên. Báo cả hai để không đánh tráo cách tổng hợp.

## Kiểm tra mục tiêu và chi phí

Từ cùng kết quả ứng viên, chọn lại ở 90%/95%/98%. Mục 8 có 1.669 cặp
liền kề cùng khả thi; khi nâng yêu cầu, 1.445 cặp tăng chi phí, 224 giữ
nguyên, không có vi phạm. Chi phí tối thiểu có thể giữ nguyên khi hạ
yêu cầu; không yêu cầu giảm nghiêm ngặt ở từng chuỗi.

Hình đường chi phí giữ **cùng 263 chuỗi** có ứng viên đạt ở mọi mục
tiêu và cả ba cách. Vì nhóm này khác 270 chuỗi của bảng chính, giá trị
tại 95% giữa hai hình/bảng có thể khác. Không so trung bình trên nhóm
thay đổi theo mục tiêu rồi diễn giải thành hiệu ứng đáp ứng–chi phí.

## Giả định và giới hạn

- Lưu kho 20% giá trị hàng mỗi năm, quy ước 365 ngày/năm; dùng giá bán
  M5 riêng của mỗi chuỗi tại d_1605 làm giá trị hàng thay thế và giữ
  nguyên trong validation. 20% là giả định, không phải tỷ lệ đo ở Walmart;
  giá bán không phải giá mua. Công thức và nguồn khái niệm ở tài liệu mục 1.
- L = 3 ngày; tồn đầu mỗi chuỗi tính từ train 56 ngày theo quy tắc đã
  chốt, giống nhau giữa mọi cách/cấu hình, không có đơn đầu kỳ. Không
  đặt lại tồn/pipeline khi mô hình học lại mỗi 28 ngày.
- Phí đặt 0 USD/lần nghĩa là chưa mô hình hóa khoản này. Chi phí lưu
  kho tính từ tồn cuối từng ngày, gồm ngày đóng cửa; không tính hàng
  đang về. Chưa có khoản điều chỉnh giá trị tồn/pipeline cuối kỳ.
- Doanh số M5 đại diện nhu cầu. Thiếu hàng là bán mất, không nợ lại;
  vẫn giả định quan sát được đầy đủ nhu cầu quá khứ để cập nhật chính
  sách. M5 không đo trực tiếp nhu cầu bị mất vì hết hàng thực tế.
- Ngày 25/12 đóng cửa, không có nhu cầu/đặt mới; hàng vẫn có thể đến và
  đồng hồ chờ vẫn chạy. Bán mất >0 mới tính là ngày thiếu; tồn cuối bằng
  0 không tự động là thiếu. Tỷ lệ ngày thiếu chia số ngày mở cửa.
- Tập con đã được chọn bằng thông tin toàn giai đoạn, nên kết luận có
  điều kiện trên tập con này. Validation vừa dùng chọn tham số vừa báo
  kết quả, nên chưa là đánh giá ngoài mẫu. Chỉ tối ưu trong lưới đã thử.
- Phân vị tổng được học trực tiếp, không cộng phân vị ngày. Sắp lại
  phân vị và điều chỉnh hệ số ngưỡng chưa bảo đảm hiệu chỉnh xác suất;
  hệ số ngưỡng không được đọc như thay đổi mức xác suất của phân vị.
- Nếu chỉ nhân chung tỷ lệ lưu kho dương, giữ cùng giá và nhật ký,
  chi phí mọi cách cùng nhân một hệ số nên thứ hạng không đổi. Tuần 9
  cần nêu rõ giới hạn này và khảo sát chi phí đặt/thời gian chờ phù hợp.
- Cần kiểm tra cùng mức đáp ứng thực tế gần nhau, cấu hình đóng băng khi
  đánh giá test tồn kho và độ nhạy các giả định trước kết luận nghiên cứu.

## Nguồn và kiểm tra tái tạo

Calibration đã xác nhận: `6be854e71682474087dd3a4cb24f825b`.
Sanity đã xác nhận: `5802ea6a56ff4eecbd0e2cae9226889b`.
Run xuất báo cáo người thực hiện: `158ddb0fe0bf4fe4b95afde4552c232a`,
FINISHED, không huấn luyện hay mô phỏng mới. Năm CSV, HTML, hai PNG và
metadata khớp tham chiếu `27b210e26fd24127955650a2965fac60` (chỉ khác
mã run). Nguồn/checksum được kiểm tra trước khi xuất; bảng 95% và min
trong lưới được đối chiếu lại.

Các tổng lượng, chi phí, đáp ứng, tồn trung bình của bảng chính đã
đối chiếu độc lập từ **136.080 dòng nhật ký simulator gốc** trên nhóm
270 chuỗi. Hình PNG đã kiểm tra bằng mắt, SVG/HTML và khóa bảng có tests.

Người thực hiện: **17 passed in 6.26s**, toàn repo **397 passed, 1 warning
in 31.05s**. Ruff cục bộ đạt. Cảnh báo deprecation MLflow đã biết, không
phải lỗi số liệu; xác nhận mục 9 hoàn tất.

```powershell
python -m src.simulation.report_costs
python -m pytest tests/test_inventory_cost_report.py -q
python -m pytest
```

Mỗi lần chạy tạo mã run mới; cùng nguồn sẽ giữ nguyên bảng số. Hình SVG
có thể khác metadata thời gian/mã nội bộ giữa các lần xuất. Bảng CSV và
kết quả tổng hợp mới là căn cứ đối chiếu số liệu.

[Giao thức và hướng dẫn tuần 6](../docs/week6_costs_and_policies.md),
[hiệu chỉnh mục 7](../docs/week6_calibration.md),
[giả định của dự án](../docs/assumptions.md).

Tuần 6 đủ đầu ra theo kế hoạch. PyTorch tuần 7 là phần tùy chọn; đánh
giá test tồn kho và độ nhạy giả định vẫn thuộc các tuần sau.
