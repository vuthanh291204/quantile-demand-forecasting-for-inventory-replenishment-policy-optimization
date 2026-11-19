# Tuần 7 — Kết quả PyTorch và quyết định tích hợp

**Hoàn tất ngày 19/11/2026.** Sinh viên xác nhận output mục 1–6; mục 7
hoàn thiện theo yêu cầu ghi nhận và commit luôn. Đã có GRU nhiều phân
vị, checkpoint, MLflow và bảng so sánh. Demo và đánh giá tác động đặt
hàng là phần triển khai tiếp theo.

## Quyết định cho sản phẩm

**Giữ LightGBM làm phương án triển khai ban đầu tuần 8; GRU tiếp tục
là ứng viên cải tiến, chưa thay backend đặt hàng.** GRU giảm MAE trung
bình nhưng chưa cải thiện đồng thời chất lượng phân vị. Chưa có bằng
chứng GRU giảm chi phí kho ở cùng mức đáp ứng. Quyết định này áp dụng
cho phiên bản hiện tại, không kết luận mọi mô hình học sâu đều kém.

Dự báo ngày dùng hiển thị diễn biến; mô hình phân vị **tổng nhu cầu**
LightGBM tuần 6 phục vụ ngưỡng đặt hàng. Đây là hai mục tiêu khác nhau.
GRU hiện chỉ có phân vị ngày, chưa đáp ứng giao diện phân vị tổng;
không cộng q95 từng ngày thành q95 của cả thời gian chờ.

Giữ ngưỡng cố định và (s,S) lịch sử trong demo để so sánh. Dùng LightGBM
cho nhánh dự báo chưa có nghĩa chính sách phân vị luôn được khuyến nghị:
tuần 6 chưa cho ưu thế chi phí tổng thể; lựa chọn tự động cần kiểm chứng.

## Nguồn và phạm vi đánh giá

- GRU nguồn sinh viên `0b35bc95916a47cbbd179cfc0ed20738`, MLflow import
  `d450c1c171914e809d2b470d8fe87dbc`; LightGBM quantile validation
  `6677b9628294457fb1a3df04056875d1`.
- Run so sánh sinh viên **`e056668ca0924c7c95fb9001604a2dc7`** và tham
  chiếu `668679b468954582aaa1faa629d89962` đều FINISHED. Chạy lại cùng
  seed/cấu hình không phải hai thí nghiệm độc lập.
- 297 chuỗi, sáu cửa sổ 28 ngày d_1606–d_1773, 49.896 dự báo/mô hình.
  Metric từng chuỗi/cửa sổ → trung bình cửa sổ trong chuỗi → trung
  bình/trung vị qua chuỗi. Không đặt trọng số theo sản lượng.
- Cửa sổ đầu chọn epoch 25; dùng lại dự báo đầu và refit từ đầu đúng
  25 epoch ở năm mốc sau, chỉ dùng lịch sử tới mốc. Giữ cấu hình đã xác
  nhận: seed 29, Adam lr=0,001, batch 256, CPU bốn luồng.

[Báo cáo HTML](pytorch/validation_comparison/e056668ca0924c7c95fb9001604a2dc7/report.html),
[CSV tóm tắt](pytorch/validation_comparison/e056668ca0924c7c95fb9001604a2dc7/summary.csv),
[bằng chứng nhận xét có checksum nguồn](pytorch/week7_review.json),
[giao thức và lệnh tái tạo](../docs/week7_comparison.md).

## Kết quả dự báo

Các số sau là trung bình qua chuỗi, **clipped=max(raw,0)**, chưa sắp
thứ tự phân vị; thứ tự mỗi dòng là LightGBM → GRU:

- Pinball trung bình bốn mức: **0,392214 → 0,394291**, GRU cao hơn
  **0,53%**; thấp hơn ở 95/297 chuỗi. Đây là lỗi, thấp hơn tốt hơn.
- MAE q50: **1,408585 → 1,381887** hàng/ngày, giảm **1,90%**. Có
  97/297 chuỗi tốt hơn và 200 kém hơn. Trung vị MAE qua chuỗi
  **0,899132 → 0,911400** chưa cho cải thiện điển hình.
- Coverage q05–q95: **94,8693% → 86,5380%**, mức danh nghĩa 90%.
- Độ rộng có thứ tự: **6,048985 → 6,240030** hàng/ngày, tăng **3,16%**.
  Chưa thể giải thích coverage thấp chỉ bằng khoảng GRU hẹp hơn.
- Crossing của bốn phân vị: **4,7539% → 3,1626%** khi clipped;
  **7,3192% → 11,8406%** khi raw. Chặn âm có tác động đáng kể,
  chưa đảm bảo thứ tự phân vị của mô hình.

Pinball q50 giảm; q05/q90/q95 cao hơn LightGBM. Chọn GRU chỉ từ MAE
sẽ bỏ qua mục tiêu dự báo theo khoảng. Coverage cao hơn 90% chưa tự
động tốt hơn; cần đọc cùng độ rộng và dữ liệu rời rạc nhiều số 0.

Bỏ cửa sổ đầu: pinball **0,395736 → 0,395953**, MAE
**1,421897 → 1,378306**, coverage **94,7114% → 86,9192%**. Vẫn chưa
cho ưu thế rõ của cả pipeline GRU. Đây vẫn là validation dùng phát
triển, không phải test độc lập mới; chưa kiểm định ý nghĩa thống kê.

## Chẩn đoán để chọn hướng cải tiến

