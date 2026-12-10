# Kết quả test hồi cứu — sáu chính sách tồn kho tuần 10

Test đã chấm: **1774–1941**, 168 ngày, 297 SKU.
Giai đoạn này đã được xem trong các phân tích test trước, nên đây là kết quả hồi cứu,
không phải holdout chưa từng mở. Sáu quy tắc vẫn cố định từ validation; không quét
lưới hoặc chọn lại theo kết quả này.

## Toàn bộ sáu quy tắc

```text
            strategy     scope     policy  n_skus  total_demand  total_fulfilled  total_cost_usd  holding_cost_usd  ordering_cost_usd  n_orders  closing_stock_unit_days  target_met_skus  macro_fill  no_demand_skus  pooled_fill  mean_inventory_units_per_sku
   historical_global    global historical     297        118090           113758       1179.7277         1179.7277             0.0000      5577                   745309              187      0.9469               1       0.9633                       14.9372
    historical_group     group historical     297        118090           112893       1135.1892         1135.1892             0.0000      5542                   716050              181      0.9433               1       0.9560                       14.3508
historical_reference reference historical     297        118090           112113       1095.3118         1095.3118             0.0000      5443                   694746              156      0.9328               1       0.9494                       13.9239
     quantile_global    global   quantile     297        118090           112556       1070.6644         1070.6644             0.0000      5392                   713126              105      0.9231               1       0.9531                       14.2922
      quantile_group     group   quantile     297        118090           111795       1068.5613         1068.5613             0.0000      5172                   692763              144      0.9365               1       0.9467                       13.8841
  quantile_reference reference   quantile     297        118090           111259        993.8308          993.8308             0.0000      5594                   664218               75      0.9036               1       0.9422                       13.3120
```

`pooled_fill` là tổng đơn vị đáp ứng chia tổng nhu cầu; `macro_fill` là trung bình
fill theo SKU. Chi phí chỉ gồm lưu kho và phí đặt hàng theo giả định mô phỏng.

## Theo nhóm doanh số

```text
            strategy     scope     policy  group  n_skus  total_demand  total_fulfilled  total_cost_usd  holding_cost_usd  ordering_cost_usd  n_orders  closing_stock_unit_days  target_met_skus  macro_fill  no_demand_skus  pooled_fill  mean_inventory_units_per_sku
   historical_global    global historical   high      99         87214            84239        731.9127          731.9127             0.0000      1995                   518433               65      0.9505               1       0.9659                       31.1708
   historical_global    global historical    low      99          8576             8113        173.8160          173.8160             0.0000      1679                    77303               52      0.9361               0       0.9460                        4.6478
   historical_global    global historical middle      99         22300            21406        273.9989          273.9989             0.0000      1903                   149573               70      0.9543               0       0.9599                        8.9931
    historical_group     group historical   high      99         87214            83374        687.3743          687.3743             0.0000      1960                   489174               59      0.9395               1       0.9560                       29.4116
    historical_group     group historical    low      99          8576             8113        173.8160          173.8160             0.0000      1679                    77303               52      0.9361               0       0.9460                        4.6478
    historical_group     group historical middle      99         22300            21406        273.9989          273.9989             0.0000      1903                   149573               70      0.9543               0       0.9599                        8.9931
historical_reference reference historical   high      99         87214            82995        680.4566          680.4566             0.0000      1945                   484596               58      0.9357               1       0.9516                       29.1364
historical_reference reference historical    low      99          8576             8018        160.0373          160.0373             0.0000      1639                    71177               43      0.9232               0       0.9349                        4.2795
historical_reference reference historical middle      99         22300            21100        254.8179          254.8179             0.0000      1859                   138973               55      0.9394               0       0.9462                        8.3558
     quantile_global    global   quantile   high      99         87214            84049        705.4414          705.4414             0.0000      1830                   526336               50      0.9405               1       0.9637                       31.6460
     quantile_global    global   quantile    low      99          8576             7742        135.7050          135.7050             0.0000      1652                    61457               19      0.8995               0       0.9028                        3.6951
     quantile_global    global   quantile middle      99         22300            20765        229.5180          229.5180             0.0000      1910                   125333               36      0.9295               0       0.9312                        7.5357
      quantile_group     group   quantile   high      99         87214            82506        634.6293          634.6293             0.0000      1913                   473721               30      0.9188               1       0.9460                       28.4825
      quantile_group     group   quantile    low      99          8576             8118        181.8094          181.8094             0.0000      1433                    81580               58      0.9433               0       0.9466                        4.9050
      quantile_group     group   quantile middle      99         22300            21171        252.1226          252.1226             0.0000      1826                   137462               56      0.9472               0       0.9494                        8.2649
  quantile_reference reference   quantile   high      99         87214            83437        660.4892          660.4892             0.0000      1888                   493766               42      0.9309               1       0.9567                       29.6877
  quantile_reference reference   quantile    low      99          8576             7527        123.8576          123.8576             0.0000      1728                    55948               12      0.8721               0       0.8777                        3.3639
  quantile_reference reference   quantile middle      99         22300            20295        209.4840          209.4840             0.0000      1978                   114504               21      0.9082               0       0.9101                        6.8846
```

## Bootstrap ghép cặp theo SKU: Quantile trừ Historical

```text
    scope  quantile_strategy  historical_strategy  n_skus  bootstrap_replicates  seed  cost_difference_usd  cost_difference_ci95_low  cost_difference_ci95_high  pooled_fill_difference_pp  pooled_fill_difference_ci95_low_pp  pooled_fill_difference_ci95_high_pp  macro_fill_difference_pp  macro_fill_difference_ci95_low_pp  macro_fill_difference_ci95_high_pp
reference quantile_reference historical_reference     297                 10000    29            -101.4810                 -135.3660                   -58.0905                    -0.7232                             -1.9411                               0.4056                   -2.9113                            -3.5625                             -2.2398
   global    quantile_global    historical_global     297                 10000    29            -109.0633                 -146.2547                   -62.3860                    -1.0179                             -1.9343                              -0.1799                   -2.3804                            -2.9285                             -1.8216
    group     quantile_group     historical_group     297                 10000    29             -66.6279                 -106.2935                   -25.1400                    -0.9298                             -1.9651                              -0.0582                   -0.6811                            -1.1994                             -0.1520
```

Khoảng là percentile 95%, lấy mẫu lại 297 SKU có hoàn lại 10000 lần,
seed 29. Đây là độ bất định giữa SKU trong chính giai đoạn đã chấm;
không phải bằng chứng tương đương nếu khoảng chứa 0 và không phản ánh mọi biến động theo thời gian.

## Mô hình và giới hạn

LightGBM đã fit 30 lần theo cutoff 28 ngày; quantile được fit là
0.40, 0.42, 0.50, 0.60, 0.70. Mỗi fit chỉ dùng nhãn đến cutoff tương ứng.
Không gồm tiền mua hàng, phạt mất bán hay thanh lý; không suy rộng thành tiền tiết kiệm
thực tế. Đây là đánh giá chính sách tồn kho, không phải so sánh độ chính xác dự báo.

## Tệp truy vết

- `strategy_summary.csv`, `group_summary.csv`, `paired_bootstrap.csv`
- `sku_results.csv`, `daily_inventory.parquet`, `forecast_fit/forecasts.parquet`
- `execution_seal.json`, `forecast_manifest.json`, `run_info.json`
