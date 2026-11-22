# Tuần 8, mục 3 — So chi phí ở cùng mức đáp ứng thực tế

**Mục 3 đã được sinh viên xác nhận; commit trước khi làm mục 4.**
Giao thức đã chốt trước khi chạy. Mục 2 đã xác nhận và commit
`5239573` (`Integrate causal replenishment decisions with inventory replay`).
Đọc [mục tiêu](project_objectives.md), [giả định](assumptions.md),
[kế hoạch tuần 8](week8_integration.md) và
[giao thức nguồn tuần 6](week6_calibration.md).

## Vì sao cần bước này?

Hai cách đều vượt mục tiêu 95% nhưng một cách đáp ứng 95%, cách kia
99% thì phần chi phí chênh có thể đi kèm mức đáp ứng khác. Mục 3 chỉ
so những cấu hình có mức đáp ứng thực tế bằng nhau hoặc đủ gần theo
một dung sai công bố rõ; không coi cùng vượt mục tiêu là bằng nhau.

## Nguồn và phạm vi

Dùng lại toàn bộ 32.076 kết quả ứng viên validation của calibration
đã xác nhận `6be854e71682474087dd3a4cb24f825b`, liên kết sanity
`5802ea6a56ff4eecbd0e2cae9226889b`. Không sửa các bảng/lựa chọn tuần 6,
không mở lưới, huấn luyện hoặc mô phỏng lại, không đọc nhãn test.

297 chuỗi, cùng 168 ngày d_1606–d_1773; mỗi cách 36 cấu hình. Trạng
thái đầu, pipeline rỗng, L=3, định giá và chi phí giữ đúng nguồn tuần 6.
Đây khác kịch bản một chuỗi/tồn tự nhập ở mục 2. Mục 2 kiểm tra luồng
sản phẩm; mục 3 khai thác lưới đầy đủ để kiểm tra cách so sánh chi phí.

## Quy tắc trước khi xem kết quả mới

Cấu hình ở [inventory_matching.toml](../configs/inventory_matching.toml).
Mỗi chuỗi có cùng tổng nhu cầu D cho mọi cách. Dùng số đơn vị đáp ứng F
nguyên từ nguồn, không làm tròn phần trăm để ghép.

1. Mục tiêu tối thiểu 95%: F ≥ ceil(0,95 × D).
2. **Phần chính: dung sai 0.** Ba cách phải có đúng cùng F, nên mức
   đáp ứng F/D bằng nhau trên chuỗi đó. D=0 là không xác định, không
   coi là 100% hoặc đạt mục tiêu.
3. **Đối chiếu bổ sung: dung sai 0,005**, tương đương **0,5 điểm phần
   trăm**. Hiệu giữa số đơn vị đáp ứng cao nhất/thấp nhất không vượt
   floor(0,005 × D). Đây là **lựa chọn phân tích tự đặt**, không phải
   chuẩn nghiệp vụ hay bảo đảm hai mức đáp ứng hoàn toàn bằng nhau.
4. Tìm cận trên U nhỏ nhất ≥ mục tiêu mà trong đoạn
   `[max(ceil(target×D), U-floor(tolerance×D)), U]` có ứng viên của đủ
   ba cách. Quy tắc đối xứng, không lấy cách nào làm chuẩn riêng.
5. Trong đoạn chung ấy, từng cách chọn chi phí thấp nhất. Phá hòa bằng
   F thấp hơn, ít đơn hơn rồi mã ứng viên. Không ưu tiên cận U cao hơn
   chỉ vì làm kết quả chi phí của một cách đẹp hơn.

Ưu tiên cận đáp ứng chung thấp nhất đủ điều kiện trước, rồi mới chi
phí trong đoạn đó. Đây là lựa chọn thiết kế để so quanh mức phục vụ
chung gần mục tiêu; **không tuyên bố cực tiểu chi phí trên mọi mức đáp
ứng chung hoặc tối ưu toàn cục**. Không nội suy một chính sách không
có trong lưới, không trộn ngẫu nhiên hai cấu hình để tạo tỷ lệ đẹp.

Các phép ceil/floor dùng phân số thập phân chính xác cho mục tiêu và
dung sai; không thêm epsilon để biến mức đáp ứng chưa đạt thành đạt.

## Giữ trường hợp không ghép được

Giữ một dòng trạng thái cho đủ 297 chuỗi tại mỗi dung sai:

- `matched`: đủ ba cách trong cùng đoạn; mới đưa vào so chi phí.
- `unmatched_target`: ít nhất một cách chưa có cấu hình đạt 95% trong
  lưới đã thử. Báo rõ cách nào, số ứng viên đạt của từng cách.
- `unmatched_service`: cả ba có ứng viên đạt nhưng chưa có đoạn chung
  thỏa dung sai. Không gán chi phí so sánh bằng 0.
- `no_demand`: D=0; mức đáp ứng và trạng thái đạt vẫn không xác định.

Phần so chi phí dùng đúng cùng nhóm chuỗi giữa ba cách. Phần chính và
phần dung sai có thể có nhóm khác nhau; không lấy chênh trung bình giữa
hai nhóm làm hiệu ứng dung sai. Báo thêm phần dung sai trên chính nhóm
ghép được ở phần chính để có thể đối chiếu nhóm cố định khi cần.

## Cách diễn giải kết quả

