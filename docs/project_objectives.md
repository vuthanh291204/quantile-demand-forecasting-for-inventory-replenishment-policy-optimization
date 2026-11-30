# Mục tiêu sản phẩm và định hướng thực hiện

**Cập nhật theo yêu cầu của sinh viên ngày 18/11/2026.** Đọc file này
trước khi lập kế hoạch tuần tiếp theo hoặc đề xuất thay đổi phạm vi.

## 1. Mục tiêu chính đã thống nhất

Đề tài giữ nguyên: **Dự báo nhu cầu theo khoảng và tối ưu cách đặt hàng
tồn kho trên dữ liệu bán lẻ (M5)**. Sinh viên CNTT hướng AI engineer,
làm Đồ án 3 rồi phát triển tiếp cho đồ án tốt nghiệp.

**Đầu ra chính là một sản phẩm hỗ trợ lập kế hoạch bổ sung hàng chạy
ổn, có ích và có hiệu quả được kiểm chứng trong phạm vi mô phỏng.**
Phần thực nghiệm phục vụ xây dựng, lựa chọn và kiểm tra sản phẩm. Việc
chỉ trả lời câu hỏi một phương pháp có thắng phương pháp khác chưa đáp
ứng đầy đủ mục tiêu của sinh viên.

Sinh viên muốn chủ động cải thiện chất lượng hệ thống. Khi kết quả
chưa tốt, cần kiểm tra nguyên nhân và thử cải tiến hợp lý có đo lường.
Không dừng ở lời giải thích rằng kết quả âm cũng có giá trị nghiên cứu.
Đồng thời giữ nguyên kết quả thực tế, giả định và giới hạn; không hứa
trước phương pháp mới sẽ thắng, không sửa cách chấm để tạo ưu thế giả.

## 2. Luồng sản phẩm cần hoàn thiện

Người dùng chọn sản phẩm–cửa hàng và ngày lập kế hoạch, cung cấp trạng
thái tồn kho/hàng đang về và chọn kịch bản vận hành đã được hỗ trợ.
Hệ thống hiển thị dự báo nhu cầu cùng các phân vị, đề xuất lượng đặt,
thời điểm hàng về và giải thích quyết định bằng trạng thái kho, dự báo
và quy tắc đặt hàng.

Người dùng xem mô phỏng tồn kho theo ngày, lượng thiếu, chi phí trong
mô hình và mức đáp ứng đạt thực tế; so sánh ba cách đặt hàng. Chức năng
đề xuất chính sách phù hợp theo sản phẩm/kịch bản cần được kiểm chứng
trước khi coi là tính năng đã đạt hiệu quả.

Trạng thái tiêu chí sản phẩm cập nhật ngày 30/11/2026. Các mục đánh
dấu đã đạt trong phạm vi demo cục bộ/validation, có kiểm thử và sinh
viên xác nhận xem được UI; chưa là nghiệm thu kho doanh nghiệp.

- [x] Chạy được luồng trên từ đầu đến cuối bằng Streamlit, với đầu vào
  và thông báo lỗi rõ ràng, không phải tự chạy chuỗi script để dùng demo.
- [x] Đề xuất lượng đặt nguyên, không âm; xét cả hàng đang về và thời
  gian chờ; không dùng nhu cầu tương lai để ra quyết định.
- [x] Giải thích được một quyết định đặt hàng cụ thể và hiển thị diễn
  biến nhu cầu, nhận hàng, đặt hàng, tồn và thiếu trong mô phỏng.
- [x] So sánh chính sách trên cùng điều kiện; hiển thị mức đáp ứng
  thực tế, phạm vi chi phí và trường hợp không đạt/không có nhu cầu.
- [ ] Có quy tắc lựa chọn hoặc phương án dự phòng rõ ràng, đã kiểm tra;
  không trình bày cấu hình chưa đạt ràng buộc như một khuyến nghị hợp lệ.
- [x] Nạp mô hình/dự báo đã chuẩn bị, không huấn luyện trong lúc demo;
  chỉ cho chọn các kịch bản/thời gian chờ mà backend thực sự hỗ trợ.
- [x] Cùng đầu vào tạo lại được kết quả; có hướng dẫn cài/chạy, Docker
  và bằng chứng demo hoạt động trên môi trường sạch.

