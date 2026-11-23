# Báo cáo tiến độ Mốc 2 — Tuần 8

**Đồ án 3:** Dự báo nhu cầu theo khoảng và tối ưu cách đặt hàng tồn
kho trên dữ liệu bán lẻ (M5). **Cập nhật ngày 24/11/2026.**

Đã ghép dự báo, trạng thái kho, ba cách đặt hàng và mô phỏng thành
demo Streamlit tối thiểu. Sinh viên đã chạy kiểm thử và xem được
giao diện. Trong so sánh validation có cùng mức đáp ứng thực tế,
cách dùng phân vị hiện chưa cho ưu thế chi phí tổng thể so với
thống kê lịch sử. Cần phân tích độ nhạy và cải tiến trên validation
trước khi đóng băng, đánh giá test tồn kho chính.

**Trạng thái báo cáo:** đã chuẩn bị nội dung để sinh viên gửi hoặc
trình bày với giảng viên; chưa ghi nhận việc gửi hay phản hồi.

## 1. Phạm vi và phần đã hoàn thành

Dùng 297 chuỗi sản phẩm–cửa hàng thuộc nhóm FOODS tại CA_3, TX_2 và
WI_1, mỗi cửa hàng 99 chuỗi. Train kết thúc d_1605; validation gồm
168 ngày d_1606–d_1773. Test tồn kho chính dự kiến thực hiện sau khi
đóng băng cấu hình ở tuần 10. Một số kết quả test dự báo đã xem ở
các tuần trước được giữ riêng, không dùng để chọn tiếp cấu hình kho.

Ba cách đặt hàng đã chạy trên cùng nhu cầu và điều kiện vận hành:

- **Ngưỡng cố định:** khi vị thế kho xuống tới ngưỡng, đặt một lô
  cố định. Vị thế kho là tồn sẵn có cộng hàng đang về.
- **Thống kê lịch sử (s,S):** lấy thống kê nhu cầu đã quan sát để
  tính ngưỡng s; khi vị thế không vượt s thì đặt bù lên S.
- **Theo phân vị tổng:** dùng LightGBM dự báo phân vị của tổng nhu
  cầu trong thời gian chờ và thời gian chờ cộng số ngày dự trữ thêm
  để tính s, S. Không cộng phân vị từng ngày thành phân vị tổng.

Demo cho chọn sản phẩm/ngày, nhập tồn cuối ngày và nhiều đơn đang
về, xem dự báo, lượng đặt/ngày nhận/giải thích quyết định, rồi xem
nhu cầu, nhận hàng, đặt hàng, tồn, thiếu, chi phí và mức đáp ứng trong
mô phỏng. Có cảnh báo chưa đạt mục tiêu, không có nhu cầu và đầu vào
không hợp lệ; có thể tải nhật ký CSV và đầu vào/kết quả JSON.

Đề xuất dùng thông tin có tại ngày quyết định. Mô phỏng kiểm tra bằng
nhu cầu về sau trên validation; không tự lấy cách rẻ nhất sau khi
biết tương lai làm khuyến nghị trước kỳ. App nạp dự báo đã chuẩn bị,
không huấn luyện trong lúc demo. Hiện hỗ trợ L=3 ngày, cover=1/3/7,
q tổng=0,50/0,90/0,95 và năm mốc d_1633/1661/1689/1717/1745.

GRU PyTorch đã được so sánh ở tuần 7 và có dự báo ngày để đối chiếu
trong demo. GRU giảm MAE q50 trung bình nhưng chưa cải thiện đồng
thời chất lượng phân vị; chưa có mô hình tổng nhu cầu/đánh giá chi
phí kho tương ứng. Giữ LightGBM cho backend đặt hàng hiện tại,
tiếp tục xem GRU là ứng viên cải tiến có đo lường.

## 2. Kết quả so sánh chính

