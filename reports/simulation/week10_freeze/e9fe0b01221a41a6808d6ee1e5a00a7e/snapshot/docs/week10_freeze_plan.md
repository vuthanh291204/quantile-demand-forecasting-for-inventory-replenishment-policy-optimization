# Tuần 10 — Kế hoạch đóng băng, tái tạo và test tồn kho chính

Ngày 26/11/2026, sau hai trial validation đã xác nhận. Đây là kế
hoạch triển khai cụ thể, **chưa ghi nhận đã hoàn tất các bước**.
[Kết luận validation](../reports/week10_validation_conclusions.md).

## Trạng thái bằng chứng

Đã có phân tích lỗi, nhóm train và hai trial cải tiến với kết quả
giữ nguyên. Chưa profile combined/biên mới nào đạt cổng; không
chọn chúng làm quy tắc tốt hơn cho test hoặc demo. Git hiện chưa
có tag `v1.0-experiments`; test tồn kho chính và tái huấn luyện
đầy đủ để kiểm tra tái tạo vẫn còn phải làm.

File tiến độ sinh viên đang đánh dấu xong các đầu mục tuần 10.
Repo sẽ ghi trạng thái theo artifact thực tế; không tự sửa file
Downloads hoặc suy ra đã gửi kết quả cuối cho giảng viên.

## 4A. Khóa lựa chọn validation và giao thức trước test

Giữ tập con 297 SKU, seed mô hình 29, LightGBM tổng 500 cây/bốn
luồng, ba phân vị 0,50/0,90/0,95, refit 28 ngày và các đặc trưng
đã dùng. Giữ 36 ứng viên mỗi họ và lưới 81 giả định tuần 9.
Không thêm mô hình/đặc trưng/lưới sau khi xem test.

Với mỗi SKU/kịch bản/họ chính sách, chọn min tiền đạt mục tiêu
trên **toàn validation d_1606–d_1773**, cùng quy tắc phá hòa đã
có. Khóa W/k/bù hoặc q/scale/bù; không lấy cấu hình do matcher
ghép theo test. Cơ sở phải tái tạo lựa chọn độc lập tuần 6 trước
khi khóa phần còn lại.

Không có ứng viên đạt hoặc validation không có nhu cầu thì khóa
trạng thái không khuyến nghị và tham số/candidate_id null. Giữ
đủ 297 SKU mỗi họ/kịch bản; không tự chọn cấu hình bằng test cho
những SKU này. Trial combined chỉ là bằng chứng phát triển, không
được đưa vào danh sách chính sách đã chứng minh tốt hơn.

Khóa trước khi đọc nhãn test:

- Cấu hình, code/phiên bản thư viện, danh sách SKU, nguồn/hash của
  mọi lựa chọn và giả định, quy tắc chọn/không khuyến nghị.
- Ngưỡng cố định r/Q cho test tính **một lần từ quá khứ đến d_1773**
  bằng W/k/bù đã khóa, rồi giữ nguyên trong test. Các siêu tham số
  không thay; s/S lịch sử và phân vị tiếp tục cập nhật hằng ngày đúng mốc.
- Giá trị hàng dùng giá bán tại d_1773, giữ trong toàn test, chung
  giữa các chính sách trong mỗi SKU/kịch bản. Đây vẫn là giá đại diện.
- Tồn đầu mỗi SKU/L = ceil(mean_train56_tới1773*(L+7) +
  2*std_tổng_L_tới1773), pipeline đầu rỗng; chung mọi họ/ứng viên
  trong cùng L. Nguồn tính là 56 ngày quá khứ, tên train56 chỉ
  độ dài cửa sổ, không chỉ tập train cũ. Giữ đơn/tồn cuối kỳ.
- Test chính d_1774–d_1941, 168 ngày liên tục; thứ tự chạy cơ sở
  rồi đủ lưới đã khóa, không dừng vì kết quả bất lợi. Các trạng thái
  không khuyến nghị vẫn có dòng, không gán tiền so sánh hoặc fill 0/100%.

