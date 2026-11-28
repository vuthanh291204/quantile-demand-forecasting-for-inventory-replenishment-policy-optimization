
# Dự báo nhu cầu và hỗ trợ đặt hàng tồn kho

Đồ án 3: **Dự báo nhu cầu theo khoảng và tối ưu cách đặt hàng tồn kho
trên dữ liệu bán lẻ (M5)**.

Mục tiêu chính là sản phẩm hỗ trợ lập kế hoạch bổ sung hàng chạy ổn và
có hiệu quả được kiểm chứng trong mô phỏng. Đọc
[mục tiêu sản phẩm và định hướng 12 tuần](docs/project_objectives.md)
trước khi tiếp tục phát triển. PyTorch là ứng viên cải thiện cần được
đánh giá, việc tích hợp phụ thuộc kết quả và khả năng vận hành.

- [Giả định và quyết định](docs/assumptions.md).
- [Tiến độ kỹ thuật tuần 6](docs/week6_costs_and_policies.md).
- [Báo cáo chi phí sơ bộ tuần 6](reports/week6_inventory_costs.md).
- [Tuần 7: học và thử PyTorch](docs/week7_pytorch.md).
- [Kết quả tuần 7 và quyết định mô hình](reports/week7_pytorch.md).
- [Bàn giao đầu vào/đầu ra cho demo tuần 8](docs/week8_handoff.md).
- [Tuần 8: xuất dự báo, ghép mô phỏng và demo](docs/week8_integration.md).
- [Tuần 8, mục 2: quyết định đặt hàng và mô phỏng](docs/week8_planning.md).
- [Tuần 8, mục 3: so chi phí ở cùng mức đáp ứng thực tế](docs/week8_matching.md).
- [Tuần 8, mục 4: kiểm tra vài sản phẩm bằng hình và nhật ký](docs/week8_inventory_review.md).
- [Tuần 8, mục 5: bảng so sánh tổng hợp](docs/week8_comparison.md).
- [Tuần 8, mục 6: chạy demo Streamlit và xác nhận](docs/week8_streamlit.md).
- [Báo cáo Mốc 2 tuần 8](reports/week8_milestone2.md).
- [Tuần 8, mục 7: kịch bản trình bày và theo dõi góp ý](docs/week8_milestone2.md).
- [Tuần 9, mục 1: lưới giả định và kiểm tra kế hoạch độ nhạy](docs/week9_sensitivity.md).
- [Tuần 9, mục 2: chạy đủ 81 kịch bản và lưu kết quả](docs/week9_batch.md).
- [Tuần 9, mục 3: biểu đồ chi phí, mức đáp ứng và độ bao phủ](docs/week9_plots.md).
- [Tuần 9, mục 4: phân rã chi phí và kiểm tra các ca phân vị thua](docs/week9_loss_analysis.md).
- [Tuần 9, mục 5: kết quả, độ nhạy và hàm ý cho sản phẩm](docs/week9_results.md).
- [Phần viết kết quả và độ nhạy tuần 9](reports/week9_sensitivity.md).
- [Tuần 10, mục 1: chẩn đoán theo nhóm và giai đoạn, lệnh xác nhận](docs/week10_error_analysis.md).
- [Nhận xét lỗi theo nhóm và thời gian trên validation](reports/week10_error_analysis.md).
- [Tuần 10, mục 2: phân nhóm từ train và lệnh xác nhận](docs/week10_segmentation.md).
- [So sánh theo mức bán và ngày bán 0](reports/week10_segmentation.md).
- [Tuần 10: giao thức thử quy tắc chọn cấu hình trước kỳ](docs/week10_policy_selection.md).
- [Thử cải tiến 1: kết quả, lệnh chạy và điểm dừng](docs/week10_policy_selection_results.md).
- [Thử cải tiến 2: giao thức biên đáp ứng](docs/week10_service_buffer.md).
- [Thử cải tiến 2: kết quả, lệnh chạy và điểm dừng](docs/week10_service_buffer_results.md).
- [Tuần 10, mục 3: kết luận validation và giới hạn](reports/week10_validation_conclusions.md).
- [Kế hoạch đóng băng, tái tạo và test tồn kho chính](docs/week10_freeze_plan.md).
- [Tuần 10, bước 4A: hồ sơ khóa dự kiến và lệnh xác nhận](docs/week10_freeze_preparation.md).
- [Tuần 10, bước 4B: giao thức tái huấn luyện validation](docs/week10_reproduction_protocol.md).
- [Tuần 10, bước 4B: kết quả tái tạo và lệnh xác nhận](docs/week10_reproduction.md).
- [Tuần 10, bước 4C: giao thức thực thi test đã khóa](docs/week10_test_protocol.md).
- [Tuần 10, chuẩn bị mã chạy test và lệnh xác nhận](docs/week10_test_preparation.md).
- [Tuần 10, bước 4C: chạy test từ cấu hình khóa và xác nhận](docs/week10_test_execution.md).
- [Kết luận cuối tuần 10 và bộ tài liệu Mốc 3](reports/week10_final_conclusions.md).
- [Trạng thái chốt thí nghiệm và việc chuyển sang tuần 11](docs/week10_closeout.md).
- [Tuần 11: bố cục, hoàn thiện demo và các ca xác nhận trước commit](docs/week11_demo.md).
- [Tuần 11: tự build/chạy demo bằng Docker, giải thích từng bước](docs/week11_docker.md).