Mức đáp ứng theo lượng = tổng lượng đáp ứng / tổng nhu cầu. Mục tiêu
là ít nhất 95%, nhưng cùng vượt 95% chưa nghĩa hai cách đáp ứng bằng
nhau. Phần chính chỉ ghép các cấu hình có **đúng cùng mức đáp ứng
thực tế trong từng chuỗi** giữa ba cách, rồi so chi phí.

Ghép được **264/297 chuỗi**. Trên nhóm chung, mức đáp ứng trung bình
đều qua chuỗi là **97,783363%**; gộp theo tổng lượng là **98,999898%**,
giống nhau giữa ba cách. Chi phí trung bình mỗi chuỗi trong **168 ngày**:

- Ngưỡng cố định: **3,363218 USD**.
- Thống kê lịch sử: **3,498021 USD**.
- LightGBM phân vị tổng: **3,689457 USD**.

Theo tổng chi phí trên cùng nhóm, phân vị cao hơn lịch sử khoảng
**5,47%**. Trong 264 chuỗi, phân vị rẻ hơn lịch sử ở **124**, bằng
nhau ở **3**, đắt hơn ở **137**. Vì vậy chưa có ưu thế tổng thể theo
lưới/cách ghép hiện tại, nhưng cũng không phải mọi sản phẩm đều kém.

Giữ đủ các trường hợp chưa so được: **21** chuỗi chưa có đủ cả ba
cách đạt mục tiêu trong lưới, **6** chuỗi chưa ghép được cùng mức đáp
ứng và **6** chuỗi không có nhu cầu. Với nhu cầu bằng 0, mức đáp ứng
không xác định. Phần bổ sung cho phép chênh tối đa **0,5 điểm phần
trăm** ghép được 269 chuỗi; nhóm khác phần chính nên không lấy chênh
chi phí giữa hai nhóm làm tác động riêng của dung sai.

Đây là **đối chiếu hậu kiểm validation đã dùng phát triển**, không
phải kết quả test độc lập hoặc quy tắc tự chọn chính sách trước kỳ.
Các số trên chỉ tính chi phí lưu kho theo giả định cơ sở. Chưa có
kết quả phân tích độ nhạy để kết luận còn giữ khi giả định thay đổi.

## 3. Ví dụ để trình bày demo

Chọn `FOODS_2_148_WI_1_evaluation`, quyết định cuối d_1633; giả định
tồn 5 đơn vị, 4 đơn vị đang về d_1635, thời gian chờ 3 ngày, cover=7,
q tổng=0,95 và mô phỏng 28 ngày tiếp theo.

Ba cách đề xuất đặt ngay **0 / 0 / 15** đơn vị. Với cách phân vị,
vị thế kho là 5+4=9, ngưỡng s=15, mức S=24 nên đặt 24−9=15, về
d_1636. Nhu cầu mô phỏng là 21 và cả ba cách đáp ứng đủ 21 đơn vị;
chi phí lần lượt **0,318663 / 0,284888 / 0,599145 USD**.

Đây là ví dụ minh họa 28 ngày với đầu vào giả định, không gộp vào
bảng 168 ngày ở trên. Trong bảng nghiên cứu, tồn đầu được tính từ
56 ngày train theo quy tắc đã công bố và ban đầu không có đơn đang
về. Các ví dụ chẩn đoán mức bán thấp/giữa/cao đã được đối chiếu nhật
ký và hình; hai ví dụ không có nhu cầu được giữ nguyên.

Kiểm thử do sinh viên chạy: **26 tests riêng cho demo đạt (21,60
giây)**; **654 tests toàn dự án đạt (67,91 giây)**, một cảnh báo
deprecation SQLAlchemy/MLflow đã biết. Các kiểm tra hỗ trợ tính đúng
của triển khai; không thay bằng chứng tiết kiệm chi phí ngoài thực tế.

## 4. Giả định và giới hạn còn lại