**Đếm từ dự báo đã lưu, không học lại:** mỗi mô hình có 49.896 quan
sát, trong đó 24.802 có nhu cầu 0. GRU có 4.405 quan sát nằm dưới q05
(**8,8284%**), trong đó **4.401 có nhu cầu bằng 0**. Có 2.312 quan sát
vượt q95 (**4,6336%**), không có khoảng đảo q05/q95. Coverage là
43.179/49.896. Crossing giữa các mức bên trong vẫn có thể xảy ra.

LightGBM có q05 clipped bằng 0 ở toàn bộ quan sát, không có quan sát
nằm dưới q05; 2.560 quan sát vượt q95 (**5,1307%**). Phép đếm ở đây
trùng tỷ lệ trung bình vì mọi chuỗi/cửa sổ có cùng 28 ngày mở cửa;
quy tắc tổng hợp chính vẫn giữ nguyên.

Phần lớn không phủ của GRU nằm ở cận dưới. Ưu tiên kiểm tra q05 ở
ngày nhu cầu 0 trước khi chỉ mở rộng cận trên. Đây là chẩn đoán đầu
ra, chưa chứng minh nguyên nhân gốc ở kiến trúc, chuẩn hóa hay tối ưu;
hai pipeline khác cách biểu diễn đặc trưng. Không sửa q05 của lịch sử.

Coverage GRU theo sáu cửa sổ: **84,63% / 77,31% / 74,21% / 94,19% /
93,83% / 95,06%**. Trung bình chưa đảm bảo hiệu chỉnh ổn định theo thời
gian. Với dữ liệu rời rạc, tỷ lệ `y < q` và `y <= q` có thể khác nhiều;
không ép cả hai bằng đúng mức phân vị rồi kết luận mô hình sai.

## Vận hành và khả năng tích hợp

Lần chạy sinh viên: năm refit mới tốn tổng **567,02 giây** phần học,
**87,36–131,09 giây/lần**; chuẩn bị mẫu tổng **31,15 giây**. Gọi dự báo
**0,052–0,096 giây/lần** cho 297 chuỗi × 28 ngày; chưa tính tạo Dataset,
nạp checkpoint, đọc file và UI. Cửa sổ đầu dùng lại nguồn có fit
71,06 giây; số 0 trong bảng so sánh chỉ nghĩa không thực hiện lại.

GRU đã chạy được trên CPU sinh viên. Các số này chưa đo độ trễ sản
phẩm hoặc so tốc độ với LightGBM; LightGBM ở mục 6 chỉ đọc dự báo lưu.
Checkpoint/MLflow đã có; adapter GRU cho phân vị tổng và đánh giá kho
chưa có. Chưa đo tiền phần cứng/điện hay giờ triển khai, không quy
thời gian học thành USD hoặc lợi ích kinh doanh.

## Hướng tiếp tục có kiểm soát

Sau luồng demo tối thiểu, ưu tiên một thí nghiệm xử lý cận dưới trên
dữ liệu nhiều 0, rồi mới cân nhắc ràng buộc thứ tự phân vị. Đây là
**đề xuất kỹ thuật chưa thực hiện, chưa đo mức cải thiện**. Mỗi đợt
chỉ đổi một yếu tố, chốt cấu hình/ngân sách trước chạy, tạo run mới,
giữ raw/clipped và cùng quy tắc chấm. Không tìm thêm tham số ở mục 7.

Đánh giá pinball từng mức, MAE, coverage kèm độ rộng/crossing và ổn
định qua cửa sổ trên validation. Muốn tích hợp đặt hàng cần phân vị
tổng phù hợp, hiệu chỉnh chính sách validation và kiểm tra chi phí
cùng mức đáp ứng. Không chọn mô hình từ một metric giảm hoặc nhóm
chuỗi chọn hậu kiểm. Bảo vệ demo tuần 8; test tồn kho chính sau đóng
băng ở tuần 10, không dùng test để chọn cấu hình tiếp.

## Bằng chứng hoàn tất và bàn giao

Sinh viên: sáu tests mới đạt; toàn repo **497 passed** (53,56 giây),
một cảnh báo deprecation MLflow. Bảy CSV và sáu checkpoint khớp tham
chiếu từng byte; lịch sử chỉ khác thời gian. Mục 6 commit `f2e786d`.
Mục 7 chỉ tổng hợp/chẩn đoán kết quả đã lưu và chốt tài liệu, không
thay code dự báo hoặc kết quả thí nghiệm.

Kiểm tra mục 7: 56 liên kết nội bộ trong các tài liệu liên quan đều
trỏ tới file có thật; JSON bằng chứng khớp checksum nguồn. Cache tổng
khớp manifest/giao thức, nguồn MLflow FINISHED; năm mốc bàn giao đủ
khóa cho 297 chuỗi ở cả dự báo ngày và tổng. Đây là kiểm tra tài liệu
và dữ liệu đầu vào, chưa phải nghiệm thu luồng demo. Không chạy lại
huấn luyện hoặc bộ test phần mềm khi chỉ đổi tài liệu/nhận xét này.

Tập con chọn từ toàn giai đoạn, doanh số đại diện nhu cầu, chi phí và
thời gian chờ là giả định; các giới hạn cũ vẫn áp dụng. Tuần 7 chưa
đo tiết kiệm kho mới. Kết quả tuần 6 phân vị đắt hơn lịch sử khoảng
6,23% trên cùng 270 chuỗi giữ nguyên; mức đáp ứng thực tế chưa trùng.

[Đầu vào/đầu ra cho tuần 8](../docs/week8_handoff.md).
