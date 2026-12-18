# Thiệp cưới

Triển khai miễn phí trên **Vercel Hobby + Supabase Free**: xem [DEPLOY.md](DEPLOY.md). Hướng dẫn Docker bên dưới vẫn dùng được cho môi trường local.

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

## Truy cập trực tiếp trong mạng LAN

Mặc định cổng web chỉ lắng nghe trên 127.0.0.1. Để mở thêm địa chỉ LAN, thêm hai dòng sau vào .env trên máy chạy Docker, thay IP bằng IP thật của máy đó (Linux/macOS).

```env
LAN_IP=192.168.2.9
COMPOSE_FILE=compose.yaml:compose.lan.yaml
```

Chạy `docker compose up -d web` và kiểm tra `docker compose port web 8000` hoặc `docker compose ps`. Từ máy khác trong mạng, mở http://192.168.2.9:5050/health để kiểm tra. Nếu dùng Windows, thay dấu hai chấm giữa hai tên tệp bằng dấu chấm phẩy. Khi IP máy thay đổi, cập nhật LAN_IP và chạy lại lệnh up. Quick Tunnel trên cùng máy vẫn trỏ về 127.0.0.1:5050. Dùng HTTPS khi đăng nhập qua mạng không tin cậy.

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


## Mẫu Hoa Trắng và hiệu ứng

Chọn Hoa Trắng tại bước Chọn mẫu. Ở Tinh chỉnh, nút Áp dụng hiệu ứng mẫu Hoa Trắng bật bộ hiệu ứng gợi ý. Có thể dùng các hiệu ứng này với bất kỳ mẫu nào.

Tùy chọn gồm lá, cánh hoa, tim rơi (mật độ nhẹ hoặc vừa), hiện dần khi cuộn, pháo hoa, nút thả tim, tự cuộn có nút dừng, chuyển ảnh bìa, album phóng to có vuốt ảnh và bật nhạc khi chạm mở. Tự cuộn dừng khi người xem chạm, cuộn hoặc nhập liệu. Chế độ giảm chuyển động của thiết bị tắt các chuyển động tự động. Chọn bước Xem trước để trải nghiệm, rồi Xuất bản để áp dụng. Nhạc có thể cần thao tác bật thủ công theo quy định trình duyệt.

Bố cục Hoa Trắng tham khảo https://dieuhai.vercel.app/happpywedding. Họa tiết SVG được dựng riêng, nội dung và ảnh lấy từ thiệp của người dùng.


## Tùy chỉnh lịch trình

Trong Thông tin → Lịch trình, đặt tiêu đề, thêm sự kiện và dùng nút Lên/Xuống để sắp xếp. Mỗi sự kiện có tên tự đặt, loại nghi lễ hoặc tiệc, bên nhận thiệp, ngày, giờ bắt đầu, giờ đón khách, dòng âm lịch tự nhập, nơi tổ chức, địa chỉ nhiều dòng và link Maps. Chọn một mục làm ngày cho ảnh bìa, lịch tháng và đếm ngược. Nếu mục đó không hiện trên thiệp của bên đang xem, ứng dụng dùng mục có ngày giờ đầu tiên trên thiệp đó.

Thông tin lễ và tiệc ở thiệp đã tạo sẽ tự chuyển thành danh sách khi mở trình chỉnh sửa. Chưa chốt lịch thì để trống cả phần ngày giờ và địa điểm. Cần ít nhất một mục đầy đủ ngày giờ để lưu.

### Album xếp lớp

Trong Ảnh cưới, chọn Bố cục album để dùng ảnh xếp lớp hoặc lưới. Chế độ Theo mẫu dùng xếp lớp cho Hoa Trắng. Người xem có thể bấm mũi tên hoặc vuốt ngang, mở ảnh giữa và chọn Xem tất cả để duyệt lưới ảnh. Chế độ giảm chuyển động tắt chuyển động đổi lớp.

### Hộp quà mừng cưới

Ở Tinh chỉnh → QR mừng cưới, bật Hộp quà chạm để mở. Nhập ngân hàng, số tài khoản, chủ tài khoản và tải QR riêng cho từng người. Số tài khoản được lưu như văn bản để giữ số 0 đầu. Khách chạm hộp quà để mở cửa sổ, chọn người nhận, sao chép số tài khoản hoặc tải ảnh QR gốc. Bỏ chọn hiệu ứng để hiện trực tiếp thông tin mừng cưới.

### Nút điều khiển trên thiệp

Tinh chỉnh → Hiệu ứng có lựa chọn hiện nút nhạc, thả tim và tự cuộn. Bộ nút dùng chung trên mọi mẫu, có kiểu hiển thị riêng để CSS từng mẫu không thay đổi kích thước và màu biểu tượng. Nút nhạc chỉ hiện khi có tệp nhạc. Trạng thái phát/tắt nhạc luôn theo trình phát thực tế, kể cả khi bắt đầu phát lúc mở thiệp.


Hiệu ứng trên màn hình lớn tự tăng số lá/cánh hoa theo chiều rộng, tối đa 72 phần tử. Pháo hoa phân bố trên toàn khung nhìn và dùng kích thước canvas phù hợp màn hình độ phân giải cao. Bộ nút nổi chỉ còn nhạc, tim và tự cuộn theo tùy chọn của chủ thiệp.