M5 không cung cấp nhu cầu bị che bởi hết hàng, tồn/pipeline thật,
thời gian chờ hoặc chi phí vận hành. Hiện coi doanh số là nhu cầu;
thiếu hàng mất bán và giả định vẫn quan sát đủ nhu cầu sau thiếu.
Thời gian chờ 3 ngày, lưu kho 20%/năm với 365 ngày/năm, giá bán M5
tại cuối train đại diện giá trị hàng và phí đặt 0 đều là **giả định**.
Chưa tính mua hàng, lợi nhuận hay phạt thiếu hàng; chưa diễn giải
chi phí mô phỏng thành tiền tiết kiệm trong kho doanh nghiệp.

Tập con được chọn từ toàn giai đoạn nên có giới hạn về tính đại
diện. Dự báo ngày còn có đảo thứ tự phân vị; demo cảnh báo và giữ
nguyên giá trị đã lưu. q=0,95 không bảo đảm đáp ứng 95%. Chưa có quy
tắc tự chọn chính sách/phương án dự phòng đã kiểm chứng khi không
đạt mục tiêu. Chưa hoàn tất Docker, môi trường sạch hoặc đo độ trễ
thao tác toàn luồng với ngưỡng nghiệm thu; các phần này tiếp tục theo
mục tiêu sản phẩm và kế hoạch tuần 10–11.

## 5. Việc tiếp theo và câu hỏi xin góp ý

Tuần 9 sẽ chốt lưới giả định về lưu kho, thời gian chờ, mục tiêu đáp
ứng và xem xét phí đặt dương; chạy/lưu thí nghiệm mới trên validation.
Đổi thời gian chờ phải chuẩn bị dự báo tổng phù hợp, không tái dùng
cache chỉ hỗ trợ L=3 cho kịch bản khác. Nếu chỉ nhân tất cả chi phí
lưu kho với cùng một hệ số dương, giữ các yếu tố khác và phí đặt 0,
thứ hạng không đổi; phép tính đó chưa chứng minh hệ thống bền vững
trước thay đổi vận hành. Cần chỉ ra nơi phân vị thua/thắng để chọn
cải tiến có đo lường, giữ nguyên lịch sử và đóng băng trước test.

Các câu hỏi muốn xin ý kiến giảng viên:

1. Cách so chi phí ở đúng cùng mức đáp ứng thực tế, kèm số chuỗi
   không ghép được và phần dung sai bổ sung, đã phù hợp để trả lời
   câu hỏi nghiên cứu chưa?
2. Với phạm vi Đồ án 3, nên ưu tiên những kịch bản giả định nào khi
   chưa có dữ liệu nghiệp vụ, đặc biệt thời gian chờ và phí đặt hàng?
3. Nên ưu tiên cải thiện hiệu chỉnh phân vị hay xây dựng quy tắc
   chọn chính sách theo sản phẩm để tăng ích lợi của demo? GRU chỉ
   tích hợp đặt hàng khi có đánh giá phân vị tổng/chi phí tương ứng.
4. Luồng demo hiện tại đã đủ cho Mốc 2 chưa; cần bổ sung bằng chứng
   hoặc tiêu chí nghiệm thu nào trước giai đoạn đóng gói?

## Nguồn để xem chi tiết

- [Bảng so sánh và phạm vi diễn giải](../docs/week8_comparison.md),
  [HTML kết quả đã xác nhận](simulation/week8_comparison/daceb4362aa04535ac455b88df36a966/report.html).
- [Hình và nhật ký ba ví dụ](simulation/week8_inventory_review/05f34781b07d4c55af54359505f9cc0d/report.html).
- [Hướng dẫn chạy demo](../docs/week8_streamlit.md),
  [kịch bản trình bày và theo dõi phản hồi](../docs/week8_milestone2.md).
- [Kết quả PyTorch tuần 7](week7_pytorch.md),
  [giả định chi tiết](../docs/assumptions.md).
