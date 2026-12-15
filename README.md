# Thiệp cưới

Ứng dụng Flask và Gunicorn chạy trong container web. PostgreSQL 17 chạy trong container db và lưu dữ liệu ở volume pgdata. Ảnh, nhạc và khóa phiên nằm trong volume webdata. Tệp .env và thư mục backups không đưa lên Git.

## Khởi chạy trên máy mới

Cần Docker Compose và Python 3. Mở thư mục dự án và chạy

```sh
python3 scripts/init.py
docker compose up -d --build --wait
```

Script init tạo tệp .env với mật khẩu PostgreSQL ngẫu nhiên. Giữ lại .env khi cập nhật. Không dùng `docker compose down -v` nếu muốn giữ dữ liệu.

1. Vào [Đăng ký](http://127.0.0.1:5050/register) để tự đặt email và mật khẩu từ 10 ký tự. Mỗi tài khoản bắt đầu với danh sách trống. Chưa có xác minh email hay đặt lại mật khẩu qua email.
2. Trong [Thiệp của tôi](http://127.0.0.1:5050/admin), đặt tên và chọn Tạo thiệp. Chọn mẫu, sửa thông tin, ảnh, nhạc và hiệu ứng. Lần đầu tạo thiệp, trình sửa hiển thị nội dung minh họa.
3. Lưu nháp chỉ cho chủ thiệp xem. Xuất bản để khách truy cập đường dẫn riêng của thiệp. Có thể đổi tên và ngừng chia sẻ từ mục Quản lý. Nếu đã có bản nháp, ngừng chia sẻ sẽ giữ bản nháp đó.
4. Trong mỗi thiệp, vào Khách mời để sao chép đường dẫn bên nhà gái hoặc nhà trai, tạo liên kết riêng từng khách, quản lý phản hồi và tải Excel. Ai có liên kết cá nhân đều có thể cập nhật phản hồi của khách đó.
5. Mở Đổi mật khẩu trong Thiệp của tôi để thay đổi mật khẩu và đăng xuất các phiên khác.

## Cloudflare Tunnel

Trên máy chủ, đặt PUBLIC_URL trong .env thành tên miền HTTPS thực, ví dụ `PUBLIC_URL=https://cuoi.example.com`. Chạy lại `docker compose up -d --wait`. Khi đã đặt PUBLIC_URL, cookie phiên yêu cầu kết nối an toàn. Hãy dùng HTTPS qua tên miền để đăng nhập và gửi phản hồi.

Khi cloudflared chạy trực tiếp trên máy chủ, trỏ tên miền tới `http://127.0.0.1:5050`. Khi dùng container cloudflared cùng mạng Compose, trỏ tới `http://web:8000`. Không mở cổng PostgreSQL ra Internet. Tránh cache trang HTML động. Đăng ký mở cho mọi người truy cập. Trước khi sử dụng công khai, nên cấu hình giới hạn đăng ký, đăng nhập, gửi phản hồi và dung lượng lưu trữ tại máy chủ hoặc proxy.

## Sao lưu và khôi phục

Chạy `python3 scripts/backup.py` khi cả hai container đang chạy. Thao tác này tạo thư mục backups. Gói backups chứa dữ liệu tài khoản, bản băm mật khẩu, thiệp, khách mời và tệp tải lên. Gói không mã hóa, cần chuyển riêng qua kênh bảo mật. Tránh thay đổi dữ liệu trong lúc sao lưu.

Để khôi phục trên máy mới với volume PostgreSQL trống, chạy các lệnh sau trong thư mục dự án trước khi chạy web lần đầu. Điều chỉnh đường dẫn gói sao lưu.

```sh
python3 scripts/init.py
docker compose up -d --wait db
tar -xzf /duong/dan/wedding-YYYYMMDD-HHMMSS.tar.gz
docker compose exec -T db pg_restore -U wedding -d wedding --no-owner --single-transaction < wedding.dump
docker compose up -d --build --wait
tar -cf - media | docker compose exec -T web tar -C /app/data -xf -
```

Cất wedding.dump ở nơi riêng tư rồi đăng nhập lại bằng tài khoản đã tạo. Nếu chỉ chuyển mã nguồn, chạy các lệnh khởi chạy thông thường và đăng ký mới.

Ảnh mẫu từ Unsplash. Ảnh bìa ở https://images.unsplash.com/photo-1519741497674-611481863552 và ảnh album theo mẫu https://images.unsplash.com/photo-<tên tệp không gồm đuôi jpg>. Phông chữ từ Google Fonts kèm giấy phép trong static. Nhạc mẫu được tổng hợp bằng mã.
