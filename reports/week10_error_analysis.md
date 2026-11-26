# Phân tích lỗi theo nhóm và thời gian — Tuần 10, mục 1

Ngày phân tích: 26/11/2026. **Sinh viên đã xác nhận output và xem được báo cáo.**
[Giao thức và lệnh chạy](../docs/week10_error_analysis.md).

Ở cơ sở, phân vị tổng LightGBM vẫn tốn hơn lịch sử 5,472703% trên
264 chuỗi có cùng lượng đáp ứng trong 168 ngày. Phân tích mới cho
thấy chênh lệch phân bố khác nhau theo cửa hàng và giai đoạn. Nó
chưa tạo quy tắc lựa chọn chính sách đã được kiểm chứng trước kỳ.

## 1. Nhóm nào đóng góp chênh chi phí?

Cơ sở giữ L=3, tỷ lệ lưu kho 20%/năm, phí đặt 0, mục tiêu 95%.
Đây đều là giả định thí nghiệm, không phải tham số đo từ Walmart.
Mọi số tiền dưới đây là phân vị trừ lịch sử, USD trong cả 168 ngày.

- **CA_3:** 84/99 chuỗi ghép được, chênh **+40,862153 USD**,
  tương đương **+9,3436%** tổng chi phí lịch sử trên nhóm đó.
- **TX_2:** 85/99 chuỗi ghép được, chênh **+10,979096 USD**,
  tương đương **+5,0408%**.
- **WI_1:** 95/99 chuỗi ghép được, chênh **−1,302066 USD**,
  tương đương **−0,4852%**. Lợi thế tổng nhỏ này chưa có kiểm định
  độ chắc chắn; không đủ để mặc định chọn phân vị cho mọi SKU WI_1.

Chia riêng theo bộ phận hàng của M5:

- **FOODS_1:** 78/88 chuỗi ghép được, **+13,554696 USD**, **+6,4016%**.
- **FOODS_2:** 75/83, **+1,710849 USD**, **+0,7129%**.
- **FOODS_3:** 111/126, **+35,273638 USD**, **+7,4772%**.

FOODS_1/2/3 là mã nhóm trong dữ liệu, chưa suy thành loại thực phẩm
cụ thể. Hai cách chia ở trên dùng cùng dữ liệu; mỗi cách cộng ra
**+50,539184 USD**, không cộng cả sáu nhóm với nhau.

FOODS_3 có 58 chuỗi phân vị rẻ hơn và 50 chuỗi đắt hơn, còn ba
chuỗi hòa, nhưng tổng chi phí vẫn tăng. Vì vậy đa số SKU rẻ hơn
không bảo đảm tổng tiền giảm: quy mô nhu cầu và giá trị hàng khác
nhau. Ca bán mạnh ở CA_3 đã được phân rã ở tuần 9; mục hiện tại chưa
tách ảnh hưởng độc lập của cửa hàng, bộ phận và mức bán.

Mẫu số luôn giữ cả chuỗi không so được. Tổng có 297 chuỗi; 264 ghép
đúng, 21 chưa đủ ba cách đạt mục tiêu, sáu chưa chung mức đáp ứng,
sáu không có nhu cầu. Không gán chi phí so sánh 0 cho 33 chuỗi còn lại.

## 2. Giai đoạn nào tạo chênh lệch?

Giữ đúng 264 chuỗi và cấu hình đã ghép cả kỳ, chia sáu đoạn 28 ngày:

1. d_1606–d_1633: **−4,205458 USD**.
2. d_1634–d_1661: **+3,616345 USD**.
3. d_1662–d_1689: **+8,286729 USD**.
4. d_1690–d_1717: **+15,157836 USD**.
5. d_1718–d_1745: **+19,071797 USD**.
6. d_1746–d_1773: **+8,611934 USD**.

Chênh lớn nhất ở đoạn 5. Tổng số chưa làm tròn khớp +50,539184 USD
cả kỳ. Phí đặt bằng 0 nên đây hoàn toàn là chênh giữ hàng trong mô hình.
Kho chạy liên tục; tồn/pipeline đầu đoạn là kết quả của đoạn trước.
Chưa thể quy sự thay đổi cho mùa vụ, drift hay lần refit mô hình.

**Không coi các dấu trên là thắng/thua chi phí ở cùng service trong
từng đoạn.** Số chuỗi có cùng lượng đáp ứng từng đoạn là
217/188/196/200/208/199 trên 264. Ví dụ đoạn 6, đáp ứng gộp của phân
vị khoảng 98,8187%, lịch sử 99,0043%, dù cả kỳ hai cách đáp ứng đúng
cùng lượng. Bảng HTML hiển thị cả hai tỷ lệ và số ngày thiếu.

