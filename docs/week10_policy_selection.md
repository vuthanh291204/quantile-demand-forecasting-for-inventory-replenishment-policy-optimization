# Tuần 10 — Thử cải tiến 1: chọn cấu hình trước giai đoạn đánh giá

## Giao thức ghi trước lần chạy thí nghiệm

Mục 2 đã được sinh viên xác nhận run `c6fe9dc5f5ce4027941dc667966521a3`,
15 artifact khớp tham chiếu, 738 tests đạt và xem được báo cáo.
Commit `263f2de` — `Compare validated inventory policies across training
demand segments`. Đọc mục tiêu, giả định và các mục phân tích tuần
10 trước bước này. Chưa đóng băng toàn bộ dự án hoặc mở test tồn kho.

Mục tiêu sản phẩm còn thiếu quy tắc lựa chọn/dự phòng trước kỳ.
Thí nghiệm này thử **một** quy tắc, ngân sách và điều kiện đo ở
[inventory_policy_selection.toml](../configs/inventory_policy_selection.toml).
Không mặc định quy tắc sẽ cải thiện hoặc tích hợp ngay sau khi có số.

1. Chỉ dùng L=3, lưu kho 20%/năm, phí đặt 0, mục tiêu lượng 95%
   để thử ban đầu trong phạm vi demo hiện có. Tất cả là giả định,
   không là tham số thực tế của Walmart.
2. Chia validation thành hai giai đoạn 84 ngày: chọn bằng
   d_1606–d_1689, chấm d_1690–d_1773. Cả hai giai đoạn đã nằm
   trong validation phát triển được xem trước, **không phải test độc lập**.
3. Giữ lưới 36 ứng viên mỗi cách ở tuần 6/9. Với mỗi SKU, chọn
   ứng viên rẻ nhất đạt 95% trong giai đoạn chọn. Phá hòa theo mức
   đáp ứng thấp hơn vẫn đạt, ít đơn hơn rồi candidate_id.
4. So bốn cách lựa chọn: chỉ ứng viên cố định, chỉ lịch sử, chỉ
   phân vị, và **combined** được chọn trong cả 108 ứng viên.
   Đây là lựa chọn cấu hình cố định cho cả giai đoạn sau, không
   chuyển phương pháp theo kết quả nhu cầu của ngày đang chấm.
5. Không có ứng viên đạt hoặc giai đoạn chọn không có nhu cầu:
   báo rõ không đủ bằng chứng để khuyến nghị, candidate_id null,
   không tự gán cấu hình chưa đạt thành phương án hợp lệ. Combined
   có thể chọn một họ khác khi họ phân vị/lịch sử không có ứng viên đạt.
6. Hai giai đoạn là hai episode với **trạng thái kho đầu giả định**,
   không ghép thành đường kho liên tục 168 ngày. Mỗi episode và mọi
   ứng viên dùng cùng tồn đầu mỗi SKU:
   `ceil(mean_56ngày_quákhứ*(L+7) + 2*std_tổng_Lngày_quákhứ)`;
   pipeline đầu rỗng. Tính tại d_1605 và d_1689 tương ứng. Không
   dùng nhu cầu sau mốc để chuẩn bị kho, không bỏ/đếm lại pipeline
   của một kho liên tục vì đây là hai snapshot giả định độc lập.
7. Giữ ngưỡng r/Q cố định từ train như nguồn; thống kê lịch sử và
   ngưỡng phân vị cập nhật hằng ngày đúng mốc. Tái dùng dự báo tổng
   và ngưỡng có checksum/cutoff đã kiểm tra; không học thêm, không
   cộng phân vị ngày. Quan sát đủ nhu cầu và giao hàng đủ như cũ.
8. Khóa danh sách lựa chọn trước khi chạy đánh giá 84 ngày sau.
   Replay mọi ứng viên đã chọn bằng simulator/metric gốc, đối chiếu
   với phép tính lô độc lập. Giữ cả tồn và pipeline cuối episode.

## Cách đọc kết quả và tiêu chí cải tiến

Báo đủ 297 SKU mỗi phương pháp: có/không khuyến nghị từ giai đoạn
chọn; khi chấm có/không nhu cầu, đạt/chưa đạt mục tiêu. Cấu hình
đạt trên giai đoạn chọn không bảo đảm đạt ở giai đoạn sau.

So combined với lịch sử trên **giao SKU đã có lựa chọn ở cả hai
trước giai đoạn chấm**. Không chỉ giữ các SKU đạt sau khi xem đáp
án. Tiền gồm lưu kho và phí đặt đang bật; không tính giá mua, lợi
nhuận, phạt thiếu, pipeline hay thanh lý cuối kỳ. Vẫn tính tiền
khi giai đoạn chấm có nhu cầu 0; fill rate và trạng thái đạt null.

Cổng đo để gọi là có tín hiệu cải tiến trong trial này đòi đồng
thời: giao nhóm không rỗng; combined có ít nhất bằng số SKU đạt
95%; macro fill và pooled fill không thấp hơn; tổng tiền thấp hơn
lịch sử. So sánh số chưa làm tròn. Đây là tiêu chí phát triển tự
chọn, **không bảo đảm cùng service từng SKU** hoặc độ chắc chắn
thống kê. Không dùng giảm tiền khi giảm service làm bằng chứng
trả lời câu hỏi cùng mức đáp ứng. Báo mọi điều kiện dù cổng đạt hay không.

Chưa lấy kết quả để thay Streamlit/planner hoặc chọn tiếp bằng test.
Nếu trial chưa đạt, giữ kết quả, chẩn đoán và ghi rõ trước quyết
định thí nghiệm khác. PyTorch vẫn là ứng viên, nhưng GRU ngày chưa
có đích tổng/đánh giá kho để thay backend trong trial này.
