# So sánh theo mức bán và ngày bán 0 — Tuần 10, mục 2

Ngày 26/11/2026. **Sinh viên đã xác nhận output và xem được báo cáo.**
[Giao thức, định nghĩa và lệnh chạy](../docs/week10_segmentation.md).

Trong kịch bản cơ sở, lợi thế chi phí của phân vị khác nhau theo
mức bán từ train: rẻ hơn lịch sử khoảng **0,28% ở nhóm bán ít**,
**4,77% ở nhóm bán vừa**, đắt hơn **10,85% ở nhóm bán nhiều**.
Đây là hậu kiểm validation trên nhóm ghép được cùng mức đáp ứng,
chưa là quy tắc chọn chính sách hoặc kết quả test tồn kho.

## Nhóm được tạo như thế nào?

Dùng doanh số train d_1–d_1605, tính trên ngày mở cửa kể từ lần bán
dương đầu tiên. Ngày 25/12 được giả định đóng cửa và loại khỏi mẫu
số. Sắp toàn bộ 297 chuỗi theo trung bình train, hòa theo id; chia
ba nhóm bằng nhau, mỗi nhóm 99 chuỗi. Khoảng trung bình quan sát:

- Bán ít: khoảng **0,069–0,771 đơn vị/ngày mở cửa**.
- Bán vừa: **0,776–1,807**.
- Bán nhiều: **1,815–136,816**.

Đây là ranh giới của mẫu đang có, không là quy chuẩn phân loại SKU.
Không dùng nhóm mức bán EDA toàn kỳ. Việc chọn tập con ban đầu đã
nhìn toàn giai đoạn vẫn là hạn chế cũ, không được xóa bởi cách nhóm mới.

Tách riêng nhóm **nhiều ngày bán 0**: ít nhất 50% ngày được tính có
doanh số 0, gồm **143 chuỗi**; dưới ngưỡng có **154 chuỗi**. Mức
50% là **giả định mô tả tự chọn**, không phải chuẩn ngành hoặc kết
quả tối ưu. M5 chỉ có doanh số, không biết ngày 0 do không ai mua
hay do hết hàng thật. Chưa kiểm tra độ nhạy của ngưỡng mô tả này.

## So chi phí trong kịch bản cơ sở

Giữ giả định L=3, lưu kho 20%/năm, phí đặt 0, mục tiêu đáp ứng theo
lượng 95%. Chênh dưới đây = phân vị − lịch sử; đơn vị USD/168 ngày,
trên các chuỗi có đúng cùng lượng đáp ứng trong cả kỳ:

- **Bán ít:** ghép 90/99; tổng chênh **−0,463726 USD** (**−0,2796%**).
  Có 43 chuỗi rẻ hơn, hai hòa, 45 đắt hơn. Trung bình mỗi chuỗi
  ghép rẻ hơn khoảng 0,005153 USD; lợi thế tổng rất nhỏ.
- **Bán vừa:** ghép 88/99; tổng chênh **−9,526805 USD** (**−4,7669%**).
  Có 50 chuỗi rẻ hơn, một hòa, 37 đắt hơn.
- **Bán nhiều:** ghép 86/99; tổng chênh **+60,529715 USD** (**+10,8525%**).
  Có 31 chuỗi rẻ hơn và 55 đắt hơn. Nhóm này đóng góp phần tăng
  tiền lớn nhất ở cơ sở; quy mô và giá trị hàng giữa SKU khác nhau.

Ba nhóm cộng lại đúng **+50,539184 USD**, tương đương **+5,472703%**
toàn nhóm ghép. Phí đặt bằng 0 nên các số tiền này là chênh lưu kho
theo giả định. Hai chính sách có cùng lượng đáp ứng mỗi chuỗi,
nhưng các nhóm khác nhau vẫn có mức đáp ứng khác nhau: trung bình
đều khoảng **97,24% / 97,24% / 98,92%** theo thứ tự ít/vừa/nhiều.
Không so trực tiếp số tiền tuyệt đối của hai nhóm như độ tốt của mô hình.

Theo đặc điểm ngày bán 0:

- **Ít ngày bán 0:** ghép 139/154; chênh **+39,644493 USD**, **+6,0338%**.
- **Nhiều ngày bán 0:** ghép 125/143; chênh **+10,894690 USD**, **+4,0890%**.

Nhóm nhiều ngày 0 vẫn có tổng chi phí phân vị cao hơn trong cơ sở.
Đặc điểm này chưa cho một quy tắc chọn phương pháp tốt chỉ từ tên nhóm.

## Kết hợp hai đặc điểm giúp thấy điều gì?

