# Tuần 8 — Tiến độ ghép mô hình và demo

**Mục 1 đã commit `3c4735d`, mục 2 commit `5239573`;
mục 3 commit `0343c1c`, mục 4 commit `c66f0c6`;
mục 5 đã được sinh viên xác nhận; tiếp theo là Streamlit.**

Đã có phần nền tuần 1–7: tập con 297 chuỗi FOODS tại CA_3/TX_2/WI_1,
baseline, LightGBM ngày/phân vị tổng, GRU ngày, ba chính sách, simulator,
hàm chi phí và kết quả validation. Quyết định tuần 7 giữ LightGBM
cho demo ban đầu; GRU để đối chiếu, chưa làm backend đặt hàng.

## Mục 1 — Xuất và nạp dự báo

Bundle tham chiếu:
[`babcdaa30ee24d699f31d567fc83f8c7`](demo/forecast_bundles/babcdaa30ee24d699f31d567fc83f8c7/manifest.json).
Nguồn ghim và lệnh ở [hướng dẫn tuần 8](../docs/week8_integration.md).

- LightGBM ngày: 49.896 dòng, SHA-256
  `c5ceb1afbddf76b317e7540f72237a3afe275734855630aa4b43be27f8a674f8`.
- GRU ngày: 49.896 dòng, SHA-256
  `b9112715209760bd129d1b8318f910d42bdf1eaac908e526374bce44a0db4f2a`.
- LightGBM tổng: 199.584 dòng, SHA-256
  `e49510a34d89f27b3d70e7ca17fa6fe51997900d4538c41ebc135b6e0be80341`.

Cả 297 chuỗi đủ khóa; ngày phát hành chung cho lựa chọn demo là
d_1633/1661/1689/1717/1745. Chỉ hỗ trợ L=3, số ngày bù 1/3/7, các
phân vị tổng 0,50/0,90/0,95 theo artifact hiện có. Đây là giới hạn
triển khai ban đầu và giả định vận hành, chưa là cấu hình tối ưu.

Đã kiểm tra nguồn FINISHED/validation-only, checksum dữ liệu và
artifact, LightGBM trong bảng so sánh khớp nguồn gốc, mốc học không
vượt mốc phát hành, đủ khóa/ngày và phép hậu xử lý raw. File tổng
khớp từng byte nguồn; hai file ngày giữ nguyên các giá trị khi chuyển
từ CSV sang Parquet. Gói không chứa nhãn nhu cầu hoặc cấu hình chính
sách chọn bằng toàn bộ validation. Nạp lại không cần MLflow/PyTorch.

Kiểm thử mới **41 passed**; Ruff đạt. Toàn repo **538 passed, 2 warnings
in 121.21s**. Sau lần bổ sung kiểm tra cấu trúc manifest, 41 tests liên
quan chạy lại đạt trong 6,35 giây. Hai cảnh báo khi chạy toàn repo là
deprecation SQLAlchemy trong MLflow và quyền ghi cache pytest trong
sandbox; kiểm thử không thất bại.

Các ca kiểm tra gồm thiếu/trùng khóa, sai ngày/cutoff/horizon, NaN/Inf,
sai biến đổi phân vị/cờ sửa, nguồn failed/deleted/test, sai checksum,
thiếu file, sai số dòng và kịch bản không có dự báo. Vòng xuất/nạp
kiểm tra không ghi đè nguồn hoặc lần xuất trước; dữ liệu trả cho một
lựa chọn có mốc chính xác và là bản sao, không dùng dự báo của ngày khác.

Sinh viên gửi bundle
[`9c94cca2343a4e209d031079f5c34766`](demo/forecast_bundles/9c94cca2343a4e209d031079f5c34766/manifest.json).
Ba file dự báo khớp từng byte tham chiếu, manifest chỉ khác mã bundle.
Kiểm thử sinh viên: **41 passed in 5.06s**, toàn repo **538 passed,
1 warning in 55.05s**; cảnh báo deprecation MLflow đã biết. Mục 1 được
xác nhận; commit tiếng Anh trước khi ghép quyết định và mô phỏng.

