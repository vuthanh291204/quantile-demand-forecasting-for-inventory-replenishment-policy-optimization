# Tuần 10 — Chuẩn bị và kiểm tra mã chạy test tồn kho

4B đã được sinh viên chạy/xem/xác nhận rồi commit **`f762ea5`**. Bước
này hoàn thiện mã thực thi 4C và kiểm tra trước khi mở nhãn. Sau xác
nhận/commit mã mới, biên bản khóa phiên bản (seal) mới được tạo trước
lần chấm test tồn kho chính. Đọc [giao thức thực thi](week10_test_protocol.md)
và [kế hoạch đóng băng gốc](week10_freeze_plan.md).

## Sinh viên chạy phần chuẩn bị

Tại thư mục gốc dự án, terminal đã kích hoạt `.venv`:

```powershell
python -m src.simulation.run_frozen_test
python -m pytest tests/test_frozen_test.py -q
python -m pytest -q
```

Lệnh đầu **mặc định chỉ kiểm tra chuẩn bị**: không huấn luyện/chấm test
và chỉ nạp số bán/giá đến d_1773. Lịch/sự kiện/SNAP tới d_1962 được lấy
từ calendar theo giả định biết trước. Các mốc/giá/tồn đầu/RQ cố định
được dựng lại từ quá khứ để so hồ sơ 4A, không lấy kết quả test để chọn.

Kỳ vọng FINISHED: **297 chuỗi, 81 kịch bản, 72.171 dòng lựa chọn/trạng
thái khóa và 14.993 đường duy nhất**. Planned model fits = 54 là số
lần fit dự kiến cho bước test sau, chưa thực hiện trong lệnh chuẩn bị.

Ở lượt mã mới chưa commit, **`execution code committed: False`** và
**`ready for test: False`** là đúng. Cả test labels loaded, model
trained và test evaluated đều False trong run chuẩn bị. Đây là cờ
phạm vi lần chạy, không có nghĩa toàn bộ test của dự án chưa từng được
sử dụng: các tuần trước đã xem một số kết quả test dự báo.

Mở `report.html` theo đường dẫn cuối output, gửi output ba lệnh cùng
xác nhận xem được báo cáo. Sau đối chiếu mới commit tiếng Anh mã thực
thi và làm bước seal/chấm. **Lượt này chưa chạy với `--execute`.**
Nếu code/cấu hình chưa commit hoặc nguồn đổi, chế độ thực thi sẽ chặn
trước khi nạp nhãn. Mỗi lần chuẩn bị tạo UUID mới; giữ lịch sử cũ.

## Phần mã đã chuẩn bị cho lần chấm sau

- Chỉ chạy cấu hình được chọn bằng validation, gộp các đường trùng giữa
  kịch bản để mô phỏng một lần; không thử 108 ứng viên/SKU trên test.
  14.993 là số đường duy nhất theo SKU/họ/tham số/L, không phải số SKU
  hoặc số mô hình. Theo L=3/7/14 lần lượt 5.226/5.046/4.721 đường.
- Seal gắn HEAD và hash mã/cấu hình/test/giao thức với nguồn 4A/4B,
  checksum dữ liệu; snapshot và seal phải được lưu trước khi nạp nhãn.
  Sau đó refit 28 ngày đúng 1773/1801/1829/1857/1885/1913, giữ seed,
  cây, luồng, phân vị và đặc trưng; không chọn bằng điểm test.
- Mô phỏng liên tục bằng simulator/metrics chuẩn: r/Q cố định từ 4A;
  lịch sử/phân vị dùng thông tin tới cuối ngày đặt. Giá trị hàng/tồn
  đầu giữ từ 4A. Sales là đại diện nhu cầu, quan sát nhu cầu đầy đủ,
  thời gian chờ và chi phí là giả định, không số đo tại kho doanh nghiệp.
- Giữ ca validation không có khuyến nghị với kết quả test null; ca
  được chọn nhưng test không nhu cầu vẫn tính tiền, fill/đạt mục tiêu
  null. Không bỏ ca test hụt mục tiêu khỏi nhóm so sánh xác định trước.
- So chi phí trên giao nhóm khuyến nghị từ validation; phần cùng đáp
  ứng chỉ lọc thụ động đường khóa có nhu cầu dương/cùng lượng đáp ứng
  cả ba họ, giữ cả ca hụt mục tiêu, báo số mẫu và giới hạn hậu kiểm.
  Không matcher/chọn lại hoặc nội suy để tạo ưu thế.

