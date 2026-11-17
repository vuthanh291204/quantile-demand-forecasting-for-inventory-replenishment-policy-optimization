# Tuần 6 — Chi phí và các cách đặt hàng

Nguồn thứ tự công việc: phần tuần 6 của `do_an_3_tien_do.md` do người
thực hiện cung cấp ngày 17/11/2026. Tuần 5 đã hoàn tất; lần kiểm tra trước
khi bắt đầu tuần 6 đạt 190 tests. Chưa có kết luận so sánh chi phí.

Thực hiện từng đầu mục. Với mục có code: kiểm tra cục bộ, bàn giao lệnh
chạy, chờ người thực hiện gửi output và xác nhận đạt rồi mới commit bằng
tiếng Anh và sang mục tiếp theo.

## Tiến độ theo file kế hoạch

- [x] 1. Chi phí lưu kho theo tỷ lệ giá trị hàng mỗi năm, có nguồn tham khảo.
  Người thực hiện gửi output khớp tham chiếu, 20 test mới và 210 test
  toàn repo đạt; đã xác nhận mục 1.
- [ ] 2. Cố định mức đáp ứng mục tiêu thay vì đoán chi phí thiếu hàng.
- [ ] 3. Cách 1: điểm đặt hàng cố định.
- [ ] 4. Cách 2: (s,S), tồn kho an toàn từ thống kê lịch sử.
- [ ] 5. Cách 3: đặt hàng dựa trên dự báo theo khoảng.
- [ ] 6. Hàm tính tổng chi phí, chi phí lưu kho, tỷ lệ hết hàng và mức đáp ứng.
- [ ] 7. Chạy trên nhiều sản phẩm.
- [ ] 8. Kiểm tra quan hệ giữa mức đáp ứng và chi phí.
- [ ] 9. Lưu bảng chi phí sơ bộ.

Lưu ý khi đến mục 8: hạ **ràng buộc mức đáp ứng** mở rộng tập lựa chọn,
nên chi phí tối ưu trên cùng tập ứng viên có thể giảm hoặc giữ nguyên.
Một lần mô phỏng bất kỳ không bảo đảm chi phí giảm nghiêm ngặt. Sẽ kiểm
tra theo cách chọn chính sách thực tế, không sửa số liệu để ép xu hướng.

## Mục 1 — Giá trị hàng và chi phí lưu kho

Chi phí lưu kho là chi phí do giữ hàng trong kho theo thời gian. Ví dụ,
tiền bị giữ trong hàng tồn hoặc chi phí chỗ chứa hàng có thể được gộp
vào một tỷ lệ hằng năm. Đồ án dùng một hệ số tổng hợp để mô phỏng,
không có số liệu chi phí vận hành thật của Walmart.

### Nguồn công thức và phần tự giả định

Oracle mô tả chi phí giữ một đơn vị hàng trong một năm bằng tỷ lệ carrying
cost nhân với standard cost của đơn vị hàng. Tài liệu Inventory cũng
giải thích tỷ lệ này là phần chi phí nội bộ để giữ một đơn vị trong một
năm. Hai nguồn hỗ trợ **cách lập mô hình theo tỷ lệ giá trị hàng**.

