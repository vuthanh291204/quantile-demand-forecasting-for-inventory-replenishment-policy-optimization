# Tuần 11, mục 4 — Tự đóng gói và chạy demo bằng Docker

Mục demo đã được sinh viên xác nhận, commit `5be1b38`. Theo yêu cầu
của sinh viên, agent chuẩn bị file, kiểm tra cục bộ và giải thích;
sinh viên tự chạy các lệnh Docker rồi gửi output. Chưa có build hoặc
container demo được agent thực thi, chưa triển khai lên hosting.

Đọc cùng [mục tiêu sản phẩm](project_objectives.md),
[giả định](assumptions.md) và [phạm vi demo](week11_demo.md).

## 1. Bước nền đã được sinh viên xác nhận

- Docker Desktop 4.27.1; Client/Engine 25.0.2; Server Linux/amd64.
- WSL 2.6.3.0; các môi trường Docker dùng WSL 2.
- `docker info --format '{{.OSType}}'` trả `linux`.
- Context `default` kết nối được. Không cần chuyển context chỉ vì có
  thêm `desktop-linux` trong danh sách.
- `docker run --rm hello-world` đã tải và chạy thành công, in
  `Hello from Docker!`. Digest sinh viên gửi:
  `sha256:1e4c05b897a751332ce85c7e9449da2d93514ea2dea6dbb0e2753c9e949b2bfa`.

Đây là xác nhận Docker chạy được container mẫu. Chưa chứng minh image
demo của dự án build/chạy được hoặc tái tạo đúng kết quả.

## 2. Các khái niệm dùng trong mục này

**Dockerfile** là công thức tạo gói: dùng Python nào, cài thư viện gì,
chép file nào và khởi động ứng dụng bằng lệnh gì.

**Image** là gói được tạo sau khi build, chứa Python, thư viện, code và
các nguồn demo đã chuẩn bị. **Container** là một lần chạy image đó.
Container dùng Python riêng trong image, độc lập với `.venv` trên máy.

**Build context** là tập file Docker được phép nhận từ thư mục hiện
tại. `.dockerignore` lọc tập này; nó có vai trò riêng với `.gitignore`.
Parquet không nằm trong Git vẫn có thể được Docker chép từ ổ đĩa máy
sinh viên vào image khi build ở thư mục dự án hiện tại.