Bước 4A có thể kiểm tra replay toàn bộ 96.228 đường ứng viên
validation từ ngưỡng đã lưu để phát hiện sai lệch trước khóa.
**Replay với dự báo lưu không phải tái huấn luyện toàn bộ**; phải
ghi riêng phạm vi đã kiểm tra. Artifact 4A chưa tự cho phép gọi
đóng băng toàn bộ hoàn tất khi bước 4B chưa đạt.

## 4B. Xác nhận tái tạo và chốt phiên bản thực thi

Chạy mới phần huấn luyện/dự báo validation bằng cấu hình đã khóa,
cache riêng rỗng, không ghi đè cache lịch sử. So raw/phân vị xử
lý, ngưỡng, toàn bộ đường ứng viên và lựa chọn với nguồn.

- Dự báo số thực đối chiếu rtol/atol 1e-12 trên cùng môi trường;
  số nguyên ngưỡng/tồn/đáp ứng/đơn và lựa chọn phải khớp chính xác.
  Khác run_id/thời gian ghi không coi là khác kết quả số học.
- Không khớp thì giữ FAILED và chẩn đoán trước test; không tự
  nới sai số hoặc chọn lại cấu hình để bỏ qua vấn đề.
- Hoàn tất source snapshot, kiểm thử liên quan và các ca lỗi
  product; sinh viên chạy/xác nhận, commit tiếng Anh. Lưu biên bản
  gắn commit/code hash với manifest đã kiểm tra trước khi mở test.

## 4C. Đánh giá test từ cấu hình đã khóa

Mô hình đầu tiên chỉ dùng nhãn kết thúc tới d_1773; các lần refit
sau dùng quan sát đã xảy ra tới mốc. Không dùng điểm của cửa sổ
đang chấm để chọn cây/epoch, phân vị, scale, W hoặc k.

Chỉ calendar/sự kiện/SNAP tương lai được dùng theo giả định biết
trước. Giá/dữ liệu bán sau mốc bị che khi tạo đặc trưng; chỉ đọc
nhãn tương lai để chấm sau quyết định. Dự báo tổng cuối kỳ có thể
cần lịch tới d_1962 cho L=14+bù7; lấy từ calendar M5 đã biết,
không tạo/đọc nhãn bán hàng giả. Ngày 25/12: nhu cầu 0 và dừng
đặt, vẫn nhận hàng/tính ngày và lưu kho theo giả định cũ.

So chi phí trên cùng SKU có lựa chọn từ validation, giữ cả các
ca test không đạt mục tiêu. Báo fill thực tế, lượng mất bán, số
ngày thiếu và hai thành phần tiền. **Cùng mục tiêu hiệu chỉnh
không bảo đảm cùng mức đáp ứng thực tế trên test.**

Đối chiếu cùng đáp ứng trên test chỉ được lọc thụ động các đường
**đã khóa** có cùng lượng đáp ứng; báo nhóm/số mẫu và giới hạn
hậu kiểm. Không chạy matcher/chọn ứng viên khác bằng nhãn test.
Nếu không có đủ nhóm cùng service, ghi rõ chưa trả lời được câu
hỏi đó trên toàn tập, không sửa cấu hình hoặc tự nội suy để tạo ưu thế.

Mỗi lần chạy ghi nguồn, hash, manifest và toàn bộ thất bại. Không
ghi đè kết quả; retry do lỗi/tái tạo phải giữ cùng freeze và phân
biệt với lựa chọn tham số. Báo toàn bộ 81 kịch bản đã khóa; không
coi số ô thắng là xác suất hoặc mẫu độc lập.

## 5–6. Khóa kết quả cuối và Mốc 3

Sau khi sinh viên xác nhận test/tái tạo, cập nhật kết luận test
bên cạnh validation, giữ giới hạn và tiêu chí sản phẩm còn thiếu.
Gắn tag `v1.0-experiments` vào đúng commit đã kiểm chứng; không
gắn sớm hoặc di chuyển tag để che lịch sử. Chuẩn bị bảng cuối và
độ nhạy cho sinh viên tự báo giảng viên, ghi nhận phản hồi thực tế.

Demo tối thiểu đã có. Hoàn thiện cảnh báo/giới hạn sử dụng, trải
nghiệm, Docker và môi trường sạch ở tuần 11; không coi đóng băng
thực nghiệm là đã hoàn tất sản phẩm hoặc chứng minh hiệu quả kho thật.