- [Oracle Replenishment Planning, How EOQ Is Calculated](https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/25c/faurp/how-eoq-is-calculated-in-oracle-replenishment-planning.html).
- [Oracle Inventory User's Guide, General Planning Attribute Group, Cost](https://docs.oracle.com/cd/E26401_01/doc.122/e48820/T291651T427992.htm).

Đọc và đối chiếu nguồn ngày 17/11/2026. Các nguồn này **không xác nhận
20%/năm cho Walmart** và không cung cấp giá vốn của tập con M5.

Các lựa chọn khởi đầu của đồ án:

- **Giả định:** tỷ lệ lưu kho `annual_holding_rate = 0.20`, nghĩa là
  20% giá trị hàng mỗi năm. Đây là mức minh họa để bắt đầu thực nghiệm,
  chọn một số tròn để dễ đối chiếu phép tính, chưa được ước lượng từ
  dữ liệu hoặc xác nhận với doanh nghiệp. Lưu
  trong cấu hình để thay đổi khi phân tích độ nhạy ở tuần 9.
- **Giả định định giá:** dùng `sell_price` của M5 làm giá trị một đơn vị
  hàng, đơn vị USD. M5 cung cấp giá bán, không cung cấp giá nhập/giá vốn.
  Vì vậy chi phí tính ra là chi phí mô phỏng theo giá bán đại diện,
  không phải chi phí lưu kho thực tế của Walmart. Không tự đoán biên lợi
  nhuận để suy ra giá vốn.
- **Quy ước thời gian:** một năm quy đổi bằng 365 ngày lịch cố định,
  kể cả khi giai đoạn đánh giá có ngày nhuận. Đây là xấp xỉ tự chọn.
- **Quy tắc tránh nhìn trước:** lấy giá của chính chuỗi tại ngày mốc
  trước kỳ mô phỏng rồi giữ cố định suốt kỳ đó, giống nhau cho mọi chính
  sách. Chạy validation dùng giá tại d_1605. Nếu sau này đánh giá test,
  dùng giá đã biết tại d_1773, không dùng giá tương lai của test.
  Thiếu, trùng hoặc giá không hợp lệ tại mốc sẽ báo lỗi; không lấy giá
  tương lai để bù và không lấy giá của chuỗi khác.

Gọi `v` là giá trị một đơn vị, `r` là tỷ lệ năm, `D` là số ngày quy đổi:

```text
h_nam  = v * r       (USD / đơn vị hàng / năm)
h_ngay = v * r / D   (USD / đơn vị hàng / ngày lịch)
```

Ví dụ **hoàn toàn giả định**: một đơn vị có giá trị 10 USD, tỷ lệ 20%,
D = 365. Giữ một đơn vị cả năm tốn 2 USD trong mô hình; mỗi ngày tốn
`2 / 365`, khoảng 0,00547945 USD. Giữ 5 đơn vị trong 73 ngày tốn 2 USD.
Không phải giữ hàng là mất ngay 20% giá trị mỗi ngày.

### Quy ước ghép với nhật ký ở mục 6

Mục 1 mới tạo hệ số chi phí cho một đơn vị mỗi ngày. Khi tính chi phí
của nhật ký mô phỏng ở mục 6, sẽ dùng quy ước sau:

```text
chi_phi_luu_kho_ngay_t = closing_stock_t * h_ngay
chi_phi_luu_kho_ky    = tổng chi phí lưu kho của các ngày trong kỳ
```

**Giả định đo tồn:** lấy tồn cuối ngày đại diện lượng giữ của ngày đó.
Do chưa có thời điểm bán trong ngày, đây là phép xấp xỉ; hàng nhận rồi
bán hết trong ngày không bị tính phí theo quy ước này. Hàng đang về
không được tính vào lượng tồn chịu phí. Ngày đóng cửa vẫn phát sinh phí
nếu có tồn cuối ngày, vì hàng vẫn nằm trong kho. Tồn cuối ngày cuối kỳ
được tính một ngày; không cộng thêm chi phí của các ngày ngoài kỳ.

Không làm tròn hệ số hằng ngày về cent, vì hàng giá thấp có thể bị làm
tròn thành 0. Giữ số thực trong tính toán, chỉ định dạng khi trình bày.
Đây mới là thành phần lưu kho; định nghĩa tổng chi phí và các thành phần
được bao gồm sẽ được ghi rõ tại mục 6.

### Code và cách kiểm tra mục 1

- [Cấu hình](../configs/inventory_costs.toml) lưu tỷ lệ và quy ước số ngày.
- [Module](../src/simulation/holding_cost.py) đọc cấu hình, lấy giá đúng
  chuỗi/ngày mốc và quy đổi hệ số ngày.
- [Test](../tests/test_holding_cost.py) đối chiếu phép tính tay, tỷ lệ 0,
  giá không hợp lệ, giá thiếu/trùng và việc giá tương lai không ảnh hưởng
  định giá tại mốc.

Tại gốc repo, với `.venv` đã kích hoạt:

```powershell
python -m src.simulation.holding_cost
python -m pytest tests/test_holding_cost.py -q
python -m pytest
```

Lần chạy cục bộ dùng lại chuỗi minh họa tuần 5:

```text
Annual holding rate: 20.00%
Days per year: 365
Series: FOODS_2_148_WI_1_evaluation
Price origin: d_1605 (training cutoff)
M5 sell_price used as fixed unit value: 2.680000 USD/unit
Annual unit holding cost: 0.536000000000 USD/unit/year
Daily unit holding cost: 0.001468493151 USD/unit/day
```

Giá 2,68 USD đọc từ M5 tại d_1605. Hai hệ số chi phí là kết quả tính
theo các **giả định** ở trên. Chưa tính chi phí của cả kỳ, chưa hiệu chỉnh
mức đáp ứng và chưa so sánh ba chính sách. Kiểm tra cục bộ đạt 20 tests
mới, toàn repo đạt `210 passed, 2 warnings in 17.71s`, Ruff đạt trên module
và test mới. Hai cảnh báo là deprecation SQLAlchemy trong MLflow và quyền
ghi cache pytest của tài khoản sandbox, đã gặp trước khi làm mục này.

Người thực hiện đã gửi output của ba lệnh trên: các hệ số khớp tham
chiếu, `20 passed in 0.16s` và `210 passed, 1 warning in 23.66s`.
Cảnh báo còn lại là deprecation SQLAlchemy trong MLflow; không có cảnh
báo cache trong lần chạy của người thực hiện. Mục 1 đã được đối chiếu đạt.
