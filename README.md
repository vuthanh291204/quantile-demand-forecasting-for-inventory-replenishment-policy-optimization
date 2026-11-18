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

Các file thư viện:

- `requirements.txt`: chỉ tên gói, không ghim phiên bản; có `torch`
  (tên gói cài đặt của PyTorch).
- `requirements-lock.txt`: phiên bản chính xác của môi trường Windows /
  Python 3.12 / CPU hiện đã kiểm tra, gồm `torch==2.15.0+cpu` và nguồn
  tải CPU chính thức. Dùng file này khi tái tạo môi trường.
- `requirements-torch-cpu.txt`: bộ bổ sung PyTorch CPU cho môi trường
  đã có thư viện nền, giữ để dùng lại các lệnh tuần 7 trước đó.

Trong `.venv` mới, cài bộ phiên bản đã ghi:

```powershell
python -m pip install -r requirements-lock.txt
```

Tuần 1–6 đã hoàn thành. Luồng demo Streamlit và hướng dẫn chạy sản phẩm
đầy đủ thuộc phần triển khai tiếp theo; xem các tiêu chí nghiệm thu
và ưu tiên cập nhật trong tài liệu mục tiêu.
