# Tuần 8, mục 6 — Demo Streamlit tối thiểu

Mục 5 đã commit `938fecc`. **Mục 6 đã được sinh viên xác nhận ngày
24/11/2026:** cài thư viện, 26 tests riêng và 654 tests toàn dự án
đạt; sinh viên đã xem được giao diện và yêu cầu commit, tiếp tục mục 7.
Commit mục 6: `ff7dfcc` — `Add the validated Streamlit inventory planning demo`.

## Chạy từ thư mục gốc dự án

Trong môi trường `.venv` đang dùng:

```powershell
python -m pip install -r requirements-lock.txt
python -m pytest tests/test_streamlit_app.py -q
python -m pytest -q
python -m streamlit run app/streamlit_app.py
```

Mở URL mà terminal in ra, thường là `http://localhost:8501`.
Giữ terminal chạy trong khi dùng ứng dụng; `Ctrl+C` để dừng.
Không cần mở MLflow, chạy huấn luyện hoặc chuỗi script xuất báo cáo
trước mỗi lần dùng. Streamlit nạp nguồn đã chuẩn bị và giữ trong cache.

Bổ sung `streamlit==1.67.0` và năm phụ thuộc còn thiếu vào hai file
requirements; giữ nguyên tất cả phiên bản cũ của môi trường dự báo.
Đã kiểm tra `pip check` không có xung đột. Khóa phiên bản vẫn dành
cho Windows/Python 3.12/CPU hiện tại; chưa thay kiểm tra môi trường
sạch và Docker ở tuần 11.

## Luồng dùng và ví dụ để xác nhận

1. Chọn cửa hàng, sản phẩm và ngày quyết định ở thanh bên. Mặc định
   `WI_1 / FOODS_2_148 / d_1633`.
2. Xem dự báo ngày. Có thể chuyển LightGBM/GRU để đối chiếu;
   backend đặt hàng vẫn là **LightGBM phân vị tổng**.
3. Giữ ví dụ: tồn cuối ngày **5**, **4** đơn vị đang về **d_1635**,
   cover **7**, q tổng **0,95**, mô phỏng **28** ngày; bấm
   **Đề xuất và mô phỏng**.
4. Ba thẻ lượng đặt lần lượt **0 / 0 / 15**. Đơn phân vị về
   **d_1636**. Nhu cầu mô phỏng **21**, ba cách đáp ứng đủ **21**.
   Chi phí khoảng **0,318663 / 0,284888 / 0,599145 USD**.
5. Chọn từng cách để xem tồn/hàng đang về, nhận/đặt/thiếu theo ngày;
   mở giải thích ngưỡng, nhật ký và tải CSV/JSON nếu cần.
6. Đổi sản phẩm/ngày: kết quả cũ được xóa, cần gửi đầu vào mới.
   Sửa đầu vào trong form rồi bấm chạy lại. Kết quả luôn ghi lại
   đầu vào của lần chạy đã gửi, không coi thay đổi chưa gửi là đã tính.
7. Thử xóa đơn đang về, thêm hai dòng cùng ngày (được cộng lại),
   nhập ngày nhận trước/đúng ngày quyết định (báo lỗi). Khi lỗi,
   kết quả cũ được xóa để tránh dùng nhầm.

Ví dụ trạng thái đặc biệt để xem giao diện:

- `FOODS_1_105_WI_1_evaluation`, d_1633, 28 ngày: không có nhu cầu
  mô phỏng, mức đáp ứng để trống và ghi **Không có nhu cầu**.
- `FOODS_3_090_CA_3_evaluation`, d_1633, tồn 0, mô phỏng 1 ngày:
  xuất cảnh báo **chưa đạt mục tiêu**. Chưa có bộ tự tìm/chọn phương
  án thay thế đã kiểm chứng; không gọi cấu hình đó là khuyến nghị đạt.
- Tab **Đối chiếu validation đã xác nhận** → chọn nạp bảng: phần
  ghép đúng giữ **264/297** chuỗi và số liệu mục 5. Đây là kết quả
  **168 ngày**, không gộp vào lần mô phỏng tùy chọn trong tab lập kế hoạch.

## Nguồn, giới hạn và xử lý lỗi

- [demo.toml](../configs/demo.toml) trỏ tới cấu hình planning và báo
  cáo mục 5 đã xác nhận; không tự chọn run mới nhất. Planning ghim
  bundle `9c94cca2343a4e209d031079f5c34766`; báo cáo ghim
  `daceb4362aa04535ac455b88df36a966`.
- Cần `data/processed/subset_long.parquet` của dự án, đúng checksum
  trong bundle; dữ liệu lớn không đưa vào Git. Nếu máy mới chưa có,
  chuẩn bị dữ liệu theo luồng tiền xử lý của dự án trước; không tạo
  file giả hoặc tự xuất dự báo thay khi thiếu nguồn.
