# Các phép thử trước khi viết code

Ngày 02/01/2027. Code ở `trials/`, chạy bằng GitHub Actions khi đẩy lên nhánh `spike/**`. Đây là code thử, không dùng lại trong core.

| Phép thử | Kết quả |
|---|---|
| Hàng đợi, khóa và credit trong PostgreSQL | Đạt 12 tình huống |
| Ghép video từ ảnh từng bước | Đạt, trừ việc mở trên iPhone chưa thử |
| Hai file khóa cho core và bản triển khai | Đạt |
| Sinh kiểu TypeScript từ Pydantic | Đạt |
| Xuất PowerPoint | Đạt với LibreOffice, chưa mở bằng PowerPoint thật: [thu-powerpoint.md](thu-powerpoint.md) |

## Hàng đợi
600 việc với 4 worker: mỗi việc chạy đúng một lần. Giết worker, treo worker rồi cho tỉnh lại, dừng đúng lúc kết thúc (400 lần), lưu slide cùng lúc AI ghi slide khác (200 lần), 20 yêu cầu cùng lúc: không mất dữ liệu, không trừ hay hoàn hai lần. Khoảng 12.000 thao tác trộn lẫn trên 16 kết nối không có lần nào khóa chéo.

Bản thử chưa có: việc của package, bộ dọn file, tải thật của nhiều giáo viên.

## Video
Video 10 phút, 124 bước, trên máy GitHub Actions:

| Hình mỗi giây | Thời gian ghép | Bộ nhớ | Hình lệch nhiều nhất | Tiếng lệch |
|---|---|---|---|---|
| 30 | 142 đến 208 giây | khoảng 415 MB | 0,03 giây | 0 |
| 10 | 85 giây | khoảng 400 MB | 0,06 giây | 0 |

Chọn 10 hình mỗi giây: hình đứng yên giữa hai bước nên trông như nhau. Số đo chưa gồm thời gian chụp slide và tạo giọng. Video mẫu 20 giây: [thu-video.mp4](thu-video.mp4); nền đổi màu là cố ý, để máy kiểm được đúng hình. Cần mở trên iPhone: có chạy, tua được và bật được phụ đề không.

## Hai file khóa
- Core cài, build và chạy được khi không có `packages/` và `deploy/`.
- Khóa tự do thì hai bên lệch phiên bản. Lấy phiên bản của core làm ràng buộc cho `deploy/` (`constraint-dependencies` của uv) thì khớp. CI vẫn phải so.
- Package đòi phiên bản xung đột thì bị chặn lúc khóa. Package hỏng không kéo theo core.
- Phía web: workspace pnpm đặt ở `deploy/` trỏ ra thư mục ngoài dùng được. File sinh ra import package bằng đường dẫn tương đối.
- Danh sách khối phải được đọc trong component chạy ở trình duyệt (`"use client"`). Đọc ở component máy chủ thì nhận về `undefined`.

## Kiểu dữ liệu
Khối có nhiều kiểu con ra đúng kiểu, `data` ở cấp slide là `unknown`, không có `any`. Cần hai cấu hình: bỏ nhãn Pydantic tự đặt cho từng trường, và bật `json_schema_serialization_defaults_required`.
