# So sánh chính sách đặt hàng từ dự báo ngày và thống kê lịch sử

**P1 có chi phí thấp nhất khi hiệu chỉnh trên cả kỳ. P3a có kết quả đáng chú ý khi khóa hệ số từ nửa đầu kỳ.** Tại sàn hiệu chỉnh 95,5%, P3a đáp ứng 95,08% nhu cầu trong 84 ngày tiếp theo, chi phí thấp hơn thống kê lịch sử 5,89%. Với sàn hiệu chỉnh 95%, P3a chỉ đạt 94,67%. Cả hai phép thử dùng validation đã tham gia phát triển mô hình. Chưa có bằng chứng đủ mạnh để tự động thay chính sách cũ.

## Thiết kế

Mô phỏng 297 chuỗi sản phẩm–cửa hàng, 168 ngày d_1606–d_1773, tổng nhu cầu 113.186 đơn vị. Đầu ngày nhận hàng, bán theo lượng có sẵn, ghi nhận phần thiếu là mất bán. Cuối ngày mở cửa, nếu vị thế kho (hàng còn + hàng đang về) ≤ s thì đặt đến S. Đơn về sau 3 ngày. Mỗi lần chạy dùng chung tồn đầu tính từ 56 ngày trước kỳ, hệ số dự phòng 2, không có đơn đang về. Tồn kho và đơn đang về được giữ xuyên suốt mỗi kỳ mô phỏng.

Với mỗi ngày chốt t, lấy dự báo ngày t+1 đến t+10. Gọi M là nhu cầu trong 3 ngày chờ, G là lượng bù 7 ngày tiếp theo, B là mức biến động dùng tính dự phòng. Ngưỡng của mọi chính sách là `s = ceil(M + k × B)` và `S = s + max(1, ceil(G))`.

| Mã | M và G | B |
|---|---|---|
| H | M là trung bình các tổng 3 ngày chồng lấn trong 56 ngày gần nhất. G bằng 7 lần trung bình ngày của cùng lịch sử. | Độ lệch chuẩn mẫu của các tổng 3 ngày đó |
| P1 | Tổng dự báo điểm block_rate cho ngày 1–3 và ngày 4–10 | Như H |
| P2 | Như P1, nhân cả hai tổng với hệ số hiệu chỉnh sai lệch | Như H |
| P3a | Như P1 | Độ phân tán từ E5 |
| P3b | Như P2 | Độ phân tán từ E5 |

E5 là bộ mô hình phân vị ngày. Để đo đóng góp riêng của E5, so P3a với P1 và P3b với P2. Mỗi ngày, sắp thứ tự các phân vị E5 và chặn dưới tại 0. B của P3 bằng căn tổng bình phương ba khoảng cách Q95 − Q50 của ba ngày chờ. Đây là một cách thử để phản ánh độ bất định phía trên. B không có diễn giải xác suất 95% hay độ lệch chuẩn của tổng. Hệ số k được chọn riêng cho từng chính sách, không so sánh k giữa hai cách tính B.

Dùng lại sáu bộ mô hình đã huấn luyện trên lịch sử chung từ d_942. Cập nhật đặc trưng mỗi ngày bằng doanh số đến ngày chốt, gồm cả nhu cầu được quan sát trong bộ dữ liệu khi mô phỏng hết kho. Giả định này cho phép so cùng tín hiệu nhu cầu giữa các chính sách. Khi áp dụng cho cửa hàng chỉ quan sát lượng bán được, cần xử lý mất bán. Dự báo hiệu chỉnh dùng tỷ lệ tổng thực tế trên tổng dự báo điểm gốc của các đợt 28 ngày đã kết thúc, dùng 1 ở đợt đầu. Sau d_1773, chỉ dùng lịch đã biết để tạo các ngày đích, không dùng giá hay doanh số test.

Chi phí USD gồm lưu kho theo giá bán tại d_1605 × 20%/365 mỗi ngày và phí đặt đơn bằng 0. Không tính tiền mua hàng, phạt mất bán hoặc thanh lý. Mức đáp ứng gộp bằng tổng lượng bán được chia tổng nhu cầu. Mỗi phương pháp thử k từ 0 đến 2 bước 0,01. Chọn điểm mô phỏng rẻ nhất đạt sàn, không nội suy. Giá trị k là tham số thử nghiệm, không phải xác suất.

## 1. So với mức đáp ứng thực tế của H cũ

Đã tái tạo đúng 6 cấu hình H trong [bảng tham chiếu cũ](simulation/week10_fill_cost_frontier/81ab26892e4f4a198bed5eccd97f66f3/global_sweep_points.csv). Lấy mức đáp ứng gộp của H với k = 0,45 làm sàn chung, tương đương 107.892/113.186 đơn vị. Kết quả dưới đây được chọn và chấm trên cùng 168 ngày.

