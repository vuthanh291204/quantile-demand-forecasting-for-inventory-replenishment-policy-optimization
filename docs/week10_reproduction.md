# Tuần 10, bước 4B — Tái huấn luyện và kiểm tra tái tạo

4A đã được sinh viên chạy/xem/xác nhận, commit **`e40e029` — Freeze
validation policy choices and pre-test inventory state**. Nguồn khóa là
`efd45220cfcd4f38a6b6780a2db19d4e`; giữ nguyên hồ sơ và các cờ lúc xuất.

Đọc [giao thức ghi trước](week10_reproduction_protocol.md) và
[kế hoạch 4A/4B/4C](week10_freeze_plan.md). Tái tạo ở đây nghĩa là huấn
luyện lại cùng quy trình và kiểm tra có thu được kết quả đã lưu hay không.
Nó không phải bằng chứng chính sách phân vị tiết kiệm hơn.

## Cách chạy và xác nhận

Trong terminal đã kích hoạt `.venv`, tại thư mục gốc dự án:

```powershell
python -m src.simulation.run_reproduction
python -m pytest tests/test_reproduction.py -q
python -m pytest -q
```

Lệnh đầu chạy **54 lần fit mới**, không lấy dự báo từ cache cũ. Mỗi lần
chạy tạo thư mục UUID và cache riêng; ba run mô hình mới ghi vào MLflow
cục bộ. Cần chờ cả L=3/7/14 và bước kiểm tra cuối, không dừng sau L=3.
Chưa cần chạy lại các trial cải tiến hoặc lệnh test tồn kho chính.

Kỳ vọng FINISHED: 297 chuỗi, 54 lần fit, 598.752 dòng dự báo tổng,
96.228 đường ứng viên và 72.171 dòng lựa chọn/trạng thái khóa. Raw và
phân vị sau xử lý có bảng sai số từng cột; rtol=atol=1e-12 đã ghi trước.
Ngưỡng nguyên, đường mô phỏng và lựa chọn phải khớp chính xác.

`Fresh training reproduced: True` nhưng **`ready for test: False`**
và **`test labels loaded: False`** là trạng thái đúng của bước 4B.
Hồ sơ 4A vẫn giữ fresh-training False: bằng chứng mới nằm ở run 4B,
không sửa lịch sử 4A.

Mở `report.html` theo đường dẫn được in cuối lệnh. Gửi output ba lệnh
và xác nhận xem được báo cáo; sau đối chiếu mới commit 4B bằng tiếng Anh.
Nếu lỗi, gửi log; giữ thư mục FAILED, không nới dung sai hay sửa nguồn
để tạo khớp. Không xóa cache trong thư mục run để chạy đè.

Run ID, thời gian chạy, đường dẫn cache và metadata MLflow sẽ khác giữa
hai lần chạy. Các khác biệt này không thay thế kiểm tra dữ liệu khoa học;
không yêu cầu mọi artifact của hai run 4B phải giống từng byte.

## Ranh giới dữ liệu và bước tiếp

Chỉ nạp sales/price đến d_1773. Lịch đến d_1794 được ghép từ calendar M5
và metadata SKU; sales/price tương lai luôn null. Lịch/sự kiện/SNAP biết
trước là **giả định vận hành**. Mốc fit chỉ học nhãn kết thúc tại hoặc
trước cutoff; các giả định chi phí, tồn đầu và thời gian chờ hàng giữ nguyên.

Sau xác nhận và commit 4B, cần biên bản seal gắn đúng commit/code hash với
nguồn 4A/4B trước khi chạy 4C. Chưa chấm test tồn kho, chưa có kết luận test
hoặc tag `v1.0-experiments`. Các trial combined/biên chưa đạt vẫn chưa được
nhận làm cải tiến; demo và phần hoàn thiện sản phẩm tuần 11 còn phải làm.

## Kiểm tra code cục bộ

26 tests mới đạt (3,80 giây); Ruff đạt trên ba file code/test mới. Toàn
repo **798 passed, 1 warning in 68.10s**. Cảnh báo SQLAlchemy/MLflow cũ;
kiểm tra cục bộ dùng `-p no:cacheprovider` do quyền cache trong sandbox,
không bỏ test.