Mục 1 đã commit `3c4735d`: `Export verified forecast bundles for the inventory demo`.

## Mục 2 — Quyết định cuối ngày và chạy ba chính sách

Tham chiếu
[`76d2f5f528064bd68554ec2eefc5993e`](simulation/week8_planning/76d2f5f528064bd68554ec2eefc5993e/run_info.json).
[Cấu hình và lệnh xác nhận](../docs/week8_planning.md).

Một chuỗi demo `FOODS_2_148_WI_1_evaluation`, tồn cuối d_1633 là **5**,
**4** đơn vị đang về d_1635. Đây là **đầu vào giả định**; M5 không có
trạng thái kho thật. Cấu hình W=56, k=1, cover=7, q tổng 0,95, scale=1,
L=3 công bố trước, không chọn theo chi phí của lần chạy này.

Vị thế ban đầu 9. Nhánh cố định dùng r=6/Q=7 tính từ train; lịch sử
dùng s=5/S=11 tại d_1633; hai cách chưa đặt. Phân vị tổng dùng
s=15/S=24 nên đặt **15**, đến d_1636. Nhập hàng đang về có tác động
trực tiếp tới lượng đặt: phải bù từ vị thế 9, không chỉ từ tồn 5.

Mô phỏng ba cách từ d_1634–d_1661: **84 dòng nhật ký**, **87 quyết định**
(kể cả quyết định ban đầu). Cùng nhu cầu 21, đáp ứng 21, bán mất 0,
unit fill rate 100% và đạt mục tiêu 95% trong kịch bản này. Chi phí
cố định/lịch sử/phân vị lần lượt **0,318663013699 / 0,284887671233 /
0,599145205479 USD**. Chỉ có chi phí lưu kho vì phí đặt giả định bằng 0;
giá đại diện 2,68 USD tại d_1605, tỷ lệ 20%/năm, 365 ngày/năm.

Các số này kiểm tra luồng ghép trên một đầu vào, không đại diện cho
297 chuỗi hoặc một chính sách tự chọn đã được kiểm chứng. Không thay
cho so sánh mức đáp ứng thực tế ở mục 3 hay kết quả nghiên cứu chính.

Đã đối chiếu độc lập mọi nhận hàng/pipeline, ngưỡng thống kê và phân
vị, mức chi phí và checksum snapshot; đơn ban đầu chỉ xuất hiện một
lần. Tests có ca tính tay, đóng cửa vẫn nhận hàng, qua mốc refit,
pipeline trùng ngày, phí đặt dương, no-demand, đầu vào lỗi/thiếu dữ liệu
và đổi tương lai không đổi quyết định trước đó. **33 tests mới đạt**,
Ruff đạt; toàn repo **571 passed, 2 warnings in 90.29s**. Cảnh báo cũ
MLflow và cache pytest trong sandbox, không có lỗi kiểm thử.

`evaluate_inventory` giữ phạm vi t+1..cuối. Phí đặt đầu tiên tại t
được ghi riêng, cộng trong `decision_and_future_total_cost`; không
bỏ sót phí đầu hoặc tính thêm phí cho pipeline có trước yêu cầu.
Artifact lưu code/cấu hình/manifest thực dùng và checksum; mỗi lần
chạy là thư mục mới, không ghi đè nguồn hay lịch sử.

Run sinh viên
[`1cd78628bb794db5988970ed41351af3`](simulation/week8_planning/1cd78628bb794db5988970ed41351af3/run_info.json)
khớp ba file kết quả và toàn bộ snapshot theo từng byte; metadata chỉ
khác run_id. 33 tests mới đạt trong 4,73 giây; toàn repo **571 passed,
1 warning in 55.72s**, cảnh báo MLflow đã biết. Mục 2 đã xác nhận.