## 3. Chất lượng dự báo tổng có dấu hiệu gì?

Chấm riêng phân vị tổng chưa nhân scale trên đủ 297 chuỗi, gồm cả
chuỗi không thuộc nhóm ghép kho. Với **q95 tổng 10 ngày, L=3**,
tỷ lệ `nhu cầu <= dự báo` trung bình đều qua chuỗi ở sáu đoạn là
khoảng **92,29 / 92,72 / 92,24 / 91,67 / 92,95 / 93,71%**.

Tức trong các đoạn này q95 chưa đạt tỷ lệ danh nghĩa 95% theo phép
đo mô tả đang dùng. Mục này chưa đặt ngưỡng nghiệm thu hiệu chỉnh
hoặc đo độ chắc chắn; không gọi chênh đó là nguyên nhân duy nhất của
chi phí cao. Đây cũng không phải mức đáp ứng của kho.

Sai lệch `dự báo q95 − nhu cầu tổng thực tế` trung bình khoảng
14,67–15,99 đơn vị. Một phân vị cao có thể lớn hơn nhu cầu trung
bình mà vẫn bị vượt quá thường xuyên; hai quan sát trên không mâu
thuẫn. Không đọc sai lệch của q95 như lỗi bias của dự báo trung bình.
Ngưỡng kho còn chịu scale, bù hàng, làm tròn và ràng buộc ghép.

Mỗi đoạn đầu có 8.316 nhãn tổng 10 ngày chấm được. Đoạn cuối còn
5.346 nhãn; 2.970 tổng vượt ranh giới validation không được chấm,
không mượn nhãn test. Cửa sổ được gán theo **ngày ra dự báo**, nên
nhãn có thể sang đoạn kế tiếp nếu vẫn thuộc validation. Các tổng
chồng lấn không độc lập. HTML/CSV giữ riêng các kỳ tổng và phân vị.

## 4. Hàm ý cho bước tiếp theo

Cần phân nhóm theo lịch sử train để kiểm tra liệu mức bán/ngắt quãng
có giải thích được khác biệt trên, thay vì chọn chính sách chỉ bằng
tên cửa hàng hoặc ca rẻ nhất hậu kiểm. Sau đó thử từng thay đổi có
đo lường trên validation và kiểm tra lựa chọn/dự phòng trước kỳ.
Giữ PyTorch là ứng viên; GRU ngày hiện chưa có đích tổng để thay
backend kho, chưa có kết quả cho phép hứa cải thiện.

Kết quả ở đây vẫn là validation phát triển đã dùng hiệu chỉnh. M5
chỉ có doanh số đại diện nhu cầu; giá bán đại diện giá trị hàng,
chi phí và thời gian chờ tự giả định. Tồn đầu/cuối kỳ, giao hàng
chắc chắn, quan sát đủ nhu cầu và phép ghép trong lưới đều giới hạn
kết luận. Chưa đánh giá test tồn kho chính hoặc chứng minh tiết kiệm
ngoài kho thực tế.

## 5. Nguồn truy vết

Batch sinh viên đã xác nhận: `3e40465ccffa4361b773822d313f623e`.
Run chẩn đoán cục bộ: `17248132643643738ccf7e5da0d70e4d`.

- [HTML, bảng và hình](simulation/week10_error_analysis/17248132643643738ccf7e5da0d70e4d/report.html).
- [So sánh theo nhóm đủ 81 kịch bản](simulation/week10_error_analysis/17248132643643738ccf7e5da0d70e4d/group_comparisons.csv).
- [Phân rã thời gian đủ 81 kịch bản](simulation/week10_error_analysis/17248132643643738ccf7e5da0d70e4d/period_comparisons.csv).
- [Chất lượng phân vị tổng](simulation/week10_error_analysis/17248132643643738ccf7e5da0d70e4d/forecast_summary.csv).
- [Giao thức](simulation/week10_error_analysis/17248132643643738ccf7e5da0d70e4d/protocol.json)
  và [checksum](simulation/week10_error_analysis/17248132643643738ccf7e5da0d70e4d/run_info.json).

Chỉ phần cơ sở được diễn giải bằng số ở trên; các kịch bản khác
có bảng riêng và nhóm ghép có thể khác. Chưa coi đây là kết luận
cho toàn lưới hoặc quy tắc đề xuất trên sản phẩm.

Run sinh viên `9424b03964d54553a3babb626773b088` FINISHED, 14 artifact
khớp từng byte bản cục bộ; 16 tests mới và toàn repo 724 tests đạt,
một cảnh báo MLflow cũ. [Báo cáo sinh viên đã xem](simulation/week10_error_analysis/9424b03964d54553a3babb626773b088/report.html),
[biên bản xác nhận](simulation/week10_error_student_confirmation.json).