Tests kiểm tra lọc nhãn/giá tương lai ngay khi đọc parquet, chỉ ghép lịch
biết trước, thiếu/trùng lịch và metadata không ổn định, sai raw hoặc phân
vị sau xử lý, sai khóa/cutoff và nguồn bị sửa. Cache đã tồn tại, kể cả
rỗng, bị từ chối trước khi gọi pipeline dự báo. Đây là kiểm tra code;
kết quả fresh training thực tế được ghi riêng bên dưới sau khi hoàn tất.

## Kết quả fresh training cục bộ, chờ sinh viên

Run **`62cae2b65ab540ff9683971421fbb329`** FINISHED:
[báo cáo HTML](../reports/simulation/week10_reproduction/62cae2b65ab540ff9683971421fbb329/report.html),
[metadata/checksum](../reports/simulation/week10_reproduction/62cae2b65ab540ff9683971421fbb329/run_info.json).
Thời gian đo **244,83 giây** trên máy hiện tại, không phải cam kết tốc độ
cho lần chạy khác.

- Đủ **54 mô hình mới**, lưu trong ba run MLflow FINISHED khác run nguồn;
  mỗi run có sáu mốc và 18 file mô hình. Đã kiểm tra file mô hình tồn tại,
  không rỗng; không dùng model cache cũ.
- **598.752 dự báo tổng** khớp từng giá trị; sai số tuyệt đối lớn nhất
  bằng **0** ở cả 18 phép kiểm tra cột/L. Kiểm tra độc lập cũng xác nhận
  bit float64 khớp trên raw và các phân vị sau xử lý.
- Ngưỡng nguyên/tồn đầu, **96.228 đường ứng viên**, **72.171 lựa chọn**,
  243 dòng coverage, 24.057 dòng nhóm và 891 trạng thái đầu test khớp 4A.
  67.014 là **lượt khuyến nghị theo kịch bản/họ**, không phải số SKU khác nhau.
- Đã xác minh 21 checksum artifact mới, snapshot khớp code đang chạy,
  194 checksum nguồn 4A/batch và 117 hash code/cấu hình khóa giữ nguyên.
  Hai bảng HTML và tám liên kết nội bộ hợp lệ, mã hóa UTF-8 đúng. Đây là
  kiểm tra cấu trúc; agent chưa xem bố cục bằng trình duyệt.

[Biên bản kiểm tra riêng](../reports/simulation/week10_reproduction_verification.json).
Fresh training reproduced True; ready for test/test labels loaded vẫn False.
**Chưa ghi nhận sinh viên chạy/xem/xác nhận 4B; chưa commit 4B hoặc seal.**

## Sinh viên xác nhận 4B

Ngày 26/11/2026: run **`4cf55a8e69904d84a62f4f970bace175`** FINISHED,
đủ 54 lần fit, 598.752 dự báo, 96.228 đường và 72.171 lựa chọn. Đã kiểm
tra 21 checksum artifact và 54 file mô hình mới trong ba run MLflow
FINISHED; snapshot khớp code hiện tại, nguồn 4A/code khóa giữ nguyên.
16 artifact giống từng byte bản cục bộ, gồm dự báo, bảng kiểm tra, lựa
chọn và trạng thái kho. Năm artifact khác do ID/path/time mới, không
phải sai khác kết quả khoa học. Sai số dự báo tối đa vẫn bằng 0.

Sinh viên xác nhận xem được báo cáo. 26 tests mới đạt (3,63 giây), toàn
repo **798 passed, 1 warning in 91.88s**; cảnh báo MLflow/SQLAlchemy cũ.
Fresh training reproduced True; ready for test và test labels loaded
vẫn False. Ghi nhận đúng output/xem báo cáo, không suy ra kiểm tra thủ
công khác. [Biên bản xác nhận riêng](../reports/simulation/week10_reproduction_student_confirmation.json).

Chốt 4B để commit tiếng Anh, rồi chuẩn bị mã và biên bản khóa phiên bản
thực thi test. Không sửa hồ sơ 4A/4B đã xuất thành ready sau xác nhận.

4B đã commit **`f762ea5` — Reproduce frozen validation forecasts and
inventory decisions with fresh training**. Tiếp theo là
[chuẩn bị mã test và biên bản khóa](week10_test_preparation.md),
chưa mở test tồn kho chính trong bước chuẩn bị này.
