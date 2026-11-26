# Tuần 10, bước 4C — Giao thức thực thi test tồn kho

Ghi trước khi mở nhãn test tồn kho chính. 4B được sinh viên chạy/xem/xác
nhận, commit `f762ea5`: 54 lần fit validation mới, dự báo và lựa chọn
khớp nguồn, 798 tests đạt. Nguồn 4A/4B không sửa thành ready sau xác nhận.
[Kế hoạch gốc](week10_freeze_plan.md) và [kết luận validation](../reports/week10_validation_conclusions.md)
giữ nguyên; giao thức này cụ thể hóa mã chạy, không mở lưới mới.

## Trình tự trước lần chấm đầu

Lệnh `python -m src.simulation.run_frozen_test` mặc định chỉ kiểm tra
chuẩn bị. Nạp số bán/giá đến d_1773, kiểm tra lịch biết trước tới d_1962,
toàn bộ trạng thái từ 4A, nguồn 4B đã xác nhận, checksum và mã thực thi.
Không huấn luyện hoặc đọc nhãn test. Lưu báo cáo chuẩn bị UUID riêng.

Sinh viên chạy/xem/xác nhận phần mã này rồi commit tiếng Anh. Chế độ
`--execute` chỉ được chạy sau đó: yêu cầu toàn bộ mã/cấu hình/test/giao
thức thực thi đã được Git theo dõi và khớp HEAD, commit 4B là tổ tiên
HEAD. Trước khi nạp nhãn test, xuất biên bản seal mới chứa commit HEAD,
hash từng file, nguồn và checksum đầu vào/4A/4B. Giữ seal, snapshot mã
và lịch sử chạy; có lỗi thì giữ FAILED, không ghi đè nguồn.

## Dự báo và mô phỏng đã cố định

- Giữ 297 SKU và đủ 81 giả định, thứ tự cơ sở scenario_010 rồi phần
  còn lại theo mã; không dừng vì kết quả bất lợi. Mỗi SKU/họ chỉ chạy
  cấu hình đã khóa bằng validation, không thử toàn lưới trên test.
- Test d_1774–d_1941 liên tục 168 ngày. Refit 28 ngày, cutoff lần lượt
  1773/1801/1829/1857/1885/1913. Mỗi L dùng mô hình tổng hiện có: ba
  phân vị 0,50/0,90/0,95, 500 cây, bốn luồng, seed 29; 54 lần fit mới.
  Không early stopping hoặc chọn cây/epoch bằng điểm test.
- Offline backtest nạp các quan sát test sau seal để mô phỏng/chấm và
  làm lịch sử cho các mốc sau. Fit luôn cắt tại cutoff, predict chỉ đưa
  lịch sử đến cuối block; pipeline tạo đặc trưng từng origin chỉ dùng
  quan sát tới origin đó. Giá và số bán sau origin bị che; calendar,
  sự kiện/SNAP tương lai biết trước là giả định. Không dùng điểm test
  để đổi tham số, mô hình, quy tắc chọn hoặc lựa chọn đã khóa.
- R/Q cố định đọc đúng từ 4A, không tính lại bằng test. (s,S) lịch sử
  dùng cửa sổ tới cuối ngày đặt; phân vị dùng tổng nhu cầu tương lai
  đã dự báo tại origin, không cộng các phân vị từng ngày. Lượng đặt
  nguyên, nhận hàng → bán/mất bán → đặt cuối ngày, hàng về t+L.
- Tồn đầu/giá trị hàng lấy từ 4A qua d_1773, pipeline rỗng; chung giữa
  các họ. Giá bán đại diện giá trị hàng, chi phí lưu kho 10/20/30% năm,
  phí đặt 0/0,1/1 USD, L=3/7/14, mục tiêu 90/95/98% là giả định.
  Hàng/đơn cuối kỳ giữ trong nhật ký; không gán giá trị thanh lý hoặc
  phạt mất bán. Ngày 25/12 nhu cầu 0/dừng đặt, vẫn nhận hàng/lưu kho.

## Bảng kết quả và so sánh

Giữ đủ 72.171 dòng SKU/kịch bản/họ. Validation không có nhu cầu hoặc
không có ứng viên đạt thì không khuyến nghị: candidate/tham số và
chi phí/fill test null, không chọn lại bằng test. Validation có lựa
chọn nhưng test không có nhu cầu vẫn tính tiền mô phỏng; fill và đạt
mục tiêu không xác định. Test không đạt mục tiêu vẫn giữ trong báo cáo.

Báo coverage/trạng thái mọi SKU, tiền lưu kho/đặt hàng, fill macro và
pooled, lượng mất bán/ngày thiếu, tồn/hàng đang về cuối kỳ. Nhóm riêng
từng họ chỉ mô tả khả năng cung cấp khuyến nghị; so tiền chính trên
giao nhóm có khuyến nghị của cả ba họ **đã biết từ validation**.

Cùng mục tiêu hiệu chỉnh không bảo đảm cùng fill thực tế. Bảng cùng
mức đáp ứng chỉ **lọc thụ động** các đường khóa có nhu cầu test dương
và cùng số đơn vị đáp ứng ở cả ba họ, không yêu cầu test đạt mục tiêu
để được giữ. Không matcher/chọn ứng viên khác, không nội suy, không
chọn theo tiền test. Báo rõ số SKU/nhóm và giới hạn hậu kiểm; nhóm
rỗng vẫn có dòng với tiền/chênh lệch null. Báo đủ 81 ô; số ô thắng
không phải xác suất hoặc 81 mẫu độc lập.

## Điểm dừng

Chuẩn bị → sinh viên xác nhận/commit mã → seal và chạy test → sinh
viên xác nhận kết quả/commit → kết luận test và tag cuối. Lượt chuẩn
bị chưa có seal cho phép chấm; lệnh này không tự gắn tag hoặc thay demo.
Các trial combined/biên chưa đạt vẫn chưa được nhận làm cải tiến.
