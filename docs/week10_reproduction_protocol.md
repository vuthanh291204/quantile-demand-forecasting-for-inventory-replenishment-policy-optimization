# Tuần 10, bước 4B — Giao thức tái huấn luyện để kiểm tra tái tạo

Ghi trước khi chạy. 4A đã được sinh viên xác nhận run
`efd45220cfcd4f38a6b6780a2db19d4e`, 126 artifact khớp, 772 tests
đạt và xem được báo cáo; commit `e40e029`.
[Kế hoạch đóng băng](week10_freeze_plan.md) vẫn giữ nguyên.

## Phạm vi và đầu vào

Chạy mới toàn bộ LightGBM phân vị tổng cho validation: ba bộ kỳ
tổng của L=3/7/14, sáu mốc refit mỗi bộ, ba phân vị mỗi mốc,
**54 lần fit**. Giữ seed 29, ngân sách 500 cây/bốn luồng, tập con,
đặc trưng, hậu xử lý và lưới đã khóa. Đây là kiểm tra tái tạo,
không phải thí nghiệm tìm tham số hoặc cải thiện mới.

Mỗi lần chạy có output/cache riêng ban đầu rỗng, không dùng lại
cache mô hình/dự báo cũ để gọi là fresh. Các mô hình/run được ghi
vào MLflow cục bộ qua pipeline hiện có; nguồn cũ không ghi đè.

Chỉ đọc sales/sell_price tới d_1773. Cần lịch đến d_1794 cho tổng
21 ngày sau mốc validation cuối: lấy calendar/sự kiện/SNAP M5
theo giả định biết trước và định danh SKU đã có, thêm dòng tương
lai với sales/price null. Không đọc nhãn hoặc giá bán test để
chuẩn bị dự báo. Các mốc refit vẫn chỉ học nhãn kết thúc trước/
tại cutoff; mọi dự báo origin chỉ dùng lịch sử có tới origin.

## Các kiểm tra phải đạt

1. Nguồn 4A FINISHED, checksum/code/cấu hình/phiên bản thư viện
   khớp; các lựa chọn và trạng thái test giữ nguyên. Không sửa
   source manifest 4A thành ready sau khi đã xuất.
2. So đủ khóa và metadata của 598.752 dự báo tổng; raw và phân
   vị sau xử lý đối chiếu rtol=atol=1e-12 trên cùng môi trường.
   Sai số tối đa/bitwise-equal được báo từng cột và L, không chỉ
   báo một điểm tổng hợp. Dung sai ghi trước, không nới sau lỗi.
3. Dựng lại ngưỡng từ dự báo fresh: mọi s/S/r/Q và tồn đầu
   validation phải khớp số nguyên chính xác nguồn.
4. Chạy lại 96.228 đường ứng viên; số nguyên, chi phí và cấu
   hình ứng viên khớp nguồn. Chọn lại độc lập từng họ cho đủ 81
   kịch bản từ validation; cả 72.171 dòng tham số/trạng thái và
   trạng thái đầu test đã khóa phải khớp chính xác 4A.
5. Lưu cache mới, lịch sử fit/run ID, bảng kiểm tra, code snapshot
   và checksum; xác nhận nguồn cũ và hash lựa chọn không đổi.

Nếu sai thì giữ FAILED, dữ liệu chẩn đoán và chặn bước test;
không đổi seed, hyperparameter, lưới, quy tắc chọn hoặc phép chấm
để tạo khớp. Run/time/cache path mới khác không phải sai lệch số học.

## Trạng thái sau khi chạy

Nếu đạt, có bằng chứng fresh_training_reproduced=True. Vẫn chờ
sinh viên chạy/xem/xác nhận rồi commit 4B; biên bản seal sau đó
gắn commit/code hash với nguồn 4A/4B trước khi 4C mở test tồn kho.
Không gắn tag cuối hoặc chạy test trong lệnh tái tạo này.

Việc tái tạo không làm các quy tắc combined/biên chưa đạt trở
thành hiệu quả; kết luận validation và giới hạn sản phẩm giữ nguyên.
