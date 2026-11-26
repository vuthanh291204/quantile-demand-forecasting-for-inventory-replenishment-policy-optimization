# Tuần 10, bước 4C — Chạy test tồn kho từ cấu hình khóa

Phần chuẩn bị đã được sinh viên xác nhận: run
`d98b7e45e2324f07b79952899ce6b358`, 13 artifact khớp tham chiếu,
28 tests mới/826 tests toàn repo đạt. Mã thực thi commit **`2236da6` —
Prepare and verify the sealed inventory test executor**.
[Giao thức ghi trước](week10_test_protocol.md) giữ nguyên.

## Lệnh xác nhận kết quả

Sau khi agent hoàn tất kiểm tra cục bộ, sinh viên chạy tại repo gốc:

```powershell
python -m src.simulation.run_frozen_test --execute
```

Lệnh ghi seal/snapshot mới trước khi nạp nhãn; huấn luyện 54 mô hình
theo lịch cố định, dự báo tổng và mô phỏng 14.993 đường validation đã
khóa cho đủ 81 kịch bản. Không chọn lại ứng viên hoặc sửa hyperparameter
theo test. Mỗi lần chạy UUID riêng, không dùng cache dự báo cũ hoặc ghi
đè nguồn. Đây là chạy lại cùng phép chấm để xác nhận, không thử cải tiến.

Mở `report.html` theo đường dẫn cuối output, gửi output và xác nhận
xem được báo cáo. Nếu lỗi, giữ FAILED và gửi log, không xóa/đổi tham
số để tạo kết quả tốt hơn. Bộ 826 tests đã được xác nhận trên đúng mã
thực thi; nếu mã không đổi, không cần chạy lại toàn bộ chỉ vì chấm dữ liệu.

## Cách đọc

Lượt thực thi sẽ có test labels loaded/test evaluated True khi FINISHED;
seal ghi labels loaded tại thời điểm khóa False. Hồ sơ chuẩn bị/4A/4B
vẫn giữ cờ False lúc xuất, không sửa lịch sử. Các refit sau mốc đầu
dùng quan sát test đã xảy ra làm quá khứ theo giao thức, không dùng
điểm test để chọn cây, phân vị, scale, cửa sổ hoặc chính sách khác.

Chi phí, giá bán đại diện giá trị hàng, tồn đầu, thời gian chờ và quan
sát đầy đủ nhu cầu là giả định mô phỏng. Mức đáp ứng là tỷ lệ lượng
đáp ứng trên lượng nhu cầu, không phải phần trăm số đơn. Nhóm so sánh
chính được xác định từ validation và giữ cả ca hụt mục tiêu trên test.
Chi phí thấp hơn khi mức đáp ứng khác chưa trả lời được câu hỏi cùng
mức đáp ứng. Bảng cùng lượng đáp ứng chỉ lọc thụ động đường khóa, cần
đọc số mẫu và giới hạn hậu kiểm; không đại diện tự động cho toàn bộ SKU.

Giữ no recommendation/null; test không nhu cầu nhưng có lựa chọn vẫn
ghi tiền, fill/đạt mục tiêu null. Không nhận trial combined/biên chưa
đạt làm cải tiến hoặc thay demo từ lần chấm này. Một số kết quả test
dự báo đã được xem ở tuần trước, không gọi toàn bộ test là chưa từng dùng.

Chờ sinh viên xác nhận kết quả rồi commit phần kết quả/kết luận cuối;
tag `v1.0-experiments` và báo cáo Mốc 3 còn ở bước sau. Sản phẩm tuần
11 vẫn cần hoàn thiện trải nghiệm, quy tắc dự phòng và đóng gói.

## Kết quả cục bộ, chờ sinh viên xác nhận

Run **`87b7843ad72a4eff84a0b12736e7c27a`** FINISHED:
[HTML](../reports/simulation/week10_test/87b7843ad72a4eff84a0b12736e7c27a/report.html),
[seal](../reports/simulation/week10_test/87b7843ad72a4eff84a0b12736e7c27a/execution_seal.json),
[metadata](../reports/simulation/week10_test/87b7843ad72a4eff84a0b12736e7c27a/run_info.json).

Đủ 297 SKU, 81 kịch bản, 54 lần fit mới/598.752 dự báo tổng,
14.993 đường mô phỏng, **2.518.824 dòng ngày**, 72.171 dòng kết quả/
trạng thái, 729 dòng tổng hợp và 324 dòng so sánh. 67.014 lượt có
khuyến nghị từ validation, không phải số SKU duy nhất. 196 checksum
artifact, 175 hash file/snapshot thực thi và 54 file mô hình trong ba
run MLflow FINISHED đã đối chiếu. Lịch fit đúng các cutoff, nhãn học
không vượt cutoff. Tổng lượng bán/nhận/đặt/tồn ngày khớp bảng kết quả;
ngày đóng cửa nhu cầu/đặt bằng 0. Pipeline kiểm tra nguồn cũ giữ nguyên.

Seal gắn commit `2236da6`, ghi chưa nạp nhãn tại lúc khóa; khi run
FINISHED thì test labels loaded/test evaluated True, không chọn tham
số bằng điểm test. Bộ 826 tests đã xác nhận trên cùng mã, không đổi
code hoặc chạy lại toàn bộ test chỉ để chấm dữ liệu.

Ở cơ sở L=3, lưu kho 20%/năm, phí đặt 0, mục tiêu 95% (giả định),
giao nhóm có khuyến nghị từ validation là 270 SKU. Tiền test lịch sử
695,817068 USD, phân vị 711,524258 USD; pooled fill lần lượt
94,878931% và 94,658375%. Macro fill lần lượt 93,157679% và
92,938025%; 143/119 SKU đạt mục tiêu, một SKU không có nhu cầu test.
Phân vị không cho ưu thế cả tiền lẫn mức đáp ứng ở cơ sở này.

Nhóm lọc thụ động có cùng lượng đáp ứng cả ba họ chỉ **12 SKU**:
tiền lịch sử 19,134104 USD, phân vị 21,755414 USD; pooled fill chung
98,726115%, 10 đạt/2 hụt mục tiêu. Đây là nhóm hậu kiểm nhỏ, không
được suy rộng cho 270/297 SKU hoặc chọn lại cấu hình bằng test. Báo
cáo giữ đủ mọi kịch bản; chưa viết kết luận cuối/tag trước xác nhận.

Hai bảng HTML và sáu liên kết nội bộ/mã hóa UTF-8 đã kiểm tra cấu trúc;
chưa ghi nhận agent xem bố cục hoặc sinh viên chạy/xem lượt thực thi.
[Biên bản kiểm tra riêng](../reports/simulation/week10_test_verification.json).

## Sinh viên xác nhận test chính

Run `f7b92cd5328643a7a806b13fd0d3b2c4` FINISHED và sinh viên xác
nhận xem được báo cáo. 196 checksum artifact đã kiểm tra; dự báo,
ngưỡng, nhật ký ngày, kết quả, bảng tổng hợp/so sánh và seal khớp bản
cục bộ. Chỉ metadata run mô hình mới khác; 54 file mô hình mới trong
ba run MLflow FINISHED đã kiểm tra, 175 hash mã thực thi giữ nguyên.
Giữ bộ 826 tests đã xác nhận trên đúng mã, không đổi code/chọn tham
số sau test. [Biên bản xác nhận](../reports/simulation/week10_test_student_confirmation.json).

Chốt commit kết quả test trước tổng hợp kết luận tuần 10/tag. Không
suy từ xác nhận này thành đã trình bày giảng viên hoặc nghiệm thu
hiệu quả tại doanh nghiệp.
