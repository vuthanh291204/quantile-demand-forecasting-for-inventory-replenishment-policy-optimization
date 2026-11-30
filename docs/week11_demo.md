# Tuần 11 — Hoàn thiện demo và đóng gói

Ngày bắt đầu rà soát: 28/11/2026. Nguồn kế hoạch là mục tuần 11 trong
`D:\Downloads\do_an_3_tien_do.md`, đọc cùng
[mục tiêu sản phẩm](project_objectives.md), [giả định](assumptions.md)
và [bàn giao tuần 10](week10_closeout.md). Không sửa file tiến độ nguồn.

## Điểm xuất phát đã đối chiếu

- Có 297 chuỗi FOODS: CA_3, TX_2, WI_1, mỗi cửa hàng 99 chuỗi;
  danh sách ở `configs/subset_ids.csv`. `subset_long.parquet` hiện có
  576.477 dòng. Các cột nhóm EDA dùng thống kê cả kỳ không dùng để chọn
  chính sách trong demo. Cách chọn tập con ban đầu có nhìn cả kỳ là giới
  hạn đã ghi nhận, không mô tả đây là tập con chọn thuần từ train.
- Train d_1–d_1605, validation d_1606–d_1773, test d_1774–d_1941.
  Baseline, LightGBM ngày/phân vị/tổng nhu cầu, GRU ngày, simulator,
  hiệu chỉnh validation và phân tích độ nhạy đã có code và báo cáo.
- Demo tuần 8 đã được sinh viên mở/xem, ghép dự báo → trạng thái kho
  → ba cách đặt hàng → mô phỏng → tải kết quả. Không xây lại từ đầu.
- Thí nghiệm tuần 10 đã khóa tại tag `v1.0-experiments`, commit
  `5a54a17`; test chính dùng mã `2236da6`, run sinh viên
  `f7b92cd5328643a7a806b13fd0d3b2c4`. Không sửa snapshot, seal hay kết
  quả lịch sử khi hoàn thiện sản phẩm.
- [Kết luận cuối](../reports/week10_final_conclusions.md): chưa chứng
  minh giảm chi phí ổn định ở cùng đáp ứng trên toàn tập. Hai trial tự
  chọn/biên đáp ứng chưa đạt cổng. GRU là ứng viên đã thử, chỉ có dự báo
  ngày; chưa thay LightGBM tổng trong backend đặt hàng.

## Thứ tự thực hiện theo file tiến độ

1. **Bố cục màn hình:** mô tả dưới đây, kế thừa demo hiện có. Đã ghi
   bản thiết kế; sinh viên xác nhận mở/xem được giao diện ngày 28/11/2026.
2. **Hoàn thiện demo Streamlit:** lượng đặt là phương án minh họa;
   trạng thái xem xét thủ công; đối chiếu mức đáp ứng rõ ràng; tải JSON
   giữ cả phạm vi và trạng thái. Kiểm tra cục bộ đạt; sinh viên xác nhận
   hai bộ test và mở được UI. Đã commit mục 1–2 tại `5be1b38`.
3. **FastAPI nếu cần:** hiện chưa cần cho demo chạy cục bộ, vì
   `app/service.py` đã tách phép tính khỏi UI, không có yêu cầu client
   thứ hai. Đây là lựa chọn triển khai hiện tại; không đánh dấu đã làm API.
4. **Docker và máy sạch:** sinh viên đã chạy được Engine Linux và
   `hello-world`; build image demo và kiểm tra dữ liệu/kết quả trên
   Linux/Python 3.12.16 đã đạt. Ngày 29/11/2026 sinh viên xác nhận
   health/script/UI/tải JSON của container; image ID khớp bản build.
   Chốt mục Docker trong phạm vi môi trường Linux đóng gói cục bộ;
   xem [hướng dẫn và bằng chứng](week11_docker.md). Chưa thử máy vật
   lý thứ hai hoặc hosting. Bộ lock nghiên cứu Windows giữ nguyên.
5. **Nhãn dữ liệu/giả định và README:** demo đã có nhãn, mục 2 làm rõ
   cách đọc. README đã được tổng hợp ngày 29/11/2026: cài/chạy,
   dữ liệu/nguồn ghim, tái tạo nghiên cứu và bằng chứng container.
