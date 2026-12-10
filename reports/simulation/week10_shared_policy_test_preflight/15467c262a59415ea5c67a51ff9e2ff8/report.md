# Preflight: test hồi cứu chính sách tồn kho tuần 10

Trạng thái: **chưa đọc nhãn test, chưa fit mô hình, chưa mô phỏng/chấm test**.
Đây là đánh giá hồi cứu vì giai đoạn d_1774–d_1941 từng được xem trong các phân tích trước.

## Sáu ứng viên đã đối chiếu với validation

```text
            strategy     policy     scope  quantile  safety_multiplier
   historical_global historical    global       NaN               0.75
    historical_group historical     group       NaN               0.75
    historical_group historical     group       NaN               0.50
historical_reference historical reference       NaN               0.45
     quantile_global   quantile    global      0.50                NaN
      quantile_group   quantile     group      0.60                NaN
      quantile_group   quantile     group      0.70                NaN
      quantile_group   quantile     group      0.40                NaN
  quantile_reference   quantile reference      0.42                NaN
```

Điểm q=.42 validation: pooled fill 95.0029%, chi phí $972.15.
Điểm k=.45 validation: pooled fill 95.3227%, chi phí $995.50.
Lựa chọn toàn cục/theo nhóm được khóa từ validation run `b09c77f436e94cdea1922cca24d2c145` với sàn 95,5%; không chọn theo test.

## Cohort và trạng thái chung

| Nhóm | SKU | Tồn đầu bình quân | Giá trị đơn vị bình quân |
|---|---:|---:|---:|
```text
 group  n_skus  initial_stock_mean  unit_value_mean
  high      99               64.71             2.74
   low      99                7.53             4.20
middle      99               17.35             3.47
```

Tồn đầu tính bằng dữ liệu đến d_1773, dùng lịch sử 56 ngày, lead 3 ngày,
cover 7 ngày và hệ số an toàn 2. Cả sáu chính sách dùng cùng tồn đầu/giá trị
đơn vị theo SKU; đường ống đầu kỳ rỗng. Giá trị hàng đóng băng ở giá bán d_1773.

## Lịch fit nếu được xác nhận

```text
 block  fit_end_day  decision_first_day  decision_last_day                quantiles  model_fits
     1         1773                1774               1801 0.40,0.42,0.50,0.60,0.70           5
     2         1801                1802               1829 0.40,0.42,0.50,0.60,0.70           5
     3         1829                1830               1857 0.40,0.42,0.50,0.60,0.70           5
     4         1857                1858               1885 0.40,0.42,0.50,0.60,0.70           5
     5         1885                1886               1913 0.40,0.42,0.50,0.60,0.70           5
     6         1913                1914               1941 0.40,0.42,0.50,0.60,0.70           5
```

Tổng số lần fit kế hoạch: **30**. Mỗi cutoff chỉ dùng nhãn
đến cutoff; chọn mô hình/tham số không dùng điểm test. Mục tiêu chấm test là pooled
fill 95%, cùng với macro/group fill, chi phí, số đơn và tồn bình quân. Bootstrap
ghép cặp theo SKU: 10.000 lần, seed 29.

## Cổng trước khi nạp test

- Mã thực thi đã commit tại HEAD: **False**.
- Cần sinh viên xem báo cáo này và xác nhận trước khi commit runner.
- Sau commit, chạy `--execute --preflight-run-id 15467c262a59415ea5c67a51ff9e2ff8` một lần.
- Chế độ execute kiểm tra lại seal/hash và ghi seal trước khi nạp nhãn.

Số ứng viên: 6; đường mô phỏng dự kiến: 1782; test_evaluated=false.
