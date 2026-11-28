# Tuần 11 — Chụp ba ảnh bằng chứng demo

Docker đã commit `f974c6f`, sinh viên xác nhận ngày 29/11/2026: health
healthy, script PASSED trên Linux, UI mở được và tải JSON. Sinh viên
chưa lưu ảnh/video và đề nghị hướng dẫn chụp. Đây là kịch bản để sinh
viên tự thao tác, chưa là bằng chứng đã chụp hoặc agent đã thực hiện
thao tác trên browser.

## Chuẩn bị

Nếu container đã dừng, chạy lại bằng PowerShell từ thư mục dự án:

```powershell
docker run --rm --name m5-inventory-demo -p 127.0.0.1:8502:8501 m5-inventory-demo:week11
```

Giữ terminal đó chạy; mở **http://localhost:8502**. Nếu container vẫn
chạy thì tiếp tục dùng nó. Mở rộng cửa sổ browser, giữ chữ đủ đọc;
đóng các menu đang che dữ liệu. Không cần cài extension quay/chụp.

Lưu ảnh vào thư mục đã tạo: `reports/demo/week11_walkthrough/`.
Dùng Snipping Tool:

1. Đưa trang tới vùng cần chụp.
2. Nhấn **Win + Shift + S**, chọn vùng cửa sổ browser có nội dung đó.
3. Mở ảnh trong Snipping Tool, nhấn **Ctrl + S** và lưu PNG với tên ở
   từng mục bên dưới.

[Hướng dẫn Microsoft](https://support.microsoft.com/en-us/windows/apps/use-snipping-tool-to-capture-screenshots).
Các phím này dành cho sinh viên tự thao tác. Chỉ chụp phần demo liên
quan, giữ số liệu gốc; không vẽ lại biểu đồ hoặc thay số sau khi chụp.

## Ảnh 1 — Phạm vi và dự báo

Chọn WI_1, FOODS_2_148, ngày 2015-07-19 / d_1633, hiển thị LightGBM.
Chụp vùng có thanh địa chỉ `localhost:8502`, lựa chọn ở sidebar và biểu
đồ dự báo; cần đọc được nhãn M5/validation và giả định thời gian chờ.
Lưu **`01_scope_forecast.png`**.

Mục đích: thấy đúng bản container và dự báo đã chuẩn bị cho SKU/ngày
đã chọn. Ảnh không chứng minh chính sách có hiệu quả ở kho thật.

## Ảnh 2 — Kết quả ca mặc định

Nhập đúng trạng thái cuối d_1633:

- Tồn 5; đang về 4 đơn vị vào 2015-07-21 / d_1635.
- Dự trữ thêm 7 ngày, q tổng 0,95; mô phỏng 28 ngày.

Bấm **Đề xuất và mô phỏng**. Cuộn tới ba thẻ lượng đặt và bảng so sánh,
để thấy rõ **0 / 0 / 15**, ngày hàng phân vị về d_1636, nhu cầu/đáp ứng
21/21 và chi phí khoảng **0,318663 / 0,284888 / 0,599145 USD**.
Giữ thông báo xem xét thủ công và nhãn đạt trong mô phỏng.
Lưu **`02_default_result.png`**.

Nếu sidebar làm bảng hẹp, có thể thu sidebar sau khi đã chụp ảnh 1.
Giữ đủ cột mức đáp ứng và chi phí; không chỉ chụp phần trái của bảng
như PDF trước. Nếu chữ quá nhỏ hoặc hai vùng không vừa, chụp thêm
một ảnh phần bảng thay vì cắt mất nội dung cần đối chiếu.

Trước khi đổi ca, mở **Nhật ký theo ngày và tải kết quả**, tải JSON
và lưu thêm **`inventory_plan_default.json`** vào cùng thư mục ảnh.
File cần có request tồn 5, origin 1633, `scope=validation_demo` và
`decision_support.selected_policy=null`. Chỉ coi là đã đối chiếu nội
dung sau khi đọc file thực tế, không chỉ từ lời báo tải được.

## Ảnh 3 — Giữ trường hợp hụt mục tiêu

Giữ nguyên SKU, ngày và các tham số trên; đổi tồn từ 5 thành **0**,
rồi bấm chạy lại. Ca tham chiếu có nhu cầu 21, lượng đáp ứng **19 /
18 / 19**, cả ba chưa đạt mục tiêu 95%.

Chụp bảng kết quả cùng cảnh báo **chưa đạt mục tiêu** và **mức đáp ứng
thực tế khác nhau**. Lưu **`03_below_target.png`**. Đây là ca giải thích
vì sao không tự chọn cách rẻ nhất sau replay, không suy rộng rằng mọi
SKU đều hụt mục tiêu. Kiểm tra không nhu cầu và không phụ thuộc nhãn
tương lai đã có trong script container; không cần chụp lặp mọi bước
kiểm thử tự động.

## Gửi để kiểm tra và chốt

Gửi đường dẫn các PNG và JSON đã lưu. Agent sẽ đọc ảnh/file, kiểm tra
chữ/cột biểu đồ và số liệu, rồi ghi nhận đúng bằng chứng thực tế. Hình
nào thiếu phần cần đọc thì chụp lại; giữ riêng bản cũ nếu đã được dùng
làm bằng chứng, không sửa ngược lịch sử.

Không bắt buộc vừa ảnh vừa video. Ba ảnh rõ và JSON là phương án hiện
tại cho mục "chụp màn hình/quay video ngắn". Sau khi ảnh đạt mới chốt
mục này và bàn giao tuần 11; chưa coi đã xong chỉ từ checkbox trong
file tiến độ Downloads.