Mục 2 commit `5239573`: `Integrate causal replenishment decisions with inventory replay`.

## Mục 3 — So chi phí ở cùng mức đáp ứng thực tế

Run tham chiếu
[`576755e2d60e4b96ae793d32c96ee00c`](simulation/week8_service_matching/576755e2d60e4b96ae793d32c96ee00c/run_info.json),
[giao thức/lệnh xác nhận](../docs/week8_matching.md).

Tái dùng lưới ứng viên validation tuần 6, mục tiêu 95%. Quy tắc ghép
được công bố trước: ưu tiên cận mức đáp ứng chung thấp nhất đạt mục
tiêu, rồi chi phí thấp nhất của từng cách trong đoạn chung. Phần chính
đòi cùng F nguyên/cùng D ở ba cách; dung sai 0,005 chỉ là bổ sung.

**Ghép đúng 264/297 chuỗi**; 21 chưa đủ cách có cấu hình đạt mục tiêu,
6 chưa tìm được cùng service trong lưới, 6 không có nhu cầu. Trung
bình đều mức đáp ứng của ba cách cùng **97,783363%**. Chi phí trung
bình USD/chuỗi/cả 168 ngày, theo thứ tự cố định/lịch sử/phân vị:
**3,363218 / 3,498021 / 3,689457**. Phân vị cao hơn lịch sử **5,47%**,
cao hơn cố định **9,70%** theo tổng chi phí trong nhóm chung.

So từng chuỗi với lịch sử: phân vị rẻ hơn 124, bằng 3, đắt hơn 137.
Với cố định: rẻ hơn 98, bằng 3, đắt hơn 163. Kết quả chưa cho lợi thế
chi phí tổng của nhánh phân vị theo quy tắc/lưới này. Không kết luận
mọi chuỗi đều kém hoặc mọi cấu hình ở mức phục vụ khác đều như vậy.

Dung sai **0,5 điểm phần trăm** ghép được 269; 21 chưa đủ đạt, 1 chưa
có đoạn chung, 6 không nhu cầu. Chênh lớn nhất đúng 0,5 điểm phần trăm;
phần này **không có service hoàn toàn bằng nhau**. Không so trực tiếp
trung bình nhóm 269 với nhóm 264 để quy thành hiệu ứng dung sai. JSON
có thêm phần dung sai trên cùng 264 chuỗi của phần chính.

Giữ nguyên giả định tuần 6: L=3, cùng tồn đầu từ train/pipeline rỗng,
20%/năm, giá bán tại d_1605 làm giá trị hàng đại diện, phí đặt 0 nên
chi phí chỉ là lưu kho. Đây là **đối chiếu hậu kiểm trên validation**
đã dùng phát triển; chưa là khuyến nghị sinh ra trước khi biết cả kỳ,
chưa là test độc lập. Nhóm ghép có thể thiên về chuỗi dễ ghép. Lựa
chọn này không được tự động đưa vào backend đề xuất của mục 2.

Đã kiểm tra độc lập toàn bộ khả năng ghép mức đáp ứng, 533 bộ ba thành
công qua hai dung sai, cận chung và lựa chọn min trong đoạn. Đủ 1.782
dòng cấu hình/trạng thái và 594 dòng trạng thái chuỗi/dung sai, giữ
cả trường hợp không so được. Hash nguồn và output/snapshot khớp.
25 tests mới và Ruff đạt; toàn repo **596 passed, 2 warnings in 104.57s**.

Run sinh viên
[`e096f815d616436290d860909d7f536f`](simulation/week8_service_matching/e096f815d616436290d860909d7f536f/run_info.json)
khớp ba file kết quả/snapshot từng byte; metadata chỉ khác run_id.
25 tests mới đạt (4,09 giây), toàn repo **596 passed, 1 warning in
75.70s**, cảnh báo MLflow đã biết. Mục 3 đã xác nhận, commit trước mục 4.