Nguồn xác nhận ở [demo tuần 8](week8_streamlit.md),
[kiểm tra quyết định](week8_inventory_review.md) và
[so sánh cùng mức đáp ứng](week8_comparison.md) và
[xác nhận Docker tuần 11](week11_docker.md). Mục môi trường sạch được
kiểm tra trong phạm vi container Linux đóng gói: build, health,
kiểm tra số liệu, sinh viên mở UI/tải JSON; chưa thử máy vật lý thứ
hai hoặc hosting. README đã tổng hợp; bốn ảnh và JSON thực tế đã được
đọc/đối chiếu, chốt checklist tuần 11 ngày 30/11/2026; xem
[biên bản ảnh demo](week11_walkthrough.md#biên-bản-nghiệm-thu-ngày-30112026).
Quy tắc tự chọn/dự phòng có hiệu quả vẫn chưa hoàn tất.
Ngưỡng tốc độ phản hồi, phần cứng nghiệm thu và thời gian huấn luyện
chấp nhận được chưa chốt; cần đo trên môi trường thực tế của sinh viên.

## 3. Vai trò của PyTorch và các mô hình

**Giữ PyTorch là ứng viên cần thử để cải thiện sản phẩm.** Sinh viên
muốn làm nếu nó giúp hiệu quả tăng; không tự bỏ chỉ vì tuần 7 được ghi
là tùy chọn. Tuần 7 triển khai thử nghiệm có kiểm soát, dùng lại dữ liệu,
khung đánh giá và MLflow, rồi mới quyết định mức đầu tư và tích hợp.

Đánh giá mô hình học sâu cùng LightGBM/baseline trên dữ liệu và điều
kiện tương đương. Xem pinball loss, sai số, chất lượng phân vị và tác
động tới chi phí–mức đáp ứng trong mô phỏng; đồng thời đo thời gian học,
suy luận, khả năng chạy ổn và công sức tích hợp. Cải thiện một chỉ số
dự báo chưa tự động chứng minh đề xuất đặt hàng tốt hơn.

Nếu PyTorch cải thiện những tiêu chí hữu ích cho sản phẩm với chi phí
vận hành phù hợp, tích hợp và báo số đo cụ thể. Nếu chưa có lợi ích,
ghi lại kết quả và dùng mô hình phù hợp hơn; bảo vệ thời gian hoàn
thiện sản phẩm. Chưa có kết quả để khẳng định PyTorch sẽ cải thiện.

Phân vị là thành phần quan trọng của đề tài. Sản phẩm có thể so sánh
và lựa chọn giữa các chính sách theo tiêu chí đã kiểm tra, thay vì mặc
định mọi sản phẩm đều phải dùng cùng một chính sách. Quy tắc lựa chọn
phải dựa trên thông tin sẵn có tại thời điểm quyết định; chọn cách có
chi phí thực tế thấp nhất sau khi đã nhìn thấy nhu cầu tương lai chỉ
là đối chiếu hậu kiểm, không phải năng lực khuyến nghị của sản phẩm.

## 4. Khung 12 tuần và điều chỉnh ưu tiên

Giữ khung của `do_an_3_tien_do.md` do sinh viên cung cấp; bản nguồn ở
`D:\Downloads\do_an_3_tien_do.md` tại thời điểm cập nhật. File này ghi
định hướng và ưu tiên mới cho phần còn lại, không thay lịch sử kết quả.

- **Tuần 1–6:** giữ nội dung đã hoàn thành: dữ liệu, baseline, LightGBM,
  phân vị, simulator và bảng chi phí. Tuần 6 đã xác nhận và commit;
  xem [báo cáo tuần 6](../reports/week6_inventory_costs.md).
- **Tuần 7:** thử PyTorch có kiểm soát; so sánh công bằng và tìm nguyên
  nhân chất lượng dự báo/đặt hàng chưa tốt. Chốt đầu vào/đầu ra cần để
  ghép mô hình vào sản phẩm. Chưa mặc định chọn PyTorch trước kết quả.
- **Tuần 8 — Mốc 2:** ghép mô hình, trạng thái kho, chính sách và mô
  phỏng thành một luồng; dựng demo Streamlit tối thiểu cho luồng này.
  Kiểm tra đề xuất theo từng sản phẩm và so sánh mức đáp ứng thực tế.
  Bản demo sớm là bổ sung ưu tiên, không đợi tới tuần 11 mới bắt đầu UI.
- **Tuần 9:** phân tích các kịch bản chi phí, thời gian chờ và mức đáp
  ứng; dùng kết quả để biết hệ thống phù hợp trong điều kiện nào và
  thiết kế cảnh báo/giới hạn sử dụng. Chỉ nhân chung tỷ lệ lưu kho khi
  các yếu tố khác cố định sẽ không đổi thứ hạng chi phí; cần ghi rõ.
- **Tuần 10 — Mốc 3:** phân tích lỗi và cải thiện dựa trên validation;
  đóng băng cấu hình/quy tắc rồi đánh giá test tồn kho chính theo kế
  hoạch đã chốt. Khóa kết quả, kiểm tra tái tạo và các ca lỗi quan trọng
  của sản phẩm. Không dùng kết quả test để tiếp tục chọn tham số.
- **Tuần 11:** hoàn thiện trải nghiệm, xử lý lỗi, đóng gói Docker,
  README, kiểm tra môi trường sạch và chuẩn bị bằng chứng demo.
- **Tuần 12:** hoàn thiện báo cáo/slide, tập thuyết trình và dành thời
  gian dự phòng; trình bày rõ sản phẩm, lợi ích đo được và giới hạn.

Mô phỏng/đánh giá phát triển ở tuần 7–9 dùng validation. Việc đánh giá
test tồn kho chính sau đóng băng ở tuần 10 là ưu tiên cập nhật; các tài
liệu tuần 6 có thể còn ghi dự kiến test ở tuần 8. Một số kết quả test
dự báo đã được xem ở các tuần trước và có báo cáo riêng; không mô tả
toàn bộ test của dự án là chưa từng được sử dụng.

Khung 12 tuần phù hợp với các đầu ra này; chưa phải bảo đảm hoàn thành
đúng hạn. File gốc giả định 10–15 giờ/tuần, không phải số giờ thực tế đã
được sinh viên xác nhận; ngày nộp chính thức vẫn chưa được cung cấp.
Khi thiếu thời gian, giới hạn thử nghiệm mô hình trước, giữ luồng sản
phẩm cốt lõi, baseline công bằng, simulator đúng và đánh giá bằng chi phí.

## 5. Bằng chứng hiệu quả và phạm vi cam kết

Đo hiệu quả sản phẩm bằng chất lượng đề xuất đặt hàng trong mô phỏng,
chi phí cùng mức đáp ứng, số trường hợp có cấu hình hợp lệ và khả năng
sử dụng/tái tạo. Có test hỗ trợ độ tin cậy triển khai; số test không
thay cho bằng chứng hiệu quả đặt hàng hoặc trải nghiệm sử dụng.

Kết quả tuần 6 là mốc xuất phát: trên 270 chuỗi chung tại mục tiêu 95%,
chi phí phân vị cao hơn lịch sử khoảng 6,23% theo giả định cơ sở; mức
đáp ứng thực tế vẫn khác. Trong lưới, phân vị tìm được cấu hình đạt cho
291 chuỗi có nhu cầu, lịch sử 279, cố định 270. Giữ các kết quả này;
cải tiến tiếp theo phải được ghi thành thí nghiệm mới và đo lại.

M5 và simulator phục vụ sản phẩm minh họa hỗ trợ quyết định; chưa phải
hệ thống đã được kiểm chứng trong kho doanh nghiệp. Chi phí, thời gian
chờ và trạng thái đầu có giả định; kết quả mô phỏng không được trình
bày thành tiền tiết kiệm đã đạt ngoài thực tế. Định nghĩa/giả định chi
tiết ở [assumptions.md](assumptions.md).

## 6. Cách cộng tác và báo tiến độ

- Trao đổi bằng tiếng Việt, giải thích nghiệp vụ đơn giản, đánh dấu
  giả định và điểm chưa biết; không bịa số hoặc cam kết mức cải thiện.
- Làm từng đầu mục. Với mục có code: kiểm tra cục bộ, gửi lệnh chạy,
  chờ sinh viên gửi output/xác nhận, rồi commit tiếng Anh trước mục sau.
- Sinh viên báo giảng viên vài tuần một lần theo lịch thực tế. Chuẩn
  bị mốc báo cáo bằng demo chạy được, số đo và vướng mắc; không tự đặt
  lịch báo hằng tuần hoặc tự gửi thông tin cho giảng viên.
- Bảo đảm các tuần sau bám mục tiêu sản phẩm này. Chỉ chuyển trọng tâm
  sang nghiên cứu thuần túy hoặc đổi phạm vi khi sinh viên yêu cầu.
