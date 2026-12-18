# Vercel Hobby + Supabase Free

Ứng dụng giữ Flask và đăng nhập hiện tại. Database bắt đầu trống, không chuyển dữ liệu Docker cũ. Ảnh/nhạc dùng **Supabase Storage Free**, không cần tạo Vercel Blob. Docker vẫn chạy được với cách lưu file local nếu không cấu hình Supabase Storage.

## 1. Chuẩn bị Supabase

- Giữ organization ở gói **Free**, không nâng cấp.
- Mở **Connect → Transaction pooler**, sao chép URI PostgreSQL (thường cổng 6543). Dùng đúng hostname và username hiển thị trên dashboard, không tự thay bằng `db.PROJECT.supabase.co`.
- Thêm `sslmode=require` vào URI. Mật khẩu chứa ký tự đặc biệt cần URL-encode. Không gửi URI vào chat hoặc commit lên Git.
- Vào **Project Settings → API Keys**, lấy khóa legacy `service_role` cho backend. Không dùng khóa `anon`/publishable và không đưa khóa này xuống trình duyệt.
- Ghi lại Project URL dạng `https://PROJECT.supabase.co`.

## 2. Tạo bucket riêng tư

Trong **Storage**, tạo bucket tên `wedding-media`:

- **Public bucket: OFF**.
- Giới hạn mỗi file **15 MiB (15,728,640 bytes)**.
- Allowed MIME types: `image/jpeg`, `image/png`, `image/webp`, `audio/mpeg`, `audio/wav`, `audio/mp4`, `audio/ogg`.
- Không tạo policy cho phép anonymous upload/read; Flask cấp signed upload URL sau khi kiểm tra chủ thiệp.

Giới hạn bucket phải được đặt ở Supabase để server Storage thực thi, không chỉ dựa vào trình duyệt. File tải lên nhưng chưa lưu thiệp hoặc đã bị thay thế vẫn chiếm storage; có thể dọn các file không dùng trong dashboard. Không xóa file đang được thiệp sử dụng.

## 3. Tạo bảng một lần

Cách đơn giản nhất, không cần cài Python:

1. Mở file [scripts/schema.sql](scripts/schema.sql), sao chép toàn bộ nội dung.
2. Trong project Supabase, mở **SQL Editor → New query**.
3. Chọn role `postgres`, dán SQL và chọn **Run**.
4. Kiểm tra Table Editor, schema `public` có 6 bảng: `accounts`, `cards`, `site`, `guests`, `invites`, `wishes`.

SQL tạo bảng và bật RLS trong cùng một transaction. Không cần chạy thêm `migrate.py` nếu đã chạy SQL thành công.

Hoặc dùng CLI: cài Python **3.12**, rồi chạy từ **thư mục repo** (không phải `C:\Windows\System32`) trong PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$dbCredential = Read-Host 'Supabase transaction pooler URI' -AsSecureString
$env:DATABASE_URL = [System.Net.NetworkCredential]::new('', $dbCredential).Password
.\.venv\Scripts\python.exe scripts/migrate.py
Remove-Item Env:DATABASE_URL
```

Các lệnh trên hỗ trợ PowerShell 5.1 và 7, không hiển thị URI khi nhập. Không ghi mật khẩu vào script hoặc lịch sử lệnh.

Script tạo bảng và bật RLS để Supabase Data API không cho client anonymous đọc tài khoản/thiệp. App dùng kết nối SQL backend với role `postgres` từ URI dashboard; không chuyển sang SQL role không có quyền bypass RLS mà chưa thiết kế policy tương ứng. Không cần Supabase Auth.

## 4. Tạo project Vercel

- Dùng **Hobby**, không chọn Pro trial. Hobby dành cho mục đích cá nhân, phi thương mại.
- Import repo GitHub cá nhân, Root Directory là gốc repo.
- Vercel nhận diện Flask `app.py`. Không đặt Output Directory, không chạy Docker/Gunicorn.
- Build Command lấy từ `vercel.json`: `python scripts/build_vercel.py`. Script chép `static/` thành `public/static/` để CDN phục vụ, URL cũ `/static/...` được giữ.
- Python runtime được chọn là 3.12 qua `pyproject.toml`.
- `vercel.json` đặt Function tại Singapore (`sin1`) để gần Supabase `ap-southeast-1`. Nếu database ở vùng khác, đổi Function region cho gần database. Cấu hình này dùng được với Hobby, cần deployment mới để áp dụng.

## 5. Điền Environment Variables

Trong Vercel → Settings → Environment Variables, đặt cho **Production**:

| Biến | Giá trị |
| --- | --- |
| `DATABASE_URL` | URI Transaction pooler, có `sslmode=require` |
| `SECRET_KEY` | Chuỗi ngẫu nhiên cố định, đủ dài |
| `SUPABASE_URL` | `https://PROJECT.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | Khóa `service_role`, chỉ backend |
| `SUPABASE_STORAGE_BUCKET` | `wedding-media` |
| `PUBLIC_URL` | `https://TEN-APP.vercel.app` |

