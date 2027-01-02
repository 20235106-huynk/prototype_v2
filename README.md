# AI Lecture Studio v2

Giáo viên tải tài liệu lên, duyệt dàn ý, AI soạn slide, giáo viên sửa rồi trình chiếu, tải PowerPoint hoặc xuất video.

Hệ thống có hai phần:

- **Core**: phần nền, chứa mọi thứ dùng chung và không biết tên môn nào.
- **Package**: gói trọn một môn, gồm code máy chủ, giao diện, thư viện riêng, dịch vụ gọi ngoài, logic và dữ liệu.

Bản đầu gồm core và package tiếng Anh, làm core trước.

Đang viết code phần core theo [danh sách thẻ](docs/backlog/core.md). Đọc [kế hoạch](spec/00-ke-hoach.md) trước.

## Chạy trên máy

Cần `uv`, Node 24 và `pnpm`.

```bash
make setup          # cài thư viện của core
make db             # PostgreSQL ở cổng 5433, cần Docker
make dev-api        # http://localhost:8010/api/v1/docs
make dev-worker     # chạy các việc nền
make dev-web        # http://localhost:3010
make dev-renderer   # http://localhost:3100/health, cần web đang chạy
make check          # kiểm tra nhanh trước khi đẩy code
make types          # sau khi đổi kiểu dữ liệu ở máy chủ
make lock           # sau khi đổi thư viện
```

Tạo tài khoản: `cd core/api && uv run lecture-core create-user <email> --name "<tên>"`. Cấp credit: `uv run lecture-core grant-credits <email> 100 --reason "Dùng thử"`. Test máy chủ: `cd core/api && uv run pytest`, dùng cơ sở dữ liệu riêng `lecture_test`. Muốn chạy hai nhóm test cùng lúc thì đặt `TEST_PART` khác nhau cho mỗi nhóm. Trang xem thử các thành phần giao diện: http://localhost:3010/ui.

Renderer dùng Chromium của Playwright, tải một lần: `cd core/renderer && pnpm exec playwright-core install --only-shell chromium`. Ảnh slide mẫu đã duyệt nằm ở `core/renderer/samples`. Đổi cách vẽ thì bật `make dev-web`, chạy `pnpm samples --update` trong `core/renderer`, xem ảnh mới rồi commit.

Bài thử trọn luồng bằng trình duyệt: bật `make db` và `make dev-web` (không bật API, bài thử tự bật bản riêng ở cổng 8010), rồi chạy `pnpm --filter @core/e2e e2e` trong `core`.

File tải lên nằm ở `core/api/.data/files`. Muốn dùng kho S3 thì đặt đủ `LECTURE_S3_ENDPOINT`, `LECTURE_S3_BUCKET`, `LECTURE_S3_ACCESS_KEY` và `LECTURE_S3_SECRET_KEY`.

Chưa đặt `LECTURE_AI_KEY` thì mọi lời gọi AI dùng bản giả, không tốn tiền. Đặt khóa là gọi model thật.

Đọc chữ trong ảnh và giọng đọc chạy trên một máy GPU thuê ở Vast.ai, cần `LECTURE_VAST_KEY`:

```bash
make gpu-up         # thuê máy, bắt đầu tính tiền; khoảng 10 phút thì sẵn sàng
make gpu-status
make gpu-down       # trả máy
```

Chỉ thuê máy dưới 0,45 USD mỗi giờ. Quên tắt thì máy tự trả sau 60 phút không có việc.

Kiểm kiểu và build web chạy trên GitHub Actions.