Mục 3 commit `0343c1c`: `Compare inventory costs at matched attained service levels`.

## Mục 4 — Kiểm tra ba sản phẩm qua hình và nhật ký

Run tham chiếu
[`79d264eeb15c4775ad01583e1a901d45`](simulation/week8_inventory_review/79d264eeb15c4775ad01583e1a901d45/run_info.json),
[báo cáo HTML](simulation/week8_inventory_review/79d264eeb15c4775ad01583e1a901d45/report.html),
[hướng dẫn và tính tay](../docs/week8_inventory_review.md).

Chọn thấp/giữa/cao bằng 56 ngày train tại ba cửa hàng trước khi xem
kết quả mới, giữ ba ví dụ kể cả khi hai chuỗi không có nhu cầu mô
phỏng. Tồn/pipeline khởi tạo là giả định từ train, không phải số tồn
thật của M5. Cùng tham số W=56/k=1/cover=7/q tổng 0,95/scale=1/L=3;
chạy 28 ngày d_1634–d_1661, không huấn luyện mô hình.

- FOODS_1_105_WI_1: không nhu cầu mô phỏng; ba cách đặt 1/1/5 rồi giữ
  hàng trong kỳ. Cố định/lịch sử có mức bù tối thiểu 1; nhánh phân vị
  có dự báo tổng dương. Giữ fill rate và target_met null.
- FOODS_3_493_TX_2: train gần đây 0,714286/ngày nhưng kỳ này không có
  nhu cầu mô phỏng. Nhận 3 hàng cũ, tồn 10→13; không đặt mới ở cả ba.
- FOODS_3_090_CA_3: nhu cầu 3155, cố định đáp ứng3128/mất27; hai cách
  còn lại đủ3155. Tồn trung bình 406,357 / 660,714 / 1077 đơn vị;
  phân vị có đợt nhận lớn và giữ đệm cao. Không coi đây là so sánh chi
  phí ở cùng service hoặc nhóm đại diện.

Đã xem đủ ba hình, nhãn Việt/ngày/đơn vị và giả định rõ, chung trục
tung giữa ba cách theo từng hàng. Hình nhu cầu 0 được ghi rõ, không
vẽ như dữ liệu thiếu. Các đợt nhận và biến động tồn khớp sự kiện CSV.
Biên bản với hash PNG ở
[visual_review.json](simulation/week8_inventory_review/visual_review.json).

Dựng lại độc lập pipeline, nhận hàng, số lượng đáp ứng/thiếu/tồn và
quyết định mỗi ngày: **252 dòng đạt**, **261 quyết định**, **9 ví dụ**
để tính tay. Ví dụ phân vị tại d_1638: 586+0 ≤1155, đặt2455−586=1869,
về d_1641. Giữ quy tắc min-gap và không đặt lại đơn tại t.

17 tests mới và Ruff đạt; toàn repo **613 passed, 2 warnings in 83.39s**.
Sau chỉnh trình bày hình và ghép bảng, đã chạy lại lệnh xuất và xem
cả ba PNG cuối; không có cảnh báo concat mới. Cờ manual review lúc
xuất được giữ nguyên, việc xem thực tế ghi trong biên bản riêng.

Run sinh viên
[`05f34781b07d4c55af54359505f9cc0d`](simulation/week8_inventory_review/05f34781b07d4c55af54359505f9cc0d/run_info.json)
khớp mọi CSV/JSON/HTML, ba PNG và snapshot từng byte; metadata chỉ khác
run_id. Sinh viên đã xem hình, xác nhận trong hội thoại. 17 tests mới
đạt (3,48 giây), toàn repo **613 passed, 1 warning in 79.53s**; cảnh báo
MLflow đã biết. Mục 4 đã xác nhận; commit trước khi làm mục 5.

Mục 4 commit `c66f0c6`: `Review inventory decisions with train-selected diagnostic cases`.

