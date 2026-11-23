# Tuần 8 — Ghép dự báo, đặt hàng và demo tối thiểu

**Mục 1 commit `3c4735d`, mục 2 commit `5239573`;
mục 3 commit `0343c1c`, mục 4 commit `c66f0c6`;
mục 5 commit `938fecc`; mục 6 commit `ff7dfcc`.
Mục 7 đã chuẩn bị báo cáo, chờ sinh viên gửi/trình bày và ghi nhận góp ý.**
Đọc [mục tiêu](project_objectives.md), [giả định](assumptions.md),
[bàn giao tuần 7](week8_handoff.md) và file tiến độ sinh viên cung cấp
ở `D:\Downloads\do_an_3_tien_do.md`.

## Các đầu mục và thứ tự xác nhận

1. **Xuất dự báo và adapter nạp:** LightGBM/GRU theo ngày, LightGBM
   tổng nhu cầu; kiểm tra nguồn, khóa, mốc học và phạm vi được hỗ trợ.
2. **Ghép đặt hàng và mô phỏng:** nhận tồn cuối ngày/hàng đang về,
   giải thích một quyết định, rồi chạy ba chính sách trên cùng đầu vào.
   Cố định và lịch sử không dùng mô hình dự báo nên không nhân bản
   thành các cặp mô hình giả; GRU chưa có phân vị tổng để đặt hàng.
3. **So chi phí ở mức đáp ứng thực tế gần nhau:** chốt cách ghép và
   dung sai bằng validation trước chạy; báo cả trường hợp không ghép
   được. Cùng vượt mục tiêu 95% chưa nghĩa là đáp ứng thực tế bằng nhau.
4. **Kiểm tra vài chuỗi bằng tay và bằng nhật ký:** đối chiếu đặt/nhận/
   thiếu/tồn, ngày ra quyết định và việc dùng hàng đang về.
5. **Bảng tổng hợp:** chi phí cùng mức đáp ứng thực tế, số chuỗi được
   so sánh, không có nhu cầu và chưa tìm thấy cấu hình đạt trong lưới.
6. **Demo Streamlit tối thiểu:** chọn chuỗi/ngày → nhập kho/hàng về →
   xem dự báo → đề xuất đặt/ngày về → mô phỏng và bảng so sánh.
7. **Mốc 2:** chuẩn bị kết quả và câu hỏi xin góp ý; sinh viên tự gửi
   giảng viên. Không coi demo đã hoàn tất từ việc xuất file.

Với mỗi mục có code: kiểm tra cục bộ → gửi lệnh → chờ output/xác nhận
của sinh viên → commit tiếng Anh → mới làm mục sau. Mục 2 có thể chia
nhỏ phần quyết định và phần chạy nhiều ngày nếu cần để dễ kiểm tra.
Giữ validation trong tuần 8–9; test tồn kho chính sau đóng băng tuần 10.

Mục 6: [demo Streamlit và lệnh xác nhận](week8_streamlit.md).
Đã triển khai luồng cục bộ, kiểm tra AppTest và HTTP; việc xem giao
diện được sinh viên xác nhận ngày 24/11/2026. Mục 7 có
[báo cáo Mốc 2](../reports/week8_milestone2.md) và
[kịch bản trình bày/theo dõi phản hồi](week8_milestone2.md).
Phần chuẩn bị đã xong; sinh viên tự gửi giảng viên và xin góp ý.

## Mục 1 — Đóng gói dự báo có sẵn

Code ở [export_demo.py](../src/forecast/export_demo.py) và
[demo_artifacts.py](../src/forecast/demo_artifacts.py). Nguồn ghim ở
[demo_artifacts.toml](../configs/demo_artifacts.toml), không tự lấy run
mới nhất:

- LightGBM ngày: `6677b9628294457fb1a3df04056875d1`.
- GRU ngày, nguồn so sánh sinh viên: `e056668ca0924c7c95fb9001604a2dc7`.
- LightGBM tổng: `5dd90c9771d04ec29807af99957d1e57`.

Exporter chỉ đọc artifact MLflow cục bộ, kiểm tra run còn active,
FINISHED, đúng stage và `test_evaluated=false`. Đối chiếu split/tập con/
checksum dữ liệu của nguồn tổng; kiểm tra manifest và hash dự báo.
LightGBM trong run so sánh phải giống nguồn LightGBM gốc, không chỉ
giống số dòng. Metadata học ngày phải kết thúc đúng tại mỗi mốc phát
hành; nguồn tổng phải khớp lịch refit đã lưu và có cutoff ≤ mốc.

Đây là **kiểm tra nguồn đã lưu**, không chạy lại audit huấn luyện hoặc
chứng minh lại mọi giả định của mô hình. Không huấn luyện, chấm điểm,
mô phỏng, chọn cấu hình hay tạo run MLflow huấn luyện mới ở mục 1.

Mỗi lần chạy tạo thư mục riêng:

