# Dự báo doanh số từng ngày — đối chứng phân vị lịch sử 56 ngày

Ngày 22/12/2026. **Kết quả kiểm tra cục bộ; sinh viên yêu cầu commit trực tiếp.**
Chưa nhận output sinh viên tự chạy lại hoặc xác nhận đã xem báo cáo.
Đây là phần bổ sung cho dự báo ngày tuần 4, không đánh giá tồn kho.
[Giao thức và lệnh chạy](../docs/daily_quantile_baseline.md),
[báo cáo chi tiết](quantiles/baseline_comparison/8463e48a1e1c43db8b8f4199b5998283/report.md),
[metadata/checksum](quantiles/baseline_comparison/8463e48a1e1c43db8b8f4199b5998283/run_info.json).

## Thiết kế

Baseline dùng phân vị thực nghiệm q05/q50/q90/q95 của 56 ngày lịch
kết thúc tại mỗi mốc dự báo, nội suy linear; giữ ngày bán 0, loại ngày
đóng cửa. Cùng bốn phân vị được giữ cố định cho 28 ngày tiếp theo.
56 ngày được chốt trước lần so sánh, không tìm tham số theo test.

LightGBM dùng nguyên dự báo validation/test tuần 4 đã lưu. Chấm cùng
297 SKU, cùng sáu cửa sổ mỗi tập, cùng quy ước đóng cửa và scorer gốc.
Tính trung bình cửa sổ trong SKU rồi trung bình đều qua SKU; đây
không phải phép gộp trực tiếp mọi quan sát khi cửa sổ dài khác nhau.
Test đã xem, nên kết quả là đối chiếu bổ sung hồi cứu, không phải
holdout mới. Không fit mô hình hoặc tạo MLflow run.

## Kết quả chính

Pinball thấp hơn tốt hơn ở cùng mức và dữ liệu. Trung bình bốn mức
dùng trọng số đều cho q05/q50/q90/q95 ở cả hai phương pháp.

| Tập | Pinball lịch sử 56 ngày | Pinball LightGBM | Thay đổi LightGBM so baseline |
|---|---:|---:|---:|
| Validation | 0,412667 | 0,392214 | −4,9564% |
| Test đã xem | 0,441683 | 0,416593 | −5,6807% |

Trên test, pinball LightGBM thấp hơn ở q50 **7,5166%**, q90 **4,5531%**,
q95 **6,2614%**, nhưng cao hơn ở q05 **4,1045%**. Không nói mọi phân vị
đều cải thiện. Validation thấp hơn ở cả bốn mức.

| Chỉ số test | Lịch sử 56 ngày | LightGBM |
|---|---:|---:|
| Độ phủ khoảng danh nghĩa 90% | 93,0109% | 94,2850% |
| Độ rộng trung bình | 5,399158 | 6,146186 |
| Crossing | 0% | 3,4866% |
| SKU coverage dưới 90% | 64/297 | 27/297 |

LightGBM có ít SKU bị phủ dưới 90% hơn, nhưng khoảng rộng hơn khoảng
13,84% và vẫn có crossing. Cả hai có coverage tổng cao hơn danh nghĩa;
không coi coverage cao hơn là luôn hiệu chỉnh tốt hơn. Số bán rời rạc
và nhiều số 0 ảnh hưởng cách đọc coverage, nhất là q05 bằng 0.

## Kết quả theo mức bán

Ba nhóm 99 SKU/nhóm được tạo bằng thống kê chỉ từ train, như tuần 4.
Trên test đã xem, pinball trung bình bốn mức LightGBM thấp hơn baseline:

- Nhóm bán thấp: **1,4335%**.
- Nhóm bán vừa: **2,5267%**.
- Nhóm bán cao: **7,5643%**.

Trong phép so sánh này, lợi thế tương đối về pinball rõ hơn ở nhóm bán
cao. Đây là so mô hình với baseline trong từng nhóm, không lấy lỗi tuyệt
đối giữa các nhóm khác quy mô để kết luận nhóm nào dễ dự báo. Chưa kiểm
định độ chắc chắn và chưa suy thành quy tắc chọn mô hình cho kỳ sau.
Không diễn giải thành lợi ích chi phí đặt hàng.

## Kiểm tra và trạng thái

Run `8463e48a1e1c43db8b8f4199b5998283` FINISHED. Cả hai phương pháp
có 49.896 dự báo/tập; chấm 49.896 quan sát validation và 49.599 test.
Điểm LightGBM tính lại ở cả raw/clipped khớp summary gốc. Checksum
tất cả nguồn, dữ liệu và mã đọc trong lần chạy giữ nguyên trước/sau.
Baseline có 55 ngày mở cửa tại hai mốc lịch sử test chứa ngày 25/12;
không lấy thêm ngày để bù. Có CSV audit từng cửa sổ.

Thời gian tính và ghi kết quả **5,40 giây**, không gồm khởi động Python
và import thư viện. Toàn repo **846 tests đạt**, gồm 12 ca kiểm tra mới,
trong 209,86 giây; một cảnh báo MLflow/SQLAlchemy cũ. Ruff đạt.
Pytest cache tùy chọn bị tắt vì thư mục cache hiện có không ghi được,
không bỏ test. [Biên bản kiểm tra riêng](quantiles/baseline_comparison_verification.json).
Sinh viên yêu cầu "commit đi bạn" sau khi trao đổi kết quả; cho phép
commit phần đã kiểm tra mà không chờ output chạy lại. Không diễn giải
yêu cầu này thành bằng chứng sinh viên đã chạy hoặc xem báo cáo.
[Bản ghi yêu cầu commit](quantiles/baseline_comparison_commit_authorization.json).

Một baseline đơn giản chưa đại diện mọi cách dự báo khoảng. Kết quả
cho bằng chứng LightGBM tốt hơn baseline này về pinball trung bình;
chưa chứng minh ưu thế toàn diện hoặc ý nghĩa thống kê.