6. **Ảnh/video và bằng chứng demo:** đã đọc và chấp nhận đủ bốn ảnh
   thật: phạm vi/dự báo, hai ảnh mặc định, một ảnh gộp bảng/cảnh báo
   ca tồn 0. Đáp ứng mặc định 21/21, ca tồn 0 là 19 / 18 / 19 trên
   nhu cầu 21, cảnh báo và chi phí đọc được. JSON mặc định đã kiểm
   tra khớp request/kết quả container, giữ phạm vi validation và từ
   chối tự chọn. **Chốt mục này ngày 30/11/2026**; xem
   [biên bản và file bằng chứng](week11_walkthrough.md#biên-bản-nghiệm-thu-ngày-30112026).

**Checklist tuần 11 đã hoàn tất trong phạm vi demo cục bộ bằng Docker.**
FastAPI riêng là mục tùy chọn hiện chưa cần. Bộ tự chọn/dự phòng có
hiệu quả vẫn là giới hạn chưa đạt của sản phẩm; không thay kết luận
nghiên cứu đã khóa. Bàn giao sang tuần 12 để hoàn thiện báo cáo/slide,
trình bày đúng số đo và giới hạn. Các phần ghi nhận bên dưới giữ mốc
lịch sử kiểm tra, không thay cho trạng thái chốt hiện tại này.

Với mỗi mục có code: kiểm tra cục bộ → gửi lệnh → sinh viên gửi output
và xác nhận → commit tiếng Anh → mới làm mục tiếp theo. Mục 1 là tài liệu
bố cục; làm cùng mục 2 để có bản chạy được cho sinh viên xem.

## Mục 1 — Bố cục màn hình

Thanh bên chọn cửa hàng, sản phẩm và ngày quyết định trong đúng phạm vi
có dự báo. Hiển thị thời gian chờ cố định 3 ngày và vai trò mô hình.
Không mở thanh trượt L/chi phí cho kịch bản backend chưa hỗ trợ.

Đầu trang ghi rõ demo M5 trên validation, có hướng dẫn ngắn và phân biệt
dữ liệu bán hàng với các đầu vào kho giả định. Tab **Lập kế hoạch** có
bốn khối theo thứ tự:

1. **Dự báo:** sản phẩm/cửa hàng/ngày đang chọn; biểu đồ phân vị ngày.
   GRU chỉ để đối chiếu biểu đồ. Đặt hàng vẫn dùng LightGBM phân vị tổng
   riêng; không cộng phân vị từng ngày. Giữ cảnh báo đảo thứ tự phân vị.
2. **Trạng thái kho và kịch bản:** tồn cuối ngày; bảng hàng đang về;
   số ngày dự trữ thêm 1/3/7; q tổng 0,50/0,90/0,95; thanh trượt mô
   phỏng 1–28 ngày; nút **Đề xuất và mô phỏng**. Chi phí, mục tiêu và
   giới hạn được ghi cạnh đầu vào, không tự suy ra từ M5.
3. **Ba phương án tại ngày quyết định:** ba thẻ lượng đặt, ngày hàng
   về và lý do. Ghi **Cần xem xét thủ công**; không tự chọn chính sách
   và không gọi lượng đặt này là đã bảo đảm đạt mục tiêu. Chi tiết
   ngưỡng/trạng thái nằm trong phần mở rộng.
4. **Mô phỏng và so sánh:** bảng lượng đáp ứng/thiếu/chi phí; trạng
   thái **Đạt trong mô phỏng**, **Chưa đạt mục tiêu**, **Không có nhu
   cầu**. Phân biệt đúng cùng lượng đáp ứng với chỉ cùng vượt mục tiêu.
   Chọn từng cách để xem biểu đồ, nhật ký; tải CSV/JSON của lần gửi.

Tab **Đối chiếu validation đã xác nhận** vẫn giữ nguồn tuần 8 ghim
sẵn, 168 ngày và nhóm 264 chuỗi ghép đúng. Đây là đối chiếu hậu kiểm
validation, không phải kết quả test tuần 10 hoặc bộ chọn cho đầu vào
hiện tại. Kết luận cuối tuần 10 nằm ở tài liệu liên kết phía trên.

## Mục 2 — Quy tắc hiển thị và xem xét thủ công

- Tính ba lượng đặt từ quá khứ/dự báo đúng mốc trước; replay chỉ để xem
  kết quả với nhu cầu validation. Không đưa kết quả replay trở lại bộ
  chọn hoặc sửa cấu hình thí nghiệm đã khóa.
- Mọi lần chạy hiện đều có `selection_status=manual_review_required`,
  `selected_policy=null`, lý do `automatic_selection_not_validated`.
  Đây là **từ chối tự chọn**, không là thuật toán dự phòng đã chứng minh
  tăng hiệu quả. Không tự thay bằng lịch sử hoặc cách có tiền thấp nhất.
- So sánh service dùng đúng tổng nhu cầu và lượng đáp ứng nguyên của
  từng đường, không làm tròn tỷ lệ. Cùng vượt 95% có thể vẫn đáp ứng
  khác nhau. Cùng lượng đáp ứng chỉ cho phép đọc chi phí trong lần
  chạy này, không bảo đảm kỳ sau hoặc chứng minh hiệu quả toàn tập.
- Không nhu cầu: tỷ lệ để trống, không ghi 100% hoặc đạt mục tiêu.
  Hụt mục tiêu: giữ nguyên số đo và cảnh báo, không ẩn phương án đó.
- JSON tải xuống kèm đầu vào đã gửi, bundle, `scope=validation_demo`
  và `decision_support`. `test_evaluated=false` chỉ nói về lần demo,
  không có nghĩa dự án chưa chấm test tồn kho chính tuần 10.
- Đổi sản phẩm/ngày hoặc gửi đầu vào lỗi xóa kết quả cũ; đầu vào sửa
  trong form chỉ có hiệu lực khi bấm chạy. Thiếu nguồn báo lỗi, không
  huấn luyện hoặc tự thay dữ liệu. CSV tiếp tục là nhật ký mô phỏng.

Giả định giữ nguyên: doanh số đại diện nhu cầu; tồn/pipeline nhập;
L=3; lưu kho 20%/năm và 365 ngày; giá bán cuối train đại diện giá trị
hàng; phí đặt 0; mục tiêu 95% theo lượng; thiếu hàng mất bán. Chi phí
không gồm mua hàng, lợi nhuận hay phạt thiếu. Chưa nghiệm thu tính năng
tự chọn/dự phòng hiệu quả trong [mục tiêu sản phẩm](project_objectives.md).

## Lệnh và ca sinh viên xác nhận trước commit mục 2

Chạy từ thư mục gốc trong `.venv` hiện tại; không cần huấn luyện hoặc
chạy lại test tồn kho M5. Giữ nguyên các nguồn đã chuẩn bị từ tuần 8.

```powershell
python -m pytest tests/test_streamlit_app.py -q
python -m pytest -q
python -m streamlit run app/streamlit_app.py
```

Các ca cần xem:

1. Mặc định WI_1 / FOODS_2_148 / d_1633: tồn 5, đang về 4 tại d_1635,
   cover 7, q=0,95, replay 28 ngày. Lượng đặt vẫn **0 / 0 / 15**, phân
   vị về d_1636. Ba cách đáp ứng **21/21**, tiền xấp xỉ **0,318663 /
   0,284888 / 0,599145 USD**. Hiện **Cần xem xét thủ công** và **Đạt
   trong mô phỏng**, không tự chọn cách rẻ nhất.
2. WI_1 / FOODS_1_105 / d_1633, 28 ngày: không có nhu cầu, tỷ lệ để
   trống; vẫn yêu cầu xem xét thủ công.
3. WI_1 / FOODS_2_148 / d_1633, tồn 0, các giá trị khác giữ mặc định:
   lượng đáp ứng **19 / 18 / 19** trên nhu cầu 21; giữ ca hụt mục tiêu
   và cảnh báo đáp ứng khác nhau. Có thể xem thêm CA_3 / FOODS_3_090,
   tồn 0, replay 1 ngày để thấy thiếu hàng trước khi đơn mới về; không
   tự tạo phương án thay thế được bảo đảm.
4. Tải JSON: `scope` là `validation_demo`, `selected_policy` trong
   `decision_support` là `null`; đầu vào khớp lần đã bấm chạy. Nhập
   lượng đang về 1,5 rồi gửi: lỗi số nguyên, kết quả cũ được xóa.

Khi xác nhận, sinh viên gửi output hai lệnh pytest và các ca UI đã xem;
chỉ ghi nhận đúng những ca thực sự được xác nhận. Phản hồi ngày
28/11/2026 được lưu ở mục dưới, không suy ra đã thử mọi ca từ việc mở UI.

## Kiểm tra cục bộ ngày 28/11/2026

- `tests/test_streamlit_app.py`: **34 passed in 24.75s**, gồm tám ca
  mới kiểm tra từ chối tự chọn kể cả khi đạt mục tiêu/có cách rẻ hơn,
  service khác nhau, không nhu cầu, UI và phạm vi JSON tải xuống.
- Toàn repo: **834 passed, 1 warning in 201.76s**. Cảnh báo cũ về
  `noload` trong MLflow/SQLAlchemy. Lượt cục bộ thêm
  `-p no:cacheprovider`, không bỏ test. Ruff ba file Python sửa đạt.
- Máy chủ Streamlit 1.67.0 chạy thử riêng tại localhost: health `ok`,
  agent API trả `ready` khi mở/gửi ca mặc định, tồn 0 và không nhu cầu.
  Đối chiếu lượng đặt, lượng đáp ứng, cảnh báo; đọc trực tiếp file JSON
  tải xuống ở ca mặc định/không nhu cầu. Đổi SKU xóa kết quả cũ. Console
  không có lỗi/cảnh báo mới; chỉ có thông báo gợi ý skill MLflow.
  Đã dừng máy chủ dùng kiểm tra; không bật agent API trong cấu hình app.
- [Biên bản kiểm tra và hash code](../reports/demo/week11_demo/local_verification.json).
  Chưa chạy type checker vì môi trường hiện không có `ty`/`mypy`;
  không cài thêm hoặc đổi phụ thuộc ở mục này.

Agent API/AppTest kiểm tra hành vi, chưa xác nhận hình thức giao diện
bằng trình duyệt ở lượt cục bộ này. Xem xác nhận tiếp theo bên dưới;
chưa có bằng chứng máy sạch/Docker, ảnh/video hoặc bộ tự chọn có hiệu quả.

## Xác nhận sinh viên ngày 28/11/2026 và bước kế tiếp

Sinh viên gửi output **34 passed in 17.28s** cho tests demo và **834
passed, 1 warning in 154.13s** cho toàn repo, cùng cảnh báo MLflow/
SQLAlchemy cũ; xác nhận "tôi xem được giao diện rồi". Hash ba file code
và test vẫn khớp biên bản cục bộ; không đổi code sau output này.
[Biên bản xác nhận](../reports/demo/week11_demo/student_confirmation.json)
giữ phạm vi được xác nhận. Chốt mục 1–2 để commit tiếng Anh.

Agent đã tìm được cửa sổ Firefox có tiêu đề demo M5. Kết nối host tab
không khả dụng; yêu cầu truy cập cửa sổ hết thời gian chờ với lỗi
`Computer Use app approval timed out`. Chưa có screenshot hoặc kiểm
tra trực quan của agent. Không coi việc tìm thấy tên cửa sổ, AppTest
hoặc lời xác nhận mở UI là bằng chứng đã xem mọi ca thủ công.

**Mục 3: chưa triển khai FastAPI vì hiện chưa cần.** Streamlit gọi
trực tiếp `app/service.py`; demo không có client thứ hai hoặc yêu cầu
phục vụ tính toán qua HTTP. Việc đóng gói/chạy Streamlit bằng Docker
không đòi API riêng. Chỉ xem lại quyết định nếu có frontend/mobile/
hệ thống khác cần gọi phần tính toán, hoặc yêu cầu vận hành cụ thể.

Theo yêu cầu mới của sinh viên, phần deploy thực hiện theo cách hướng
dẫn và học từng bước: agent chuẩn bị/giải thích file cần thiết; sinh
viên tự chạy lệnh, gửi output và xử lý cùng agent. Chưa tự cài Docker,
đổi WSL/thiết lập máy, build/push image hoặc triển khai lên hosting.
Trình tự: kiểm tra Docker/WSL → đóng gói/chạy cục bộ → kiểm tra môi
trường sạch → chọn hosting nếu cần URL từ xa. Tuần 11 yêu cầu máy
sạch, chưa có yêu cầu bắt buộc một dịch vụ cloud cụ thể.
