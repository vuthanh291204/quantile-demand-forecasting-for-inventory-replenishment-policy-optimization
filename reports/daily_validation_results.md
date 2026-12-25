# Dự báo doanh số ngày trên cửa sổ chung 1.000 ngày

LightGBM đạt RMSSE thấp hơn ETS ở cả 6 đợt validation. Mô hình có RMSSE thấp nhất lại dự báo thiếu 7,53% tổng lượng bán. Vì vậy có hai dự báo điểm đáng thử trong mô phỏng tồn kho, gồm dự báo gốc và dự báo hiệu chỉnh theo sai lệch của các đợt trước.

## Dữ liệu và cách đánh giá

- 297 chuỗi sản phẩm–cửa hàng đã từng bán trước d_942. Chỉ dùng lịch sử trước mốc này để xác nhận hoạt động. Giữ các ngày bán 0 sau mốc, kể cả khi chúng xuất hiện ở đầu chuỗi.
- Cửa sổ chung từ d_942 đến d_1941. Train ban đầu gồm 664 ngày đến d_1605. Dự báo trực tiếp 28 ngày từ mỗi mốc, sau đó mở rộng lịch sử thêm 28 ngày. Sáu đợt validation từ d_1606 đến d_1773 có tổng cộng 49.896 dự báo. Không dùng doanh số hoặc giá của giai đoạn test trong các lần chạy này.
- Mỗi mẫu ghép một chuỗi, ngày chốt và khoảng cách h từ 1 tới 28 với doanh số ngày chốt + h. Chỉ dùng giá và lịch sử bán đến ngày chốt. Các biến lịch của ngày đích được biết trước. Các khối nhãn huấn luyện kết thúc chậm nhất vào ngày chốt. Quy mô tăng từ 182.952 lên 224.532 mẫu.
- Tính sai số từng chuỗi trong từng đợt rồi lấy trung bình. Mẫu số RMSSE dựa trên biến động giữa các ngày liên tiếp của toàn bộ lịch sử chung đã quan sát. Chuỗi FOODS_2_177_TX_2_evaluation có lịch sử không đổi nên RMSSE chỉ xác định cho 296 chuỗi. Các chỉ số khác vẫn tính cho cả 297 chuỗi. Ngày đóng cửa 25/12 được bỏ qua khi tính trung bình bán và chấm điểm.
- Tập con ban đầu từng được chọn với thông tin toàn kỳ. Giữ nguyên danh sách để đối chiếu, không dùng thống kê toàn kỳ làm đặc trưng. Các cấu hình được lựa chọn trên validation, chưa chứng minh hiệu quả trên dữ liệu độc lập.

## Dự báo điểm

| Phương pháp | RMSSE ↓ | MAE ↓ | RMSE ↓ | sMAPE ↓ | Sai lệch tổng 28 ngày |
|---|---:|---:|---:|---:|---:|
| Trung bình trượt 28 ngày | 0,7058 | 1,5342 | 1,9549 | 113,56% | −0,82% |
| ETS theo tuần | 0,7024 | 1,4658 | 1,8883 | 122,49% | +4,69% |
| Trung bình mũ EWM 10 | 0,7018 | 1,5068 | 1,9213 | 123,10% | +1,95% |
| LightGBM block_rate | **0,6901** | **1,4387** | **1,8684** | 131,30% | −7,53% |
| LightGBM hiệu chỉnh | 0,6942 | 1,4643 | 1,8785 | 130,28% | +0,78% |

Sai lệch tổng bằng tổng dự báo chia tổng bán thực tế rồi trừ 1. Chỉ số này có thể che khuất sai lệch trái chiều giữa các mặt hàng. MAE và RMSE tính bằng đơn vị hàng. LightGBM còn kém ETS về sMAPE.

**Cách học của block_rate.** Tính mức bán nền bằng trung bình mũ tối đa 112 ngày gần nhất, trọng số giảm một nửa sau 10 ngày. Đặt b bằng mức nền với sàn 0,1 để tránh chia cho 0. Mô hình học tỷ lệ doanh số ngày đích trên b rồi nhân kết quả với b và chặn dưới tại 0.

- Tám biến ngữ cảnh gồm cửa hàng, ngành hàng, thứ, ngày trong tháng, sự kiện, đóng cửa, SNAP và h. Chúng giúp học khác biệt về lịch mua hàng giữa địa điểm và thời điểm.
- Năm biến lịch sử gồm mức bán nền, tỷ lệ ngày mở cửa không bán được hàng trong 56 ngày, sức bán cùng thứ so với trung bình, tỷ lệ trung bình 28 ngày so với tối đa 112 ngày và số ngày kể từ lần bán gần nhất trong tối đa 112 ngày. Những biến này mô tả mức bán, nhịp tuần, xu hướng và bán gián đoạn.
- Dùng hồi quy bình phương sai số với trọng số b^1,5 / max(RMSE khối, 0,25). RMSE khối đo sai số giữa b và 28 nhãn đã quan sát trong từng khối train. Trọng số giảm ảnh hưởng của các khối khó dự đoán và có thể làm mô hình thiên về dự báo thấp. Không dùng trọng số này khi suy luận hay chấm điểm.
- Với cùng đặc trưng, dùng trọng số b cho RMSSE 0,7050. Chuyển sang trọng số theo khối cho RMSSE 0,6901. So với EWM 10 đơn thuần, RMSSE giảm 1,66%.

| Nhóm theo trung bình train | ETS | block_rate | Giảm RMSSE |
|---|---:|---:|---:|
| Bán thấp | 0,7143 | 0,7092 | 0,72% |
| Bán vừa | 0,6727 | 0,6621 | 1,57% |
| Bán cao | 0,7202 | 0,6992 | 2,91% |