Các file thư viện:

- `requirements.txt`: chỉ tên gói, không ghim phiên bản; có `torch`
  (tên gói cài đặt của PyTorch).
- `requirements-lock.txt`: phiên bản chính xác của môi trường Windows /
  Python 3.12 / CPU hiện đã kiểm tra, gồm `torch==2.15.0+cpu` và nguồn
  tải CPU chính thức. Dùng file này khi tái tạo môi trường.
- `requirements-torch-cpu.txt`: bộ bổ sung PyTorch CPU cho môi trường
  đã có thư viện nền, giữ để dùng lại các lệnh tuần 7 trước đó.
- `requirements-demo.txt`: bộ chạy demo đã lưu dự báo, phục vụ image
  Python 3.12/Linux; giữ phiên bản tương ứng từ lock nghiên cứu, bỏ các
  gói chỉ phục vụ notebook/huấn luyện/Windows. Chưa thay thế môi trường
  nghiên cứu. Sinh viên đã build và kiểm tra dữ liệu/kết quả trên
  Linux thành công; ngày 29/11/2026 đã xác nhận health, giao diện và
  tải JSON trong container. Chưa là kiểm tra trên máy vật lý thứ hai.

Trong `.venv` mới, cài bộ phiên bản đã ghi:

```powershell
python -m pip install -r requirements-lock.txt
```

Tuần 1–7 đã hoàn thành; mục xuất/nạp dự báo tuần 8 đã được sinh viên
xác nhận và commit. Phần ghép đặt hàng/mô phỏng ở mục 2 cũng đã được
sinh viên xác nhận và commit. Mục 3 ghép mức đáp ứng thực tế cũng đã
được xác nhận và commit. Mục 4 đã xác nhận output/hình và commit;
bảng tổng hợp mục 5 cũng đã được sinh viên xác nhận và commit `938fecc`.
Giữ LightGBM cho demo ban đầu; GRU là ứng viên
cải tiến đã được so sánh, chưa thay backend đặt hàng. Demo Streamlit
tối thiểu đã được sinh viên chạy kiểm thử và xác nhận xem được giao diện:

```powershell
python -m streamlit run app/streamlit_app.py
```

Cần dữ liệu đã xử lý và bundle đã chuẩn bị như hướng dẫn mục 6;
không cần mở MLflow hoặc huấn luyện khi dùng demo. Mục 6 commit
`ff7dfcc`; báo cáo Mốc 2 đã chuẩn bị ở mục 7, chờ sinh viên tự gửi
hoặc trình bày và ghi nhận phản hồi. Đóng gói Docker/môi trường sạch
ở tuần 11; chưa triển khai tuần 9 trong mục 7.

Tuần 9 đã bắt đầu riêng ở mục 1: khai báo lưới giả định và kiểm tra
tương thích trước chạy, sinh viên đã xác nhận output/670 tests đạt.
Lệnh kiểm tra lưới (không chạy mô phỏng):

```powershell
python -m src.simulation.sensitivity_plan
```

Mục 1 đã commit `c804ce4`. Runner mục 2 tự chạy toàn bộ lưới trên
validation, tạo run mới và kiểm tra tái tạo kết quả cơ sở:

```powershell
python -m src.simulation.run_sensitivity
```

Mục 2 đã được sinh viên xác nhận: run
`3e40465ccffa4361b773822d313f623e` FINISHED, 68 artifact khớp
tham chiếu, 14 tests mới và toàn repo 684 tests đạt.
Mục 2 commit `16cb2e5`. Mục 3 xuất hình từ đúng run đã xác nhận:

```powershell
python -m src.simulation.run_sensitivity_plots
```

Mục 3 đã được sinh viên xác nhận: run hình
`f238d1c7d22a4a5594b750916e954935`, 27 artifact khớp tham chiếu,
9 tests mới/toàn repo 693 tests đạt; sinh viên xem được report.html.
Mục 3 commit `53deb0e`. Mục 4 chỉ đọc kết quả đã lưu để phân tích:

```powershell
python -m src.simulation.run_loss_analysis
```

Kiểm tra cục bộ đã đối chiếu 83.448 cặp, 324 dòng tổng hợp và sáu
ca minh họa; [giao thức và lệnh xác nhận](docs/week9_loss_analysis.md).
Mục 4 đã được sinh viên xác nhận run `db79ffdd998e49bf942c19e4bd86c232`,
42 artifact khớp tham chiếu; 15 tests mới/toàn repo 708 tests đạt và
xem được báo cáo. Mục 4 commit `7d78fa3`. Mục 5 đã tổng hợp và
đối chiếu số liệu trong [báo cáo tuần 9](reports/week9_sensitivity.md).
Đã đủ năm đầu mục; phần viết chờ sinh viên đọc/góp ý trước tuần 10.