| Chính sách | k | Đáp ứng gộp | Chi phí USD | So với H | Thiếu (đơn vị) | Số đơn | Chuỗi đạt 95% |
|---|---:|---:|---:|---:|---:|---:|---:|
| H | 0,45 | 95,323% | 995,50 | — | 5.294 | 4.959 | 165 |
| P1 | 0,23 | 95,361% | 969,63 | −2,60% | 5.251 | 4.599 | 156 |
| P2 | 0,02 | 95,348% | 1.024,30 | +2,89% | 5.265 | 4.270 | 153 |
| P3a | 0,13 | 95,366% | 980,08 | −1,55% | 5.245 | 4.619 | 163 |
| P3b | 0,01 | 95,335% | 1.024,61 | +2,92% | 5.280 | 4.268 | 153 |

Có 291 chuỗi phát sinh nhu cầu. P1 giảm chi phí 25,87 USD so với H và thiếu ít hơn 43 đơn vị, nhưng ít hơn 9 chuỗi đạt 95%. P3a tốn thêm 10,45 USD so với P1, đáp ứng thêm 6 đơn vị và có thêm 7 chuỗi đạt 95%. Phần tiết kiệm của P1 tập trung ở nhóm bán cao, chi phí giảm 3,69% và đáp ứng tăng 0,18 điểm phần trăm. Ở nhóm bán thấp, chi phí tăng 2,41% và đáp ứng giảm 0,42 điểm. Nhóm được chia theo sức bán trên d_942–d_1605.

Lấy mẫu lại 5.000 lần theo cặp chuỗi và giữ nguyên k, khoảng 95% cho chênh lệch chi phí so với H là [−6,88%, +2,64%] với P1 và [−6,01%, +4,01%] với P3a. Cả hai đều chứa 0. Phép kiểm tra này chưa tính đến sự bất định khi chọn k hay thay đổi giai đoạn.

Nếu chỉ yêu cầu sàn 95% trên cả kỳ, H có chi phí 994,17 USD, P1 là 961,95 USD và P3a là 971,70 USD. Mức đáp ứng của P1 và P3a khi đó lần lượt là 95,11% và 95,19%, thấp hơn H ở 95,29%. P2 và P3b cùng chọn k = 0 nên cho cùng kết quả. Đây là lý do cần đối chiếu thêm tại mức đáp ứng thực tế của H.

## 2. Khóa k trước khi đánh giá giai đoạn sau

Chọn k chỉ trên d_1606–d_1689, khóa k rồi chấm d_1690–d_1773. Mọi chính sách bắt đầu giai đoạn sau bằng cùng trạng thái kho mới tính từ lịch sử tới d_1689. Các dự báo và hệ số hiệu chỉnh tiếp tục cập nhật từ quan sát đã có. Mục tiêu đánh giá là 95% ở cả hai cột. Sàn 95,5% khi chọn k là phép thử thêm biên an toàn 0,5 điểm phần trăm.

| Chính sách | k từ sàn 95% | Đáp ứng sau | USD sau | k từ sàn 95,5% | Đáp ứng sau | USD sau |
|---|---:|---:|---:|---:|---:|---:|
| H | 0,33 | 94,52% | 491,67 | 0,46 | 95,23% | 502,73 |
| P1 | 0,10 | 94,58% | 469,23 | 0,17 | 94,70% | 474,35 |
| P2 | 0,00 | 95,44% | 514,25 | 0,08 | 95,73% | 520,58 |
| P3a | 0,08 | 94,67% | 474,06 | 0,11 | 95,08% | 473,14 |
| P3b | 0,00 | 95,44% | 514,25 | 0,04 | 95,67% | 520,86 |

Ở sàn 95,5%, P3a rẻ hơn H 29,60 USD nhưng thiếu thêm 86 đơn vị. So với P1, P3a rẻ hơn 1,21 USD và thiếu ít hơn 211 đơn vị. P2 và P3b đạt 95% ở cả hai cấu hình, đổi lại chi phí cao hơn H. Chưa nên kết luận E5 luôn giảm chi phí.

## Tệp kết quả

- [Bảng so sánh bốn mức đáp ứng](simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90/validation_comparison.csv) và [toàn bộ lưới k](simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90/validation_grid.csv)
- [Kết quả theo nhóm](simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90/validation_groups.csv) và [khoảng chênh lệch theo cặp](simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90/paired_intervals.csv)
- [Kiểm tra sau khi khóa k](simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90/later_comparison.csv) và [theo nhóm](simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90/later_groups.csv)
- [Thành phần dự báo mỗi ngày](simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90/components.parquet) và [cấu hình, nguồn dữ liệu](simulation/daily_policies/720b52d9631245bdb4e84d9838e06f90/run_info.json)

Chạy `python -m src.simulation.run_daily_policies` trong môi trường dự án để tạo một lần chạy mới. Cần dữ liệu M5 đã xử lý, lịch gốc và các mô hình cục bộ đã lưu của lần chạy điểm `f2a4b6cabb564abda5ebfee262e953cb` và E5 `60927012ef3c48868659e0a59d0e3e0d`. Chương trình kiểm tra mã băm của 30 mô hình, đối chiếu 10 ngày đầu tại từng mốc với dự báo lưu sẵn và kiểm tra lại H. Không thay đổi ứng dụng hay kết quả trước đây.