Mỗi nhóm có 99 chuỗi. block_rate có RMSSE thấp hơn ETS ở 201/296 chuỗi tính được chỉ số này. [So sánh mọi phương pháp](daily_validation/f2a4b6cabb564abda5ebfee262e953cb/point_summary.csv) · [Theo đợt](daily_validation/f2a4b6cabb564abda5ebfee262e953cb/point_by_window.csv) · [Theo nhóm](daily_validation/f2a4b6cabb564abda5ebfee262e953cb/point_by_volume_group.csv)

## Dự báo khoảng

| Phương pháp | Pinball trung bình ↓ | Độ phủ Q05–Q95 | Độ rộng | Đảo phân vị |
|---|---:|---:|---:|---:|
| Phân vị lịch sử 56 ngày | 0,412667 | 93,62% | 5,11 | 0% |
| LightGBM gốc cửa sổ chung E0 | 0,388573 | 94,54% | 5,90 | 5,74% |
| E0 sau sắp thứ tự | 0,388053 | 94,63% | 5,94 | 0% |
| Thêm đặc trưng | 0,388511 | 94,37% | 5,73 | 7,13% |
| Thêm đặc trưng và sắp thứ tự | 0,387815 | 94,50% | 5,77 | 0% |
| Kết hợp rồi sắp thứ tự | **0,385676** | **94,50%** | **5,77** | **0%** |

Giữ hàm pinball chuẩn của LightGBM. Ngoài đặc trưng E0, bổ sung trung bình 56 và 112 ngày, trung bình mũ 14 ngày, xu hướng, độ lệch chuẩn, tỷ lệ bán 0, lượng bán trung bình ở ngày có bán, thời gian từ lần bán gần nhất, hai biến cùng thứ và ba biến IQR. Các cửa sổ sử dụng tối đa số ngày có sẵn từ d_942.

Trong 56 ngày lịch sử, tính Q1 và Q3 trên những ngày mở cửa có bán. Khi có ít nhất 10 quan sát dương và Q3 > Q1, dùng ngưỡng Q3 + 1,5 × (Q3 − Q1). Ba biến IQR gồm trung bình có giới hạn trên theo ngưỡng, số lần vượt và cờ vượt ở ngày chốt. Giữ nguyên nhãn và lịch sử gốc. Thử nghiệm đánh giá cả nhóm đặc trưng, chưa tách riêng tác dụng của IQR.

Ở mô hình bổ sung đặc trưng, Q90 và Q95 tốt hơn nhưng Q50 kém hơn. Cấu hình kết hợp lấy Q05 và Q50 từ E0, Q90 và Q95 từ mô hình bổ sung rồi sắp tăng dần bốn giá trị từng ngày và chặn dưới tại 0. Tỷ lệ đảo về 0 do bước xử lý này. Pinball trung bình giảm 0,75% so với E0 và 6,54% so với lịch sử. Có cải thiện ở 5/6 đợt so với E0. Độ phủ còn cao hơn mức danh nghĩa 90% và khoảng vẫn rộng hơn baseline lịch sử.

[Chỉ số theo phân vị](daily_validation/f2a4b6cabb564abda5ebfee262e953cb/interval_summary.csv) · [Theo đợt](daily_validation/f2a4b6cabb564abda5ebfee262e953cb/interval_by_window.csv)

## Dự báo dùng để thử trong chính sách (s,S)

Đợt đầu giữ nguyên dự báo. Từ đợt sau, nhân block_rate với tổng bán thực tế chia tổng dự báo gốc của **các đợt đã kết thúc** trên toàn bộ chuỗi. Khi mẫu số bằng 0, hệ số là 1. RMSSE sau hiệu chỉnh thấp hơn ETS ở 5/6 đợt. Với ba ngày đầu, sai lệch tổng giảm từ −10,41% xuống −2,33%. ETS đạt +0,37% trên cùng ba ngày. Với mười ngày đầu, sai lệch sau hiệu chỉnh là +0,55%.

Đề xuất kiểm chứng trong mô phỏng bằng cách giữ quy tắc đặt khi vị thế kho ≤ s, đặt đến S. Thay trung bình nhu cầu trong thời gian chờ bằng tổng dự báo điểm cho L ngày đầu và phần bù bằng tổng dự báo điểm của 7 ngày kế tiếp. Ban đầu giữ mức dự phòng lịch sử k × σ_L để đo tác động riêng của dự báo điểm. Sau đó có thể thử dùng độ rộng khoảng để điều chỉnh dự phòng. Không cộng Q95 ngày thành Q95 tổng và không suy diễn mức đáp ứng từ độ phủ.

[Đầu ra từng ngày](daily_validation/11c0d26828f142949606524d391e4a15/daily_valid.parquet) có một dòng cho mỗi chuỗi và ngày đích tại 6 mốc, chưa đủ cho mô phỏng cần dự báo mới mỗi ngày. [Hệ số từng đợt](daily_validation/11c0d26828f142949606524d391e4a15/factors.csv) · [Sai lệch và sai số](daily_validation/11c0d26828f142949606524d391e4a15/forecast_summary.csv)

## Tái lập

Chạy từ thư mục dự án với môi trường Python đã cài và dữ liệu đã xử lý.

```powershell
python -m src.evaluation.run_daily_forecasts
python -m src.evaluation.refine_daily
python -m src.evaluation.calibrate_daily
python -m pytest tests/test_daily_forecasts.py -q -p no:cacheprovider
```

Mỗi lệnh thí nghiệm tạo thư mục mới. Hai lệnh sau dùng các kết quả tham chiếu đã lưu và kiểm tra mã băm trước khi chạy. Có thể chạy độc lập từng lệnh. Demo và kết quả mô phỏng cũ chưa sử dụng dự báo này.