```text
reports/demo/forecast_bundles/<bundle_id>/
  lightgbm_quantile.parquet
  gru_quantile.parquet
  cumulative.parquet
  manifest.json
```

Hai file ngày giữ `id, origin_day, day, date, horizon, window`, bốn
phân vị q05/q50/q90/q95 và bản raw. File tổng giữ khóa
`id, origin_day, period_days`, `end_day/end_date`, `fit_end_day`, đích
`cumulative_demand`, q50/q90/q95 tổng, bản raw và cờ sửa crossing.
Không chứa số bán thật, giá hoặc lựa chọn chính sách từ validation.

Giữ nguyên giá trị: ngày chỉ chặn âm, chưa sắp thứ tự phân vị; tổng
chặn âm và sắp thứ tự theo giao thức tuần 6. Adapter kiểm tra cả phép
biến đổi và cờ sửa, không tự sửa file không hợp lệ khi nạp. Lưu nguồn,
checksum, cutoff từng cửa sổ và hash code xuất trong manifest.

Để chuẩn bị, chỉ đọc cột `d/date` từ bảng M5 cho lịch; hash toàn bộ
file dữ liệu để đối chiếu nguồn, không dùng nhãn số bán để chọn hay
tính dự báo. Các dự báo tổng có thể kết thúc sau d_1773; chúng không
chứa nhãn test. Mọi chấm điểm về sau phải giữ đúng ranh giới split.

## Phạm vi adapter cho demo

`load_bundle(directory)` nạp offline, không cần MLflow hoặc PyTorch,
kiểm tra checksum, số dòng, đủ khóa của từng chuỗi, lịch/mốc phát hành,
cutoff và các phép hậu xử lý. Thiếu/sai file báo lỗi, không tự học lại.

`bundle.select(id, origin_day, ...)` chỉ nhận ngày có đủ dự báo ngày
và tổng phát hành **đúng ngày đó**: d_1633/1661/1689/1717/1745.
Không lấy dự báo ngày cũ rồi đổi nhãn mốc. Trả bản sao dữ liệu, tách
rõ mô hình ngày đang xem và backend tổng LightGBM. GRU chỉ để đối
chiếu dự báo ngày; chọn xem GRU không biến nó thành mô hình đặt hàng.

Phạm vi hiện có: **L=3 ngày theo giả định**, bù 1/3/7 ngày, phân vị
tổng 0,50/0,90/0,95; kỳ tổng 3/4/6/10 ngày. Chọn khác bị từ chối.
Cả bảng tổng theo ngày d_1606–d_1773 được giữ để dùng cho vòng lặp
mô phỏng sau này. Chưa có hàm đề xuất lượng đặt hoặc UI ở mục 1.

Phân vị tổng là dự báo tổng lượng cần trong nhiều ngày, được học
riêng. Không cộng q95 từng ngày để thay q95 tổng; q95 cũng không bảo
đảm mức đáp ứng lượng hàng 95%. Các giả định bán mất, nhu cầu bằng
doanh số, L và chi phí cũ vẫn giữ; chưa có chi phí tiết kiệm mới.

## Lệnh sinh viên chạy

Từ thư mục gốc, với `.venv` đã kích hoạt:

```powershell
python -m src.forecast.export_demo
python -m pytest tests/test_demo_artifacts.py -q
python -m pytest -q
```

Lệnh đầu in đường dẫn bundle mới. Có thể kiểm tra lại chính thư mục
đó mà không truy cập MLflow:

```powershell
python -m src.forecast.export_demo --check reports/demo/forecast_bundles/<bundle_id>
```

Thay `<bundle_id>` bằng mã thật vừa in. Cần thấy FINISHED, 297 chuỗi,
hai file ngày **49.896 dòng/file**, tổng **199.584 dòng**, đúng năm mốc
ở trên. Mã thư mục mỗi lần khác nhau; hash ba file dự báo phải khớp
[kết quả tham chiếu](../reports/week8_integration.md). Gửi output lệnh
xuất và hai lệnh pytest để đối chiếu trước commit mục 1.

## Xác nhận mục 1

Sinh viên gửi bundle `9c94cca2343a4e209d031079f5c34766`: ba file dữ liệu
giống từng byte tham chiếu; manifest chỉ khác `bundle_id`. Kiểm thử:
41 passed (5,06 giây), toàn repo 538 passed (55,05 giây), một cảnh báo
deprecation MLflow đã biết. Mục 1 được xác nhận, commit tiếng Anh
trước khi triển khai mục 2.

[Mục 2: quyết định đặt hàng, mô phỏng và lệnh xác nhận](week8_planning.md).

[Mục 3: ghép đúng mức đáp ứng thực tế và đối chiếu chi phí](week8_matching.md).

[Mục 4: ba sản phẩm, biểu đồ và nhật ký để kiểm tra bằng tay](week8_inventory_review.md).

[Mục 5: bảng tổng hợp và báo cáo HTML từ nguồn đã xác nhận](week8_comparison.md).