- Cache nguồn dùng đường dẫn, kích thước và thời điểm sửa của mọi
  file cần thiết. Khi nạp, kiểm tra hash bundle/dữ liệu, khóa và phạm
  vi dự báo. Thiếu/sai nguồn hiện lỗi; không tự huấn luyện.
- Chỉ 297 chuỗi và d_1633/1661/1689/1717/1745; L=3, cover=1/3/7,
  q tổng=0,50/0,90/0,95. Mỗi lần replay 1–28 ngày, không vượt d_1773.
  Dữ liệu đưa vào tầng planning của app đã loại nhãn test.
- Metadata chỉ đọc `id/item_id/store_id`, không dùng nhóm EDA tính
  từ cả kỳ để chọn chính sách hoặc đặt tham số.
- Đề xuất ban đầu chỉ dùng lịch sử đến ngày quyết định, trạng thái
  kho và dự báo phát hành đúng mốc. Mô phỏng dùng nhu cầu validation
  về sau để kiểm tra, không tự chọn cách rẻ nhất sau khi xem kết quả.
- Dự báo ngày giữ nguyên các phân vị, kể cả crossing. Có cảnh báo
  số ngày đảo thứ tự; không tô dải tại q05 > q95. Dải q05–q95 chưa
  bảo đảm bao phủ thực tế 90%; q tổng 0,95 chưa bảo đảm đáp ứng 95%.
- Số lượng nguyên, không âm. Editor lưu lượng dạng số thực để tránh
  cắt phần lẻ âm thầm; backend kiểm tra tính nguyên, không làm tròn.
  Đơn cùng ngày cộng lại; đơn đến sau cuối kỳ vẫn nằm trong pipeline.
- M5 không có tồn/pipeline thật: các giá trị nhập là **giả định**.
  Giữ L=3, lưu kho 20%/năm/365 ngày, giá bán tại cuối train thay giá
  trị hàng, phí đặt 0. Không tính mua hàng/lợi nhuận/phạt thiếu hàng.
  Chi phí hiển thị đã gồm đơn tại ngày quyết định nếu phí đặt dương.
- Thiếu hàng mất bán; giả định quan sát đủ nhu cầu sau thiếu hàng;
  đóng cửa 25/12, vẫn nhận hàng. Không có nhu cầu → mức đáp ứng không
  xác định; không ghi thành 100% hoặc đạt mục tiêu.
- Tải CSV/JSON chỉ tạo nội dung trong bộ nhớ; app không ghi đè lịch
  sử thí nghiệm, không tạo run MLflow, không huấn luyện/chọn tham số.

## Kiểm tra cục bộ và xác nhận của sinh viên

26 tests mới kiểm tra nguồn thật và tương tác bằng `AppTest`: tái
tạo ví dụ mục 2, đổi nhãn tương lai không đổi đề xuất ban đầu,
phạm vi validation, đầu vào lỗi, crossing, giữ/xóa kết quả theo ngữ
cảnh, GRU chỉ hiển thị, không nhu cầu/chưa đạt mục tiêu, thiếu nguồn.
Đã đạt **26 passed in 11.89s**, Ruff và `pip check` đạt. Máy chủ
Streamlit trả **HTTP 200** tại `127.0.0.1:8501`.
Toàn repo **654 passed, 1 warning in 99.07s**; cảnh báo deprecation
SQLAlchemy/MLflow đã có từ trước. Đã dừng máy chủ dùng để kiểm tra;
sinh viên chạy lệnh Streamlit ở trên để mở lại.

Ở lần kiểm tra cục bộ trước, browser host không khả dụng; công cụ
desktop dừng vì không xác định được URL đủ tin cậy. Agent chưa có
ảnh chụp/biên bản tự xem giao diện; AppTest/HTTP 200 không thay việc
xem bằng mắt.

Ngày 24/11/2026, sinh viên gửi output **26 passed in 21.60s** và
**654 passed, 1 warning in 67.91s**, cùng cảnh báo MLflow cũ; xác nhận
"tôi xem được giao diện streamlit rồi" và yêu cầu commit mục 6.
[Biên bản xác nhận](../reports/demo/week8_streamlit/student_confirmation.json)
giữ checksum code và log đã gửi. Đây là xác nhận đã mở/xem được demo,
không tự ghi rằng sinh viên đã thử mọi ca thủ công liệt kê phía trên.

Thời gian tính đề xuất/replay của từng lần chạy hiển thị trong app,
không gồm nạp nguồn/vẽ giao diện. Chưa có ngưỡng tốc độ nghiệm thu;
chưa đo thao tác toàn luồng trên trình duyệt hoặc môi trường sạch.

Code: [service.py](../app/service.py), [streamlit_app.py](../app/streamlit_app.py),
[charts.py](../app/charts.py), [tests](../tests/test_streamlit_app.py).
API giao diện theo [tài liệu Streamlit](https://docs.streamlit.io/develop/api-reference),
kiểm tra theo [AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest).
