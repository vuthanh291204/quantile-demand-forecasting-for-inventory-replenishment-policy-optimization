# Tuần 11 — Chụp bằng chứng demo theo từng vùng

Docker đã commit `f974c6f`, sinh viên xác nhận ngày 29/11/2026: health
healthy, script PASSED trên Linux, UI mở được và tải JSON. Hướng dẫn
này để sinh viên tự thao tác; không phải xác nhận agent đã điều khiển
browser. Ngày 29/11/2026 đã nhận và đọc ảnh `01_scope_forecast.png`:
đúng cổng 8502, SKU/ngày, LightGBM, nhãn validation và giả định chờ
hàng. Ngày 30/11/2026 đã đọc thêm `02a_default_orders.png` và
`02b_default_table.png`: ca tồn 5, lượng đặt 0 / 0 / 15, ngày hàng
phân vị về d_1636, ba cách cùng đáp ứng 21/21 và chi phí khớp tham
chiếu. Bảng đủ cột, chữ/số đọc được; cả hai ảnh dùng được. Cùng ngày
đã đọc ảnh gộp `03_below_target.png` và JSON ca mặc định; đủ bằng
chứng để chốt mục ảnh demo. Chi tiết ở biên bản cuối tài liệu.

Ba mục dưới đây là ba nhóm nội dung, **không phải giới hạn ba ảnh**.
Mỗi vùng có thể chụp riêng; không cần ảnh dài toàn trang, không cần
đưa biểu đồ, đầu vào và bảng kết quả vào cùng một ảnh.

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

1. Nếu đang mở khung chọn ảnh, nhấn **Esc** để thoát trước.
2. Đưa chuột vào vùng nội dung chính bên phải sidebar, cuộn trang đến
   phần cần chụp. Cuộn xong mới mở công cụ chụp; không cuộn trong lúc
   khung chọn ảnh đang phủ màn hình.
3. Nhấn **Win + Shift + S**, kéo chọn vùng đang nhìn thấy trên màn hình.
4. Mở ảnh trong Snipping Tool, nhấn **Ctrl + S** và lưu PNG với tên ở
   từng mục bên dưới.

Lặp lại với vùng tiếp theo. Các ảnh phía dưới không cần lặp thanh địa
chỉ hoặc sidebar; ảnh 1 đã ghi lại phạm vi. Nếu chức năng chụp toàn
trang của browser không lấy được phần đã cuộn, dùng cách chụp từng
vùng đang hiển thị ở trên. Không cần thu nhỏ chữ để ép vừa một ảnh.

