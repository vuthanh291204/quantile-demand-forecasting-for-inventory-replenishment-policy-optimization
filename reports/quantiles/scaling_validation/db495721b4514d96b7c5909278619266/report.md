# So sánh chuẩn hóa cho dự báo phân vị từng ngày

297 chuỗi · 6 đợt validation · 49.896 dự báo mỗi phương pháp · không chấm test.
Cửa sổ d_942–d_1941, train ban đầu đến d_1605. Cùng 500 cây và stride 28 ngày.

- E0 dùng dự báo đã lưu của cửa sổ chung. Điểm tính lại khớp báo cáo nguồn.
- E1 chia sáu đặc trưng lượng bán và nhãn cho s = max(1, trung bình 28 ngày tại mốc). Thêm s vào đầu vào và nhân dự báo với s.
- E2 giữ nguyên 23 đặc trưng, học log1p của nhãn rồi dùng expm1 để đổi ngược.

Điểm chấm trên đơn vị gốc sau khi chặn âm, không sắp xếp lại các phân vị. Lấy trung bình các đợt trong từng SKU, rồi trung bình đều giữa các SKU.

| Phương pháp | Pinball 4 mức | So E0 | MAE q50 | Độ phủ | Độ rộng | Đảo thứ tự | SKU phủ <90% |
|---|---:|---:|---:|---:|---:|---:|---:|
| E0 | 0.388573 | +0.000% | 1.389829 | 94.537% | 5.9019 | 5.744% | 25 |
| E1 | 0.391072 | +0.643% | 1.392072 | 94.284% | 5.8421 | 7.666% | 25 |
| E2 | 0.389412 | +0.216% | 1.394706 | 94.364% | 5.7518 | 4.638% | 30 |

## Pinball theo phân vị

| Phương pháp | q05 | q50 | q90 | q95 |
|---|---:|---:|---:|---:|
| E0 | 0.113422 | 0.694915 | 0.448691 | 0.297264 |
| E1 | 0.113422 | 0.696036 | 0.456807 | 0.298025 |
| E2 | 0.113422 | 0.697353 | 0.452408 | 0.294465 |

## Mức bán từ train d_942–d_1605, 99 SKU mỗi nhóm

| Nhóm hoặc đợt | E0 | E1 | E2 |
|---|---:|---:|---:|
| low | 0.141809 | 0.140711 | 0.140671 |
| middle | 0.261712 | 0.262001 | 0.261339 |
| high | 0.762198 | 0.770505 | 0.766226 |

## Đợt validation

| Nhóm hoặc đợt | E0 | E1 | E2 |
|---|---:|---:|---:|
| 1 | 0.378330 | 0.402792 | 0.380178 |
| 2 | 0.365790 | 0.362528 | 0.368188 |
| 3 | 0.384321 | 0.378082 | 0.388932 |
| 4 | 0.409630 | 0.418365 | 0.412724 |
| 5 | 0.381910 | 0.379833 | 0.380063 |
| 6 | 0.411457 | 0.404834 | 0.406386 |

Đây là kết quả dự báo ngày trên validation. Chưa kiểm định ý nghĩa thống kê hoặc đo tác động lên quyết định đặt hàng.
