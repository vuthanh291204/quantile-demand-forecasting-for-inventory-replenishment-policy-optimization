# Tuần 10 — Đánh giá test hồi cứu cho sáu chính sách đã khóa

## Mục đích và giới hạn

Đánh giá sáu quy tắc chọn trên validation: q/k tham chiếu quanh fill 95%,
q/k toàn cục với sàn validation 95,5%, và q/k riêng theo ba nhóm doanh số
với sàn 95,5% ở từng nhóm. Đây là đánh giá chính sách đặt hàng; nó không
đo lại độ chính xác dự báo LightGBM.

Giai đoạn d_1774–d_1941 đã được xem trong một số phân tích test trước đây.
Vì vậy báo cáo phải gọi đây là **đánh giá hồi cứu**, không phải holdout
chưa từng mở. Runner không tìm tham số trên test, không chạy lưới test và
không đổi cấu hình sau khi xem kết quả.

## Sáu quy tắc đóng băng

| Phạm vi | Quantile | Historical |
|---|---:|---:|
| Tham chiếu quanh 95% | q=.42 | k=.45 |
| Toàn cục, chọn theo sàn 95,5% | q=.50 | k=.75 |
| Theo nhóm low/middle/high | q=.70/.60/.40 | k=.75/.75/.50 |

Các lựa chọn toàn cục/theo nhóm được xác nhận từ validation run
`b09c77f436e94cdea1922cca24d2c145`; điểm tham chiếu q=.42/k=.45 được
đối chiếu với điểm chạy thật của frontier validation run
`81ab26892e4f4a198bed5eccd97f66f3`. Phân nhóm giữ nguyên cột
`volume_group` đã tạo từ dữ liệu train. Không xếp hạng lại SKU.

Mô phỏng dùng cùng 297 SKU và 168 ngày; lead time 3 ngày, cửa sổ lịch sử
56 ngày, cover 7 ngày, scale 1, phí lưu kho năm 20% quy đổi theo 365 ngày,
phí đặt hàng 0 USD, mục tiêu fill test 95%. Mỗi quy tắc dùng cùng tồn đầu cho từng SKU, tính
từ lịch sử đến hết d_1773 theo công thức tồn đầu đã dùng trong hiệu chỉnh
(56 ngày, lead + cover 7 ngày, hệ số an toàn 2); không có hàng đang về.
Giá trị hàng được giữ tại giá bán d_1773. Hàng đặt cuối ngày về sau lead
time theo simulator hiện có. LightGBM refit mỗi 28 ngày, chỉ với nhãn đến
cutoff; các quantile được fit là .40, .42, .50, .60 và .70 (30 lần fit).

Chỉ số chính: pooled fill và tổng chi phí lưu kho/đặt hàng theo giả định.
Chỉ số phụ: macro fill, fill/chi phí theo nhóm, số đơn, tồn bình quân,
số SKU đạt mục tiêu. Bootstrap ghép cặp theo SKU, 10.000 lần lấy mẫu lại,
seed 29, báo khoảng percentile 95% cho chênh Quantile − Historical ở
cùng phạm vi chọn. Bootstrap không chứng minh tương đương khi khoảng chứa
0. Không dùng số SKU/thắng-thua làm mẫu độc lập.

Không gồm tiền mua hàng, phạt mất bán hay giá trị thanh lý. Chi phí là
chi phí lưu kho/đặt hàng trong mô phỏng, không phải tiền tiết kiệm ngoài
kho thực tế.

## Trình tự chạy

Chạy preflight trước. Bước này chỉ kiểm tra artifacts validation và đọc
quan sát đến d_1773; không nạp nhãn test, không huấn luyện và không chấm:

```powershell
python -m src.simulation.run_week10_shared_policy_test
```

Mở `report.md` trong thư mục `reports/simulation/week10_shared_policy_test_preflight/<RUN_ID>/`.
Sau khi xác nhận ứng viên, mã phải được commit. Tiếp đó mới chạy một lần:

```powershell
python -m src.simulation.run_week10_shared_policy_test --execute --preflight-run-id <RUN_ID>
```

`--execute` yêu cầu mã/cấu hình đã commit, working tree sạch cho các tệp
thực thi và preflight khớp hash hiện tại. Runner ghi seal trước khi nạp
nhãn test. Nếu lỗi, giữ artifacts trạng thái FAILED; không đổi tham số
hoặc chạy lại để chọn kết quả tốt hơn.