Ghép và chọn trong các kết quả validation đã quan sát là **đối chiếu
phát triển hậu kiểm**, chưa là khuyến nghị chính sách có thể sinh ra
tại đầu kỳ, chưa là đánh giá ngoài mẫu. Cần đóng băng quy tắc chọn có
thể vận hành từ lịch sử rồi kiểm tra test tồn kho ở tuần 10.

Nhóm ghép đúng có thể thiên về chuỗi dễ đạt mức phục vụ chung; phải
báo độ bao phủ và các chuỗi bị loại. Không dùng một nhóm thắng để kết
luận toàn bộ 297 chuỗi. Giữ cả trung bình đều theo chuỗi và mức đáp
ứng gộp theo lượng, chi phí USD/chuỗi/cả 168 ngày và tổng chi phí.

## Triển khai và kết quả tham chiếu

Code ghép ở [service_matching.py](../src/simulation/service_matching.py),
lệnh chạy ở [run_service_matching.py](../src/simulation/run_service_matching.py).
`match_service_candidates` trả cấu hình được ghép và trạng thái từng
chuỗi; `summarize_matches` giữ cùng nhóm giữa ba cách, có thể nhận nhóm
chuỗi cố định. Đây là công cụ đối chiếu kết quả, không thay
`planner.recommend` bằng lựa chọn biết trước nhu cầu của cả kỳ.

Run tham chiếu **`576755e2d60e4b96ae793d32c96ee00c`**:

- Ghép đúng: **264** chuỗi; **21** không đủ cách đạt mục tiêu, **6**
  không tìm được cùng mức đáp ứng trong lưới, **6** không có nhu cầu.
  Chênh mức đáp ứng giữa ba cách trong từng chuỗi bằng **0**.
- Cùng nhóm 264 chuỗi, mức đáp ứng trung bình đều của cả ba bằng
  **97,783363%**. Chi phí trung bình USD/chuỗi/cả 168 ngày: cố định
  **3,363218**, lịch sử **3,498021**, phân vị **3,689457**.
- Trong đối chiếu đúng này, phân vị đắt hơn lịch sử khoảng **5,47%**
  theo tổng chi phí; rẻ hơn ở 124 chuỗi, bằng ở 3, đắt hơn ở 137.
  Đây là kết quả theo quy tắc/lưới/nhóm đã nêu, không phải khẳng định
  mọi cấu hình hay mọi sản phẩm đều có thứ hạng như vậy.
- Dung sai 0,5 điểm phần trăm: **269** ghép được, **21** không đủ cách
  đạt, **1** không có đoạn chung và **6** không có nhu cầu. Chênh lớn
  nhất **0,5 điểm phần trăm**, không phải bằng nhau hoàn toàn.

Không đọc chênh trung bình chi phí giữa nhóm 264 và 269 thành cải
thiện của mô hình. File JSON có cả thống kê bổ sung trên đúng nhóm
264 chuỗi của phần chính. Kết quả tuần 6 giữ nguyên; các số ở đây là
đối chiếu mới với quy tắc khác, không sửa lịch sử.

Kiểm tra độc lập đã xét mọi bộ ba mức đáp ứng có thể từ nguồn cho
từng chuỗi/dung sai, xác nhận cận U và các cấu hình được chọn, 533 bộ
ba ghép thành công. Có 25 tests mới gồm vét cạn trên dữ liệu tự đặt,
biên dung sai/mục tiêu, tính xác định khi tráo dòng, no-demand, nhóm
rỗng, thiếu dữ liệu và mẫu số chi phí bằng 0. Ruff đạt; toàn repo
**596 passed, 2 warnings in 104.57s**, hai cảnh báo cũ MLflow/cache pytest.

## Lệnh chạy để xác nhận

Từ thư mục gốc trong `.venv`:

```powershell
python -m src.simulation.run_service_matching
python -m pytest tests/test_service_matching.py -q
python -m pytest -q
```

Mỗi lần chạy tạo thư mục mới dưới
`reports/simulation/week8_service_matching/<run_id>/`:

- `matched_candidates.csv`: **1.782 dòng**, đủ chuỗi × ba cách × hai
  dung sai; không ghép được thì cấu hình/chi phí được chọn để trống.
- `cohort_status.csv`: **594 dòng**, đủ chuỗi × hai dung sai, lý do
  không ghép, số ứng viên đạt và độ lệch thực tế.
- `comparison_summary.json`: chi phí/đáp ứng trên nhóm chung, số chuỗi,
  đối chiếu phân vị với baseline và phần dung sai trên nhóm cố định.
- `run_info.json` và `snapshot/`: nguồn, giao thức, hash và code/cấu
  hình thực dùng. Không ghi đè file nguồn hoặc lần chạy trước.

Nguồn được đối chiếu với sanity tuần 6, kiểm tra lại lựa chọn/min và
checksum trước ghép. Chạy mục 3 không đọc lại nhãn bán hàng M5, không
tạo dự báo hoặc mô phỏng mới. Gửi output ba lệnh để xác nhận; commit
mục 3 rồi mới làm kiểm tra vài sản phẩm ở mục 4.

## Xác nhận mục 3

Run sinh viên `e096f815d616436290d860909d7f536f`: ba file kết quả và
toàn bộ snapshot giống từng byte tham chiếu; metadata chỉ khác run_id.
25 tests mới đạt trong 4,09 giây, toàn repo 596 passed (75,70 giây),
một cảnh báo deprecation MLflow đã biết. Mục 3 đã xác nhận.
