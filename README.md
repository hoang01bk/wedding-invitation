# Thiệp cưới

## Chạy bằng Docker Compose

Mở Docker Desktop. Trong thư mục dự án, chạy các lệnh sau trên macOS hoặc Linux. Lệnh tạo .env chỉ chạy khi chưa có tệp này.

```sh
mkdir -p data
test -f .env || printf 'APP_UID=%s\nAPP_GID=%s\n' "$(id -u)" "$(id -g)" > .env
docker compose up -d --build --wait
```

Mở [thiệp](http://127.0.0.1:5050/) hoặc [quản trị](http://127.0.0.1:5050/admin). Xem mật khẩu bằng `cat data/password` nếu chưa đặt ADMIN_PASSWORD. Docker gắn trực tiếp thư mục data của máy vào /app/data. Thư mục này được giữ lại khi tạo lại container.

- Xem trạng thái bằng `docker compose ps`.
- Xem nhật ký bằng `docker compose logs -f web`.
- Dừng bằng `docker compose down`.
- Nếu cổng 5050 đã có ứng dụng khác sử dụng, thêm dòng `PORT=5051` vào .env rồi chạy lại lệnh up và mở cổng 5051.

## Chuyển máy và dùng Cloudflare Tunnel

Git chứa mã nguồn và ảnh mẫu. Dữ liệu riêng nằm trên máy chạy Docker. Không đưa tệp .env, thư mục data hoặc bản sao lưu lên Git. Chỉ chạy một máy nhận phản hồi chính thức để tránh tách dữ liệu.

### 1. Sao lưu trên máy cũ

Chạy `python3 scripts/backup.py` ở thư mục dự án. Tệp trong backups chứa SQLite (thiệp, bản nháp, khách mời, phản hồi, lời chúc) và tệp tải lên, kể cả tệp cũ chưa xóa khỏi ổ đĩa. Tệp không được mã hóa. Chuyển riêng qua kênh bảo mật như SCP. Không dùng Git để chuyển tệp này. Tránh chỉnh sửa trong lúc chuyển máy. Tạo bản sao mới trước khi chuyển nếu đã phát sinh dữ liệu.

### 2. Khôi phục trên máy mới

Clone repository và mở thư mục dự án trên Linux hoặc macOS có Docker Compose. Nếu dùng Git bundle, chạy `git clone /duong/dan/wedding.bundle wedding_invitation` rồi `cd wedding_invitation`. Chạy khi thư mục data trên máy đích chưa tồn tại. Thay đường dẫn tệp và tên miền bằng giá trị thật.

```sh
(
  set -eu
  test ! -e data && test ! -e .env || { echo "Máy này đã có dữ liệu hoặc cấu hình. Dừng để tránh ghi đè."; exit 1; }
  umask 077
  tar -xzf /duong/dan/wedding-YYYYMMDD-HHMMSS.tar.gz
  printf 'APP_UID=%s\nAPP_GID=%s\n' "$(id -u)" "$(id -g)" > .env
  echo 'PUBLIC_URL=https://cuoi.example.com' >> .env
  docker compose up -d --build --wait
)
```

Để bắt đầu với dữ liệu mẫu, thay dòng tar bằng `mkdir data`. Không sao chép .env của máy cũ. Bản sao lưu không chứa data/key và data/password nên các phiên cũ không có hiệu lực. Nếu không đặt ADMIN_PASSWORD, đọc mật khẩu mới bằng `cat data/password` trên máy đích. Không có tên tài khoản. Mật khẩu này được giữ khi tạo lại container. Nếu đặt ADMIN_PASSWORD trong .env hoặc shell, giá trị đó được ưu tiên. Chạy `docker compose up -d --force-recreate --wait` sau khi đổi cấu hình. Để đăng xuất toàn bộ phiên cũ, dừng ứng dụng rồi chuyển data/key sang nơi riêng an toàn trước khi khởi động lại.

### 3. Cấu hình tên miền

Khi cloudflared chạy trực tiếp trên cùng máy với Docker, tạo [Published application route](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/routing-to-tunnel/) cho tên miền đã chọn, dịch vụ HTTP tại `http://127.0.0.1:5050`. Nếu chạy cloudflared trong container riêng, kết nối cùng mạng Compose và dùng `http://web:8000`. Không mở cổng 5050 trên router.

Đặt PUBLIC_URL là gốc HTTPS công khai, không thêm /admin. Khi có PUBLIC_URL, cookie phiên chỉ gửi qua kết nối an toàn. Kiểm tra đăng nhập, link sao chép, Excel và RSVP qua tên miền HTTPS. Bỏ qua bộ nhớ đệm Cloudflare cho trang HTML động, nhất là /admin, /admin/*, /i/* và /moi/*.

Trước khi công khai, nên tạo [Cloudflare Access](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/) chỉ cho phép email quản trị vào các đường dẫn /admin, /admin/* và /editor. Kiểm tra bằng cửa sổ ẩn danh để chắc chắn khách mở được thiệp và không truy cập được phần quản trị. Nếu đổi tên miền, mã khách vẫn giữ nguyên khi khôi phục dữ liệu nhưng cần gửi lại liên kết theo tên miền mới.

## Chạy trực tiếp khi phát triển

Chạy tại thư mục dự án với Python 3.9 trở lên. Hai lệnh đầu chỉ cần khi cài mới.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/flask --app app run --port 5050
```

Mở http://127.0.0.1:5050/admin và dùng mật khẩu trong data/password hoặc biến môi trường ADMIN_PASSWORD nếu đã đặt. Trang khách ở http://127.0.0.1:5050/. Một bản cài đặt phục vụ một thiệp.

Sao lưu thư mục data riêng tư. Gỡ ảnh và nhạc khỏi thiệp vẫn giữ tệp cũ trên máy chủ. Người có đường dẫn trực tiếp vẫn mở được tệp. Chỉ tải nội dung bạn muốn chia sẻ công khai.

Khi triển khai thật, dùng máy chủ WSGI với HTTPS, lưu data trên ổ bền vững, đặt giới hạn tần suất đăng nhập và gửi phản hồi, cho phép tải lên tối đa 60 MB mỗi lần. Không công khai máy chủ phát triển Flask.

Ảnh minh họa từ Unsplash. Ảnh bìa ở https://images.unsplash.com/photo-1519741497674-611481863552 và ảnh album theo mẫu https://images.unsplash.com/photo-<tên tệp không gồm đuôi jpg>. Phông chữ từ Google Fonts kèm giấy phép trong static. Nhạc mẫu được tổng hợp bằng mã.

## Tùy chỉnh thiệp và mời khách

1. Trong /editor hoặc /admin, chọn mẫu, bật hoặc tắt phong bì, điền thông tin tiệc. Nhập ngày, giờ và địa điểm riêng cho Lễ Vu Quy và Lễ Thành Hôn. Chọn Hai nhà tổ chức tiệc riêng để nhập giờ đón khách, giờ khai tiệc và địa điểm cho mỗi nhà. Bỏ chọn và lưu sẽ xóa thông tin tiệc thứ hai.
2. Thêm các cột mốc theo thứ tự muốn hiển thị. Tải ảnh QR của từng người nếu muốn mở phần mừng cưới. Chọn Lưu nháp để lưu riêng trên máy chủ. Bản nháp tự mở khi bạn quay lại. Chọn Xuất bản để áp dụng thay đổi cho tất cả liên kết. Trang này vẫn chỉ truy cập được trong mạng đã cấu hình. Trên điện thoại, chọn bước 4 để xem trước.
3. Tại Danh sách khách mời, nhập mỗi tên một dòng. Chọn bên mời rồi tạo liên kết. Mỗi lần tạo sẽ sinh mã mới kể cả với tên trùng. Dùng lại liên kết cũ để cập nhật phản hồi. Phản hồi qua trang chung được lưu riêng cho mỗi lần gửi.
4. Mở thiệp để kiểm tra rồi sao chép liên kết. Người có liên kết riêng có thể xem tên và thay đổi phản hồi của khách đó. Hãy bảo mật tệp Excel vì chứa các liên kết riêng. Liên kết dùng PUBLIC_URL nếu đã cấu hình, nếu không sẽ dùng địa chỉ đang mở trang quản trị.
5. Đồng hồ ưu tiên giờ Lễ Thành Hôn, sau đó đến Lễ Vu Quy, cuối cùng là giờ khai tiệc. Các giờ đều theo giờ Việt Nam. Mỗi nút Google Calendar mở một sự kiện dài 2 giờ để khách chỉnh sửa và lưu.

### Bố cục điện thoại

Trong Chọn mẫu, chọn Điện ảnh (ảnh tràn màn hình), Vòm hoa (chân dung khung vòm) hoặc Tạp chí (tên phía trên ảnh). Chọn Xem trên điện thoại để kiểm tra trước khi lưu. Trên màn hình nhỏ, biểu tượng mắt ở thanh trên mở bản xem thử, menu ba chấm có mục Khách mời.


### Bên mời

Mọi thiệp đều ghi Lễ Vu Quy và Lễ Thành Hôn với lịch riêng cho từng lễ. Nếu chưa có lịch, thiệp vẫn hiện cả hai tên lễ. Thiệp /moi/co-dau hiện tiệc nhà gái. Thiệp /moi/chu-re hiện tiệc nhà trai. Thiệp chung / hiện toàn bộ các tiệc. Nếu có một tiệc chung, cả ba link đều hiện cùng lịch tiệc. Chọn bên mời khi tạo liên kết có tên khách. Đổi bên mời của khách đã có trong mục Khách mời để giữ nguyên đường dẫn và phản hồi.
