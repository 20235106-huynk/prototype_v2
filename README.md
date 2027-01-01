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
make dev-api        # http://localhost:8000/api/v1/docs
make dev-web        # http://localhost:3000
make dev-renderer   # http://localhost:3100/health
make check          # kiểm tra nhanh trước khi đẩy code
make lock           # sau khi đổi thư viện
```

Kiểm kiểu và build web chạy trên GitHub Actions.