## Kết quả kiểm tra cục bộ, chờ sinh viên

Run **`ce576c77d9ca485a80041410a3c035b8`** FINISHED:
[HTML](../reports/simulation/week10_test_preflight/ce576c77d9ca485a80041410a3c035b8/report.html),
[metadata](../reports/simulation/week10_test_preflight/ce576c77d9ca485a80041410a3c035b8/run_info.json).
Đúng số đếm và cờ phạm vi ở trên. Đã kiểm tra 13 checksum artifact,
175 hash file thực thi, 215 checksum nguồn 4A/4B/batch và hash metadata
nguồn giữ nguyên. Snapshot sáu file mới khớp root. Sáu file thực thi mới
chưa được Git theo dõi nên chế độ chấm bị chặn đúng dự kiến; chưa có
thư mục run test tồn kho chính trong `reports/simulation/week10_test`.

28 tests mới đạt trong 11,18 giây; Ruff đạt trên bốn file code/test mới.
Toàn repo **826 passed, 1 warning in 177.69s**; cảnh báo MLflow/SQLAlchemy
cũ. Cục bộ dùng `-p no:cacheprovider` vì quyền cache trong sandbox,
không bỏ test. Thời gian này được đo khi có chạy kiểm tra chuẩn bị song
song, không phải cam kết tốc độ cho lần chạy khác.
Ví dụ tính tay kiểm tra r/Q, s/S lịch sử, tổng phân vị, tồn/đơn/nhận
trong ngày đóng cửa và tiền. Tests kiểm tra quyết định trước đó không
đổi khi sửa nhu cầu tương lai, r/Q/giá trị hàng giữ khóa, trạng thái từ
chối/không nhu cầu, giữ ca hụt mục tiêu ở nhóm cùng đáp ứng, nhóm rỗng
không thành tiền 0, thiếu/thừa đường và nguồn/code/metadata bị sửa.

Luồng chấm/seal/bảng kết quả được kiểm tra đủ 81 kịch bản **giả lập**,
dùng dự báo giả định trong thư mục pytest tạm; không phải kết quả test
M5. Có kiểm tra gate chạy trước loader, seal được ghi trước nạp nhãn
và FAILED được giữ nếu lỗi sau seal. Ba bảng HTML/tám liên kết nội bộ
và UTF-8 hợp lệ; chỉ kiểm tra cấu trúc, chưa ghi nhận agent xem bố cục
bằng trình duyệt hoặc sinh viên chạy/xem bước này.

[Biên bản kiểm tra riêng](../reports/simulation/week10_test_preflight_verification.json).
Bản chuẩn bị đầu `1ea1e3170d0546e28ac40265a610cd18` vẫn giữ nguyên;
bản trên là snapshot mới nhất sau bổ sung kiểm tra bất biến metadata
nguồn và giao nhóm validation.

Sau xác nhận/commit mã mới sẽ seal/chấm test, chờ xác nhận kết quả,
rồi mới kết luận cuối/tag `v1.0-experiments`. Chưa thay demo hoặc nhận
các trial combined/biên chưa đạt làm cải tiến; phần sản phẩm tuần 11
vẫn còn phải hoàn thiện.

## Sinh viên xác nhận chuẩn bị mã test

Run `d98b7e45e2324f07b79952899ce6b358` FINISHED; sinh viên xác nhận
xem được báo cáo. 13 artifact giống từng byte bản tham chiếu cuối,
175 hash file thực thi khớp root. 28 tests mới đạt trong 9,21 giây;
toàn repo 826 passed, 1 warning cũ trong 157,00 giây. Các cờ chưa
chấm/nạp nhãn/huấn luyện test vẫn False đúng phạm vi chuẩn bị.
[Biên bản xác nhận](../reports/simulation/week10_test_preflight_student_confirmation.json).
Chốt commit mã thực thi tiếng Anh trước seal và lần chấm đầu; giữ
nguyên hồ sơ chuẩn bị và nguồn 4A/4B đã xuất.

Mã thực thi đã commit **`2236da6`**. Tiếp theo là
[chạy test từ cấu hình khóa](week10_test_execution.md); các artifact
chuẩn bị giữ nguyên các cờ lúc xuất.