## Mục 5 — Bảng tổng hợp từ nguồn đã xác nhận

Run tham chiếu
[`4b355c9d6efa445e98e8366bfd30aefb`](simulation/week8_comparison/4b355c9d6efa445e98e8366bfd30aefb/run_info.json),
[báo cáo HTML](simulation/week8_comparison/4b355c9d6efa445e98e8366bfd30aefb/report.html),
[hướng dẫn xác nhận](../docs/week8_comparison.md).

Nguồn ghép service mục 3 và review mục 4 đều dùng run sinh viên đã
xác nhận. Tái tính tổng hợp từ bảng lựa chọn và đối chiếu JSON nguồn,
không mở lưới, học/chạy mô phỏng mới hoặc đọc nhãn test.

Đã xuất bốn CSV: bảng chi phí 9 dòng (ba cách × ba phần), độ bao phủ
8 dòng, ghép cặp 6 dòng, trạng thái rộng từng chuỗi 594 dòng. Bốn
bảng HTML cùng giải thích tiếng Việt cho phần ghép đúng, phần dung
sai và phần dung sai trên nhóm cố định, giữ đủ lý do không so được.
Liên kết tới hình/nhật ký mục 4 nhưng không gộp các ví dụ 28 ngày vào
chi phí 168 ngày. Giữ số đầy đủ ở CSV, chỉ định dạng trong HTML.

Phần chính vẫn 264 chuỗi chung, service trung bình 97,783363% và gộp
theo lượng 98,999898%, giống nhau giữa ba cách. Chi phí trung bình
3,363218 / 3,498021 / 3,689457 USD/chuỗi/168 ngày; các kết quả mục 3
không thay đổi. Chưa có dòng chi phí GRU vì GRU chỉ xuất phân vị ngày,
không có phân vị tổng; không nhân bản hai baseline thành cặp mô hình giả.

Giả định/giới hạn vẫn giữ: L=3, lưu kho 20%/năm, giá bán đại diện giá
trị hàng, phí đặt 0, chỉ chi phí lưu kho; đối chiếu hậu kiểm validation
trong lưới, chưa là test độc lập hay khuyến nghị trước kỳ. Giữ cùng
nhóm chuỗi vẫn chưa nghĩa mức đáp ứng giữ nguyên khi đổi dung sai.

Đã kiểm tra nguồn, checksum, số dòng/cột và liên kết bốn bảng HTML;
giữ null cho trường hợp không so được. 15 tests mới và Ruff đạt;
toàn repo **628 passed, 2 warnings in 96.98s**.

## Sinh viên xác nhận mục 5

Run sinh viên
[`daceb4362aa04535ac455b88df36a966`](simulation/week8_comparison/daceb4362aa04535ac455b88df36a966/run_info.json)
khớp bốn CSV/HTML/snapshot từng byte; metadata chỉ khác run_id. 15 tests
mới đạt (4,25 giây), toàn repo **628 passed, 1 warning in 79.41s**,
cảnh báo MLflow đã biết. Ngày 23/11/2026, mục 5 được xác nhận.

Mục 5 commit `938fecc`: `Export consolidated inventory comparison tables for week 8`.

## Mục 6 — Demo Streamlit tối thiểu, đã xác nhận

[Ứng dụng](../app/streamlit_app.py) nối nguồn đã chuẩn bị với planner
và replay mục 2: chọn cửa hàng/sản phẩm/ngày, xem dự báo, nhập tồn
cuối ngày và nhiều đơn đang về, nhận ba đề xuất/ngày về/giải thích,
xem bảng chi phí–đáp ứng, biểu đồ và tải nhật ký. Không tự chọn cách
rẻ nhất bằng nhu cầu tương lai. Bảng hậu kiểm mục 5 ở tab riêng,
giữ số liệu và phạm vi 168 ngày.