- Cả 99 chuỗi bán ít đều thuộc nhóm nhiều ngày 0; ô bán ít × ít
  ngày 0 rỗng. Giữ ô đó với n=0 và tiền null.
- Nhóm bán vừa có 59 chuỗi ít ngày 0 và 40 chuỗi nhiều ngày 0.
  Trên các nhóm ghép tương ứng 55 và 33 chuỗi, phân vị chênh
  **−7,9569%** và **+0,5560%** so lịch sử.
- Nhóm bán nhiều có 95 chuỗi ít ngày 0 và bốn chuỗi nhiều ngày 0.
  Ô bốn chuỗi chỉ ghép được hai; chênh khoảng +42,61% trên hai
  chuỗi đó có mẫu quá nhỏ để suy rộng cho nhóm bán nhiều/ngắt quãng.

Mỗi cách chia là một phân hoạch của cùng 297 chuỗi. Không cộng
tiền các cách chia với nhau hoặc coi các lượt kịch bản là mẫu độc lập.

## Chẩn đoán dự báo tổng và bước tiếp

Điểm lấy nguyên từ mục 1 rồi ghép với nhóm train. Với q95 tổng
10 ngày chưa nhân scale, lấy trung bình đều qua chuỗi và sáu cửa
sổ, tỷ lệ `nhu cầu <= q95` khoảng **93,07% / 92,04% / 92,69%**
ở nhóm ít/vừa/nhiều. Theo tỷ lệ ngày 0, hai nhóm khoảng 92,69%
và 92,51%. Đây là mô tả hiệu chỉnh xác suất, không là fill rate kho.

Pinball ở đơn vị hàng khác nhau theo quy mô; không dùng chênh đó
một mình để nói mô hình tốt hơn ở SKU nhỏ. Nhãn vượt validation
vẫn không chấm; các tổng chồng lấn không độc lập. Phân vị, hệ số,
bù hàng, tồn đầu và phép ghép cùng tác động tới tiền nên chưa có
kết luận nguyên nhân riêng từng yếu tố.

Kết quả nhóm bán vừa gợi ý hướng thử lựa chọn/dự phòng, còn nhóm
bán nhiều cần kiểm tra mức tồn. Đây mới là giả thuyết cải tiến.
Thí nghiệm tiếp theo phải chọn bằng thông tin đã biết khi quyết
định, đo lại service–chi phí–coverage trên validation và giữ nguồn
cũ. PyTorch vẫn là ứng viên; GRU hiện chưa có phân vị tổng và đánh
giá kho tương ứng để thay backend. Sau đó mới khóa cấu hình và
đánh giá test tồn kho chính.

## Nguồn và giới hạn

Batch `3e40465ccffa4361b773822d313f623e`; điểm dự báo mục 1 của run
sinh viên `9424b03964d54553a3babb626773b088`; run mục 2 cục bộ
`94fc4902f68846639ae6daf34c1573bb`.

- [Báo cáo HTML và hình](simulation/week10_segmentation/94fc4902f68846639ae6daf34c1573bb/report.html).
- [Nhóm và thống kê train từng chuỗi](simulation/week10_segmentation/94fc4902f68846639ae6daf34c1573bb/training_segments.csv).
- [So sánh đủ 81 kịch bản](simulation/week10_segmentation/94fc4902f68846639ae6daf34c1573bb/segment_comparisons.csv).
- [Điểm dự báo theo nhóm](simulation/week10_segmentation/94fc4902f68846639ae6daf34c1573bb/forecast_segments.csv).
- [Giao thức](simulation/week10_segmentation/94fc4902f68846639ae6daf34c1573bb/protocol.json)
  và [checksum](simulation/week10_segmentation/94fc4902f68846639ae6daf34c1573bb/run_info.json).

Các số diễn giải là cơ sở; bảng đủ lưới có nhóm ghép thay đổi theo
kịch bản. Chưa có kiểm định độ chắc chắn. Chi phí, L, tồn đầu, giao
hàng đủ và quan sát đầy đủ nhu cầu là giả định; giá bán đại diện
giá trị hàng. Chưa chứng minh tiết kiệm thực tế hoặc quy tắc khuyến nghị.

Run sinh viên `c6fe9dc5f5ce4027941dc667966521a3` FINISHED, 15 artifact
khớp từng byte bản cục bộ; 14 tests mới/toàn repo 738 tests đạt,
một cảnh báo MLflow cũ. [Báo cáo sinh viên đã xem](simulation/week10_segmentation/c6fe9dc5f5ce4027941dc667966521a3/report.html),
[biên bản xác nhận](simulation/week10_segmentation_student_confirmation.json).