Sinh SECRET_KEY trên máy rồi chép kết quả vào dashboard:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Giữ SECRET_KEY cố định giữa các deployment để phiên đăng nhập không bị vô hiệu hóa. Vercel tự đặt `VERCEL=1`; không cần thêm thủ công. File `.env` không tự được app đọc: dùng biến môi trường hoặc công cụ nạp env của IDE.

Với Preview, dùng project Supabase Free thứ hai và bucket riêng, chạy migration một lần ở đó. Không gán credentials Production cho Preview. Có thể bỏ PUBLIC_URL ở Preview để link được dựng theo hostname của deployment. Giữ bảo vệ Preview; link Production phải truy cập được khi không đăng nhập Vercel.

## 6. Deploy và kiểm tra

Push code, chọn Deploy/Redeploy sau khi đã điền env. Kiểm tra:

1. `/health` trả `ok` và `/static/style.css` tải thành công.
2. Đăng ký, đăng nhập, tạo thiệp mới.
3. Upload ảnh và nhạc (mỗi tệp ≤15 MiB, tổng mỗi lần lưu ≤60 MiB); lưu nháp rồi mở lại.
4. Mở cửa sổ ẩn danh: không truy cập được thiệp nháp và media của nó.
5. Xuất bản, kiểm tra link thiệp và media bằng cửa sổ ẩn danh; gửi RSVP, xem danh sách khách và tải Excel.
6. Ngừng chia sẻ rồi thử lại link. Signed media URL đã cấp có thể còn dùng được tối đa 5 phút, và file đã tải xuống không thể thu hồi.
7. Đổi mật khẩu, kiểm tra phiên khác bị đăng xuất.

Trình duyệt upload thẳng lên Supabase bằng URL giới hạn quyền. Request lưu thiệp chỉ chứa văn bản và chứng nhận upload, nên không bị giới hạn payload Function khi tải ảnh/nhạc lớn. Link media trong database vẫn là `/c/SLUG/media/FILENAME`; Flask kiểm tra quyền rồi redirect sang URL Storage có hạn, không proxy toàn bộ bytes qua Vercel.

Chỉ khi bản mới chạy ổn mới dừng Docker/Tunnel cũ. Repo không tự push, deploy hoặc thay đổi project trên dashboard.

## Giữ chi phí 0 đồng

- Giữ Vercel ở Hobby và Supabase ở Free; không bật add-on hoặc nâng cấp.
- Supabase Free hiện có 500 MB database, 1 GB storage, 5 GB egress và 5 GB cached egress; project có thể pause khi ít hoạt động khoảng 7 ngày và cần khôi phục qua dashboard.
- Miễn phí có quota; vượt quota có thể gián đoạn. Theo dõi Usage, nén ảnh và dùng nhạc ngắn. Không có cam kết uptime cho phương án này.
- `vercel.app` và HTTPS miễn phí. Tên miền riêng nếu mua/gia hạn sẽ có chi phí riêng.

Tài liệu: [Flask trên Vercel](https://vercel.com/docs/frameworks/backend/flask), [Vercel Hobby](https://vercel.com/docs/plans/hobby), [Supabase Free](https://supabase.com/pricing), [kết nối PostgreSQL](https://supabase.com/docs/guides/database/connecting-to-postgres), [private buckets](https://supabase.com/docs/guides/storage/buckets/fundamentals).