Giữ LightGBM tổng cho đặt hàng, GRU chỉ so dự báo ngày. Chỉ mở các
mốc/kịch bản đã có dữ liệu, không huấn luyện trong demo; hash nguồn
được kiểm tra khi nạp, cache theo file. Không ghi kết quả mới đè
lịch sử. Chi phí và trạng thái kho đầu vẫn là giả định đã công bố.

26 tests mới đạt (11,89 giây), Ruff/pip check đạt; máy chủ trả HTTP
200. Ví dụ mặc định tái tạo lượng đặt 0/0/15 và chi phí mục 2;
kiểm tra thay nhãn tương lai không đổi đề xuất ban đầu, báo lỗi
đầu vào và không dùng nhãn test. Các phiên bản cũ của môi trường
được giữ nguyên khi bổ sung Streamlit và phụ thuộc còn thiếu.
Toàn repo **654 passed, 1 warning in 99.07s**; cảnh báo deprecation
MLflow đã biết. Không đổi thuật toán planner hoặc artifact cũ.

Ở lần kiểm tra cục bộ trước khi sinh viên xác nhận, agent chưa xem
giao diện bằng mắt: browser host không khả dụng, công cụ desktop bị
dừng vì không xác định được URL đủ tin cậy. Không có ảnh chụp UI;
khi đó chờ sinh viên thử các ca trong
[hướng dẫn mục 6](../docs/week8_streamlit.md) và xác nhận trước commit.
Thời gian đề xuất/replay hiển thị tại từng lần chạy;
chưa đo độ trễ thao tác toàn luồng trong trình duyệt.

Ngày 24/11/2026, sinh viên gửi output cài thư viện thành công,
**26 passed in 21.60s**, toàn repo **654 passed, 1 warning in 67.91s**;
cảnh báo MLflow cũ. Sinh viên xác nhận đã xem được giao diện và yêu
cầu commit mục 6 rồi làm mục 7. Biên bản ở
[student_confirmation.json](demo/week8_streamlit/student_confirmation.json).
Xác nhận này không tự bao gồm mọi ca thủ công hoặc kiểm tra trực quan
do agent thực hiện. Phần triển khai demo tối thiểu đã xác nhận;
phần gửi báo cáo và xin phản hồi giảng viên còn lại ở mục 7.

Mục 6 commit `ff7dfcc`: `Add the validated Streamlit inventory planning demo`.

## Mục 7 — Chuẩn bị báo cáo Mốc 2

Đã soạn [báo cáo cho giảng viên](week8_milestone2.md) và
[kịch bản demo/theo dõi phản hồi](../docs/week8_milestone2.md). Nội
dung giữ số liệu mục 3/5 và ví dụ mục 2/6, nêu rõ hai phạm vi khác
nhau, giả định cơ sở và giới hạn; không tạo kết quả mới. Câu hỏi xin
góp ý tập trung vào so cùng service, kịch bản độ nhạy, ưu tiên cải
tiến và tiêu chí demo. Checklist sản phẩm cập nhật các phần đã có
bằng chứng, giữ mở quy tắc lựa chọn/dự phòng và môi trường sạch.

Phần chuẩn bị mục 7 đã hoàn tất. **Chưa ghi nhận sinh viên đã gửi/
trình bày hoặc có phản hồi giảng viên**; cần sinh viên thực hiện và
bổ sung sau. Chưa đóng toàn bộ bước giao tiếp Mốc 2 hoặc triển khai
tuần 9. Chỉ thay tài liệu, không chạy lại mô hình, simulator hoặc
bộ kiểm thử phần mềm khi không có thay đổi code.

Đã đối chiếu số liệu báo cáo với nguồn mục 5 đã kiểm tra checksum;
biên bản mục 6 khớp hash chín file nguồn. 100 liên kết nội bộ trong
tám tài liệu liên quan trỏ tới file có thật; kiểm tra UTF-8, code
fence và `git diff --check` đạt.