[Hướng dẫn Microsoft](https://support.microsoft.com/en-us/windows/apps/use-snipping-tool-to-capture-screenshots).
Các phím này dành cho sinh viên tự thao tác. Chỉ chụp phần demo liên
quan, giữ số liệu gốc; không vẽ lại biểu đồ hoặc thay số sau khi chụp.

## Nhóm 1 — Phạm vi và dự báo (đã có ảnh dùng được)

Chọn WI_1, FOODS_2_148, ngày 2015-07-19 / d_1633, hiển thị LightGBM.
Chụp vùng có thanh địa chỉ `localhost:8502`, lựa chọn ở sidebar và biểu
đồ dự báo; cần đọc được nhãn M5/validation và giả định thời gian chờ.
Lưu **`01_scope_forecast.png`**.

Ảnh đã nhận đáp ứng nội dung này, không cần chụp lại hoặc ghi đè.

Mục đích: thấy đúng bản container và dự báo đã chuẩn bị cho SKU/ngày
đã chọn. Ảnh không chứng minh chính sách có hiệu quả ở kho thật.

## Nhóm 2 — Kết quả ca mặc định (chụp riêng từng vùng)

Hai ảnh nhóm này đã được đọc và dùng được ngày 30/11/2026; không cần
chụp lại. Phần biểu đồ bên dưới ảnh bảng chưa đầy đủ không ảnh hưởng
việc kiểm tra bảng, vì bảng đã đủ hàng/cột cần đối chiếu.

Nhập đúng trạng thái cuối d_1633:

- Tồn 5; đang về 4 đơn vị vào 2015-07-21 / d_1635.
- Dự trữ thêm 7 ngày, q tổng 0,95; mô phỏng 28 ngày.

Bấm **Đề xuất và mô phỏng**, sau đó chụp lần lượt:

- **`02a_default_orders.png`**: ba thẻ lượng đặt **0 / 0 / 15** và phần
  giải thích ngày hàng phân vị về d_1636. Thông báo xem xét thủ công
  có thể nằm trong ảnh này hoặc một ảnh bổ sung nếu không vừa.
- **`02b_default_table.png`**: bảng so sánh đủ ba phương án, nhu cầu và
  lượng đáp ứng 21/21, mức đáp ứng và chi phí khoảng **0,318663 /
  0,284888 / 0,599145 USD**, kèm nhãn đạt trong mô phỏng.

Nếu sidebar làm bảng hẹp, có thể thu sidebar sau khi đã chụp ảnh 1.
Giữ đủ cột mức đáp ứng và chi phí; không chỉ chụp phần trái của bảng
như PDF trước. Nếu bảng vẫn rộng, chụp thêm phần cột còn lại và đặt tên
`02c_default_table_right.png`; giữ nguyên ca và thứ tự hàng để đối
chiếu. Không cần thấy cả ba thẻ lượng đặt khi chụp bảng.

Trước khi đổi ca, mở **Nhật ký theo ngày và tải kết quả**, tải JSON
và lưu thêm **`inventory_plan_default.json`** vào cùng thư mục ảnh.
File cần có request tồn 5, origin 1633, `scope=validation_demo` và
`decision_support.selected_policy=null`. Chỉ coi là đã đối chiếu nội
dung sau khi đọc file thực tế, không chỉ từ lời báo tải được.

## Nhóm 3 — Trường hợp hụt mục tiêu (đã có ảnh gộp dùng được)

Ảnh thực tế **`03_below_target.png`** đã chứa đủ bảng và hai cảnh báo,
được đọc và chấp nhận ngày 30/11/2026. Không cần tách thành hai ảnh
hoặc chụp lại. Các bước dưới đây để thực hiện lại nếu cần.

Giữ nguyên SKU, ngày và các tham số trên; đổi tồn từ 5 thành **0**,
rồi bấm chạy lại. Ca tham chiếu có nhu cầu 21, lượng đáp ứng **19 /
18 / 19**, cả ba chưa đạt mục tiêu 95%.

Chụp cảnh báo **chưa đạt mục tiêu** và **mức đáp ứng thực tế khác nhau**
vào **`03a_below_target_warning.png`**. Nếu bảng không vừa cùng ảnh,
cuộn đến bảng rồi chụp riêng **`03b_below_target_table.png`**, đọc được
nhu cầu 21 và lượng đáp ứng 19 / 18 / 19. Nếu bảng và cảnh báo đã vừa
một ảnh rõ chữ thì chỉ cần một ảnh, không phải chụp lặp.

Đây là ca giải thích vì sao không tự chọn cách rẻ nhất sau replay,
không suy rộng rằng mọi SKU đều hụt mục tiêu. Kiểm tra không nhu cầu
và không phụ thuộc nhãn tương lai đã có trong script container; không
cần chụp lặp mọi bước kiểm thử tự động.

## Gửi để kiểm tra và chốt

Gửi đường dẫn các PNG và JSON đã lưu. Agent sẽ đọc ảnh/file, kiểm tra
chữ/cột biểu đồ và số liệu, rồi ghi nhận đúng bằng chứng thực tế. Hình
nào thiếu phần cần đọc thì chụp lại; giữ riêng bản cũ nếu đã được dùng
làm bằng chứng, không sửa ngược lịch sử.

Không bắt buộc vừa ảnh vừa video hoặc một số lượng ảnh cố định. Cần
đủ ba nhóm nội dung ở trên, chữ/số đọc được và JSON ca mặc định. Sau
khi đối chiếu đủ mới chốt mục này và bàn giao tuần 11; chưa coi đã xong
chỉ từ checkbox trong file tiến độ Downloads.

## Biên bản nghiệm thu ngày 30/11/2026

**Đã hoàn tất mục ảnh demo và checklist tuần 11 trong phạm vi demo
cục bộ bằng Docker.** Sinh viên tự thao tác và yêu cầu kiểm tra/chốt
commit; agent đọc ảnh thật và JSON, không điều khiển browser trực tiếp.

- [Phạm vi và dự báo](../reports/demo/week11_walkthrough/01_scope_forecast.png):
  cổng 8502, WI_1 / FOODS_2_148 / d_1633, LightGBM, nhãn validation
  và giả định chờ hàng 3 ngày đọc được.
- [Lượng đặt mặc định](../reports/demo/week11_walkthrough/02a_default_orders.png):
  tồn 5, đang về 4; lượng đặt 0 / 0 / 15; hàng phân vị về d_1636;
  có thông báo xem xét thủ công.
- [Bảng mặc định](../reports/demo/week11_walkthrough/02b_default_table.png):
  đủ hàng/cột, cùng đáp ứng 21/21; chi phí hiển thị 0,318663 /
  0,284888 / 0,599145 USD. Đây là chi phí theo giả định mô phỏng.
- [Bảng và cảnh báo ca tồn 0](../reports/demo/week11_walkthrough/03_below_target.png):
  lượng đặt 7 / 7 / 20; đáp ứng 19 / 18 / 19 trên nhu cầu 21;
  cả ba chưa đạt 95%. Đọc được cảnh báo hụt mục tiêu và cảnh báo mức
  đáp ứng khác nhau. Một ảnh này đủ cho cả bảng và cảnh báo.
- [JSON mặc định](../reports/demo/week11_walkthrough/inventory_plan_default.json):
  đã đọc và kiểm tra request đầy đủ, thứ tự ba chính sách, lượng đặt,
  lượng đáp ứng, chi phí, ngày hàng về và kỳ mô phỏng d_1634–d_1661.
  Khớp [biên bản container](../reports/demo/week11_docker/student_runtime_confirmation.json),
  giữ `scope=validation_demo`, `selection_status=manual_review_required`
  và `selected_policy=null`. `test_evaluated=false` chỉ mô tả lần demo.

[Biên bản kiểm tra và SHA-256 các file](../reports/demo/week11_walkthrough/verification.json)
ghi lại bốn PNG và JSON gốc. Không sửa nội dung các file sinh viên cung
cấp. Không cần thêm JSON ca tồn 0 để chốt bộ bằng chứng này.

Lần chốt chỉ bổ sung tài liệu/bằng chứng; không đổi code, huấn luyện,
hiệu chỉnh hoặc chấm test tồn kho mới. Kiểm tra nội dung JSON/checksum
và `git diff --check` đạt; giữ kết quả kiểm thử đã xác nhận trước đó.
FastAPI riêng là tùy chọn hiện chưa cần. Phạm vi máy sạch là container
Linux cục bộ đã xác nhận, chưa có máy vật lý thứ hai/hosting. Bộ tự
chọn/dự phòng có hiệu quả vẫn chưa đạt; kết quả nghiên cứu đã khóa và
các giới hạn sản phẩm giữ nguyên khi chuyển sang báo cáo/slide tuần 12.