Nguồn: [khái niệm Docker](https://docs.docker.com/learn/content/what-is-a-container/),
[build context và dockerignore](https://docs.docker.com/build/concepts/context/).

## 3. Vì sao có bộ thư viện demo riêng?

`requirements-lock.txt` giữ môi trường nghiên cứu Windows/Python 3.12,
gồm notebook, PyTorch và gói dành cho Windows. Không sửa lock này chỉ
để đóng gói demo Linux.

`requirements-demo.txt` giữ nguyên phiên bản của các gói cần cho demo
và các phụ thuộc tương ứng từ lock nghiên cứu. Đã lần theo metadata
phụ thuộc với điều kiện Python 3.12/Linux. Phiên bản Streamlit, pandas,
NumPy, PyArrow, Plotly và LightGBM không đổi so với môi trường đã chốt.
Việc wheel Linux có cài/chạy được vẫn phải được xác nhận bằng build.

Demo đọc dự báo LightGBM/GRU đã lưu; không chạy mô hình PyTorch hoặc
huấn luyện khi sử dụng. Vì vậy image này không cài PyTorch. Quyết định
này không thay thí nghiệm GRU đã lưu hoặc vai trò ứng viên của PyTorch.

Các module hiện tại vẫn import LightGBM và MLflow, nên giữ LightGBM và
`mlflow-skinny` cùng các phụ thuộc cần thiết. Có gói `fastapi` trong
danh sách vì MLflow phụ thuộc vào nó; dự án **chưa tạo API FastAPI riêng**.
Không cần mở MLflow server, truy cập MLflow database hay tài khoản khi demo.

## 4. Đọc Dockerfile theo thứ tự

1. `FROM python:3.12-slim-bookworm`: dùng image Python 3.12 trên Debian
   làm nền. Đây là môi trường Linux riêng của container. Tag nền chưa
   khóa bằng digest, nên cần lưu log build và image ID của lần nghiệm
   thu; chưa khẳng định hai lần build sẽ giống từng byte.
2. `ENV`: tắt file bytecode, in log ngay và tắt thông báo gợi ý skill
   MLflow. Không thay thuật toán hoặc tham số dự báo/đặt hàng.
3. `WORKDIR /app`: đặt thư mục chạy bên trong container.
4. `apt-get`: cài `libgomp1` cho thư viện OpenMP của LightGBM và `git`
   cho phụ thuộc GitPython của MLflow. Phần này chạy khi build image.
5. Chép `requirements-demo.txt`, cài thư viện rồi chạy `pip check`.
   Tách bước này khỏi code để Docker tái dùng lớp thư viện khi phù hợp.
6. `COPY`: chép app, code Python, sáu cấu hình/metadata, theme, parquet
   tập con, bundle `9c94...` và đối chiếu `daceb...` đúng nguồn đã ghim.
   Không chép `.venv`, `mlruns`, raw M5 hoặc toàn bộ lịch sử thí nghiệm.
7. `USER demo`: ứng dụng và bước kiểm tra chạy bằng user thường trong
   image; việc này không tạo tài khoản Windows trên máy sinh viên.
8. `RUN python -m app.check_demo`: nạp nguồn, kiểm tra checksum và các
   ca đã xác nhận. Thiếu nguồn hoặc lệch kết quả thì build thất bại.
9. `HEALTHCHECK`: khi container chạy, kiểm tra endpoint sức khỏe của
   Streamlit. Health `healthy` chỉ nói server đáp ứng, không thay kiểm
   tra số liệu hoặc xem giao diện.
10. `CMD`: khởi động Streamlit ở cổng 8501 bên trong container; không
    học mô hình. `EXPOSE` mô tả cổng này; lệnh `docker run -p` mới nối
    cổng của máy sinh viên với cổng container.

[Dockerfile](../Dockerfile), [dockerignore](../.dockerignore),
[bộ thư viện demo](../requirements-demo.txt),
[kiểm tra nguồn và kết quả](../app/check_demo.py).
Tham khảo [hướng dẫn Docker của Streamlit](https://docs.streamlit.io/deploy/tutorials/docker).

Image chứa file `subset_long.parquet` nguyên trạng để khớp checksum
bundle; file gốc có cả các kỳ train/validation/test. Tầng planning
lọc tới d_1773 trước khi đề xuất/replay, như demo hiện tại. Không mô tả
image là không chứa nhãn test; script kiểm tra không chấm test tồn kho.
Các giả định chi phí, L=3, pipeline, lost sales và giới hạn khuyến nghị
giữ nguyên. Đây là image chạy demo, không là bộ tái huấn luyện toàn dự án.

## 5. Chặng hiện tại — sinh viên tự build

Giữ Docker Desktop đang chạy. Mở PowerShell tại thư mục gốc có
`Dockerfile`. Không cần kích hoạt `.venv` hoặc cài thư viện demo lên máy:

```powershell
docker build --progress=plain -t m5-inventory-demo:week11 .
```

- `build`: tạo image theo Dockerfile.
- `--progress=plain`: in log từng bước để dễ đọc và gửi khi cần sửa lỗi.
- `-t m5-inventory-demo:week11`: đặt tên và tag cho image; đây không
  phải tag Git `v1.0-experiments` của thí nghiệm.
- Dấu `.` cuối lệnh: lấy build context từ thư mục dự án hiện tại.

Lần đầu cần tải image nền, gói Debian và wheel Python. Thời gian/dung
lượng image chưa được đo; không dùng kích thước dữ liệu để dự đoán
kích thước image. Hiện bản chép file theo các lệnh COPY có khoảng
19,36 MB; con số này chưa gồm Python, hệ điều hành hoặc thư viện.

Log cần có `status: PASSED` của bước `app.check_demo`, `system: Linux`,
297 chuỗi, tồn đầu mặc định cho lượng đặt `[0, 0, 15]`, lượng đáp ứng
`[21, 21, 21]`, ca tồn 0 `[19, 18, 19]`, nhóm đối chiếu `[264, 264, 264]`.
Build phải kết thúc thành công với tên image đã chọn. Nếu có lỗi,
gửi phần từ bước lỗi tới cuối; không đổi dữ liệu/hash hoặc bỏ bước
kiểm tra để làm cho build thành công.

**Gửi output build trước.** Agent đối chiếu rồi mới hướng dẫn thực thi
chặng 6. Các lệnh bên dưới được ghi để giải thích luồng tiếp theo,
chưa là xác nhận đã chạy hoặc yêu cầu làm tất cả trong một lượt.

## 6. Chặng sau — chạy image và đối chiếu demo

Sau khi build được xác nhận, chạy foreground để nhìn thấy log:

```powershell
docker run --rm --name m5-inventory-demo -p 127.0.0.1:8502:8501 m5-inventory-demo:week11
```

Cổng **8502 trên máy** nối vào **8501 trong container**; chọn 8502 để
có thể giữ bản Streamlit hiện tại ở 8501. Mở `http://localhost:8502`.
Không gắn thư mục dữ liệu hoặc `.venv` từ máy vào container: tất cả
nguồn demo đã nằm trong image. `--rm` dọn container của lần chạy này
khi nó kết thúc; image và dữ liệu gốc trong repo vẫn giữ.

Giữ terminal trên chạy. Ở PowerShell thứ hai, kiểm tra:

```powershell
Invoke-RestMethod http://127.0.0.1:8502/_stcore/health
docker inspect --format '{{.State.Health.Status}}' m5-inventory-demo
docker exec m5-inventory-demo python -m app.check_demo
docker image inspect --format '{{.Id}} {{.Os}}/{{.Architecture}} {{.Size}}' m5-inventory-demo:week11
```

Endpoint cần trả `ok`; health có thể còn `starting` trước lượt kiểm
tra đầu, sau đó mới `healthy`. Script kiểm tra trong container phải
trả PASSED cùng số liệu chuẩn; lưu cả image ID, nền Linux/amd64 và số
byte kích thước thực tế. Sau đó xem ca UI mục 1–4 trong
[hướng dẫn demo](week11_demo.md), gồm không nhu cầu và đầu vào sai.
Đối chiếu bằng CSV/JSON tải xuống; cùng đầu vào cần cho cùng lượng
đặt/đáp ứng. So tiền theo các giá trị tham chiếu và dung sai đã ghi
trong script; không chọn lại tham số bằng kết quả này.

Dừng bằng `Ctrl+C` ở terminal đang chạy container. Không cần xóa image
hoặc dọn toàn bộ Docker. Kết quả CSV/JSON tải qua browser nằm trên máy
người dùng; ứng dụng không sửa lịch sử thí nghiệm trong image/repo.

## 7. Môi trường sạch và điểm nghiệm thu

Container Linux tạo mới, không mount môi trường/dữ liệu của máy và
vẫn chạy đúng sẽ là bằng chứng cho môi trường thư viện đóng gói sạch.
Chưa tự gọi đó là đã thử trên một máy vật lý thứ hai. Nếu cần và có
máy khác có Docker, có thể xuất image rồi load/chạy ở đó; hướng dẫn
chuyển image sẽ làm sau khi bản cục bộ được xác nhận.

Chỉ nghiệm thu mục Docker sau khi có build thành công, script/health
đạt trong container, sinh viên mở/xem luồng và đối chiếu output. Giữ
khác biệt giữa kết quả kiểm tra Windows tạm, Linux container và máy
thứ hai. Chưa có hosting công khai hoặc kết luận hiệu quả kho thực tế.

Với mục có code, chờ sinh viên gửi output/xác nhận rồi commit tiếng
Anh trước mục tiếp theo. README tổng hợp và ảnh/video sẽ hoàn thiện
trên đúng image đã kiểm tra; không lấy PDF bản in bị cắt ngang làm
bằng chứng đã nhìn đủ mọi cột hoặc toàn bộ biểu đồ.

## 8. Kiểm tra chuẩn bị cục bộ, chờ sinh viên build

- 67 phiên bản trong bộ demo khớp lock nghiên cứu; kiểm tra metadata
  phụ thuộc với điều kiện Python 3.12/Linux không thiếu gói. Chưa coi
  đây là bằng chứng cài được wheel hoặc chạy được trên Linux.
- Đã tạo một venv Windows/Python 3.12.10 riêng trong thư mục tạm,
  chỉ cài `requirements-demo.txt`; `pip check` không có xung đột.
- Chép đúng nguồn theo các lệnh COPY sang thư mục tạm khác: 115 file,
  19.364.174 byte, không có `.venv` hoặc `mlruns`. Script kiểm tra đã
  PASSED trong môi trường thư viện riêng và trên bản chép nguồn này.
- Dùng bộ lọc `.dockerignore` của Docker Python SDK để đối chiếu: 117
  file/19.366.255 byte gồm Dockerfile và dockerignore, đủ file COPY;
  không có raw M5, `.venv`, `.git`, `mlruns` hoặc `.pytest_tmp`. Đây là
  kiểm tra tĩnh bằng SDK; Docker CLI khi build là lần xác nhận thực tế.
- Máy chủ Streamlit riêng trên bản chép/môi trường riêng trả `ready`;
  ca mặc định giữ `[0, 0, 15]`, JSON giữ trạng thái xem xét thủ công.
  Chuyển biểu đồ GRU vẫn giữ lượng đặt; nạp được đối chiếu 264 chuỗi.
  Không thấy lỗi/cảnh báo mới trong console; đã dừng máy chủ kiểm tra.
- Cố ý bỏ parquet trong bản chép thử: script trả FAILED và exit 1,
  không tạo `mlruns`; đã trả lại file nguyên trạng sau kiểm tra.
- 34 tests demo cũ đạt trong **26,96 giây**; Ruff và `git diff --check`
  đạt. Không đổi code `src`, service/UI cũ hoặc lock nghiên cứu. Không
  chạy lại toàn bộ 834 tests chỉ cho phần đóng gói này; số 834 ở mục
  trước là kết quả sinh viên đã xác nhận, không là lần chạy mới.

[Biên bản chuẩn bị và hash](../reports/demo/week11_docker/preparation.json).
Biên bản chuẩn bị giữ nguyên trạng thái trước build. Log sinh viên xác
nhận build ở mục 9 dưới đây; chưa commit mục Docker hoặc đánh dấu tiêu
chí môi trường sạch đã hoàn tất trước khi kiểm tra container chạy demo.

## 9. Build Linux đã được sinh viên thực hiện và xác nhận

Sinh viên gửi [log build đầy đủ](../reports/demo/week11_docker/student_build.log).
Đã đối chiếu [biên bản build](../reports/demo/week11_docker/student_build_confirmation.json):

- Build hoàn tất, image `m5-inventory-demo:week11`, ID
  `sha256:5ef7892dd0642035fae1d1fd3e29be135c01b8d269d4d1e23ea29242d03740d1`.
- Nền `python:3.12-slim-bookworm` được resolve tại digest
  `sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64`.
  Dockerfile vẫn dùng tag; chưa thay code sau lần build đã xác nhận.
- Context Docker CLI báo 19,38 MB; đây chưa phải kích thước image.
- Cài thư viện Linux và `pip check` đạt. `app.check_demo` PASSED trên
  Linux/Python **3.12.16**, đủ 297 chuỗi; lượng đặt `[0, 0, 15]`, đáp
  ứng `[21, 21, 21]`, tồn 0 `[19, 18, 19]`, tiền và đối chiếu 264
  chuỗi khớp tham chiếu. Không nhu cầu giữ null, không tự chọn chính
  sách, không huấn luyện hoặc chấm test tồn kho mới.
- Bốn file đóng gói vẫn khớp hash biên bản chuẩn bị. Chỉ lưu log/
  kết quả nhận được, không thực thi Docker thay sinh viên.

Cảnh báo pip chạy bằng root phát sinh ở lớp cài thư viện khi build;
Dockerfile chuyển sang `USER demo` trước kiểm tra và khởi động app.
Không cần cài lại thư viện hoặc sửa Dockerfile chỉ vì cảnh báo đó.

Sau build, sinh viên đã làm chặng 6 và gửi xác nhận ở mục 10 dưới đây.
Biên bản build giữ nguyên phạm vi tại thời điểm trước khi chạy server.

## 10. Xác nhận chạy container ngày 29/11/2026

[Biên bản chạy container](../reports/demo/week11_docker/student_runtime_confirmation.json)
ghi nhận output sinh viên gửi:

- Endpoint ở cổng 8502 trả `ok`; Docker health trả `healthy`.
- `docker exec ... python -m app.check_demo` trả PASSED trên
  Linux/Python 3.12.16. Toàn bộ kết quả JSON khớp bước kiểm tra trong
  build, gồm số lượng, tiền, no-demand, không phụ thuộc nhãn tương lai,
  nhóm đối chiếu và trạng thái không tự chọn chính sách.
- Image ID khớp bản build đã xác nhận, nền `linux/amd64`, kích thước
  **967.635.635 byte**, xấp xỉ **967,64 MB** theo đơn vị thập phân.
  Kích thước image khác với lượng file context gửi vào build.
- Sinh viên xác nhận mở được giao diện của container và tải JSON.
  Chưa nhận file JSON tải xuống để tự kiểm tra nội dung, chưa suy ra
  sinh viên đã thao tác mọi ca UI hoặc agent đã xem UI trực tiếp.
- Code đóng gói vẫn khớp hash chuẩn bị/build; không sửa Dockerfile,
  thư viện hoặc thuật toán sau khi nhận kết quả. Agent không chạy
  Docker hoặc triển khai thay sinh viên.

Chốt mục Docker trong phạm vi image/container Linux chạy cục bộ theo
hướng dẫn. Đây là bằng chứng môi trường thư viện đóng gói sạch; chưa
là thử trên máy vật lý thứ hai hoặc deploy hosting. Chốt commit tiếng
Anh trước khi hoàn thiện README tổng hợp và ảnh/video tuần 11. Ảnh/
video chưa có; sinh viên đề nghị được hướng dẫn chụp.
