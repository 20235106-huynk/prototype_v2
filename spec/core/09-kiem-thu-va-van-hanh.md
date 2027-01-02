# Core 09. Kiểm thử và vận hành

Trạng thái: bản nháp, chưa duyệt.

## 1. Kiểm thử

| Tầng | Kiểm gì | Chạy khi |
|---|---|---|
| Đơn vị | Hàm thuần: chia mục, tính phí, tính bước, đối chiếu câu trích | Mỗi PR |
| Máy chủ | API và lần chạy với PostgreSQL thật, AI giả | Mỗi PR |
| Hợp đồng | Bộ test ở `03`, mục 11, cho package giả và mọi package | Mỗi PR |
| Web | Lưu, xung đột, hoàn tác, khóa khi AI chạy | Mỗi PR |
| Vẽ và xuất | Ảnh slide mẫu so với ảnh đã duyệt; kiểm cấu trúc file PowerPoint | PR đụng tới phần vẽ |
| Trọn luồng | Trình duyệt đi từ tải tài liệu tới video ngắn, AI giả | Trước khi gộp vào `main` |
| Model thật | Bộ bài mẫu ở `06`, mục 9 | Chạy tay |

Trường hợp bắt buộc có test:
1. Hai yêu cầu mở cùng lúc: một cái chạy, trừ credit một lần.
2. Worker chết giữa chừng: thử lại một lần, rồi hoàn đúng một lần.
3. Worker cũ tỉnh lại, kể cả sau khi nâng cấp: không ghi được gì.
4. Dừng đúng lúc kết thúc: hoặc xong, hoặc dừng; không vừa ghi bài vừa hoàn credit.
5. Gửi lại cùng `request_id`: không trừ thêm.
6. Lưu slide trong lúc AI soạn lại slide khác: cả hai cùng được giữ.
7. Mở bài khi không có package: chỉ đọc, dữ liệu không đổi sau khi lưu tên bài.
8. Người dùng này không đọc được bài, file, kênh tiến độ của người kia.

## 2. CI

| Việc | Nội dung |
|---|---|
| `core` | Xóa `packages/` và `deploy/`, cài từ file khóa của core, kiểm kiểu, build, test với package giả |
| `packages` | Với từng package: cài qua `deploy/`, test riêng và test hợp đồng |
| `boundary` | Luật import, tìm mã package trong `core/`, file sinh ra có khớp không, thư viện của core cùng phiên bản ở hai file khóa |
| `render` | Vẽ và xuất |
| `e2e` | Trọn luồng |

- Các việc chạy song song. Chỉ sửa tài liệu thì bỏ qua test.
- `render` và `e2e` chạy lâu nên không chạy ở mọi lần đẩy code.
- Repo công khai: không đưa khóa bí mật, tài liệu có bản quyền hay dữ liệu của giáo viên vào Git.
- Không build, test nặng hay dựng video trên máy cá nhân. Dùng Actions hoặc Colab.
- Image build bằng Actions, gắn mã commit.

## 3. Triển khai

Một máy chủ chạy Docker Compose:

| Dịch vụ | Việc |
|---|---|
| `caddy` | HTTPS, chuyển `/api` tới `api`, còn lại tới `web` |
| `web` | Next.js |
| `api` | FastAPI |
| `worker` | Chạy `runs`, ghép video; chung image với `api` |
| `renderer` | Đo và chụp slide; chỉ mở trong mạng nội bộ |
| `postgres` | Dữ liệu |

Mức đề xuất: 4 vCPU, 8 GB RAM. Mỗi dịch vụ có trần bộ nhớ. Dịch vụ riêng của package là một dịch vụ nữa do `deploy/` thêm vào.

Chạy một worker. Mỗi nhóm việc có số chỗ riêng để việc dài không chặn việc ngắn: soạn bài 3, đọc tài liệu và giọng 3, video 1. Việc nặng CPU chạy ở tiến trình con có giới hạn bộ nhớ.

**Nâng cấp** có gián đoạn ngắn: worker ngừng nhận việc và chờ tối đa 60 giây, việc còn dở về hàng đợi; tắt `api` và `worker`; sao lưu; chạy migration của core rồi của từng package, mỗi file trong một giao dịch; bật lại.
- Migration của core lỗi thì dừng nâng cấp và chạy lại bản cũ.
- Migration của một package lỗi thì package đó bị tắt, phần còn lại vẫn chạy. Lúc khởi động core so phiên bản bảng của package với code.

## 4. GPU

- OCR và giọng tiếng Việt chạy trên một máy thuê theo giờ ở Vast.ai, như v1. Bật, tắt bằng lệnh; tự trả máy sau 60 phút không có việc.
- App hỏi trạng thái máy mỗi phút. Chưa bật, hoặc không hỏi được, thì nút cần tới nó hiện rõ lý do và không trừ credit. Máy tắt giữa chừng thì việc dừng và hoàn credit.
- Câu đã có giọng vẫn dùng được khi máy tắt.
- Dịch vụ GPU nhận một khóa bí mật và chỉ nói chuyện qua HTTPS. Khóa đó tính từ khóa tài khoản Vast; khóa tài khoản không gửi tới máy thuê.

Với người dùng thật, giáo viên không thể chờ ai đó bật máy. Cách giải quyết (bật theo giờ cố định, tự bật khi có việc, hoặc thuê dịch vụ tính theo lượt) được chốt trước khi mở cho giáo viên ngoài nhóm.

## 5. Cấu hình và khóa bí mật
- Khai một chỗ, có kiểu. Thiếu biến bắt buộc hoặc còn giá trị mẫu thì không khởi động ở môi trường thật, và chỉ ghi tên biến.
- Biến của package mang tiền tố mã của nó.
- Khóa không vào Git, nhật ký hay thông báo lỗi.
- Khóa của nhà cung cấp AI có giới hạn chi tiêu.

## 6. Theo dõi
- Nhật ký có mã yêu cầu và mã lần chạy, không có nội dung bài hay thông tin cá nhân.
- Trang quản trị hiện: lần chạy lỗi, hàng đợi dài nhất chờ bao lâu, tiền AI trong ngày, trạng thái package và GPU.
- Chỉ chủ động báo hai việc: sổ credit lệch và sao lưu hỏng.

## 7. Sao lưu
- PostgreSQL: mỗi ngày, giữ 14 ngày, ở bucket riêng. Chấp nhận mất tối đa một ngày dữ liệu ở bản đầu.
- Kho file: bật giữ phiên bản hoặc chép sang bucket thứ hai mỗi ngày.
- Thử phục hồi một lần trước khi mở cho người dùng, rồi mỗi quý.

## 8. Mức cần đạt

| Việc | Mức |
|---|---|
| Mở màn hình Slide với 30 slide | dưới 2 giây |
| Lưu một slide | dưới 0,5 giây |
| Soạn bài 45 phút | dưới 5 phút |
| Tải PowerPoint 30 slide | dưới 30 giây |
| Video, khi đã có giọng | dưới nửa thời lượng |

Đây là mục tiêu, chưa đo.

## 9. Trước khi viết code

Đã chạy ngày 02/01/2027, kết quả ở `docs/thu-nghiem/README.md`. Còn hai việc phải làm bằng thiết bị thật: mở file PowerPoint bằng PowerPoint, và mở video trên iPhone.

| Việc thử | Đạt khi |
|---|---|
| PowerPoint thật | Như `03`, mục 11, thêm phông Arial thay Arimo và ký hiệu toán |
| Sinh kiểu TypeScript từ Pydantic | Như `03`, mục 11 |
| Hai file khóa | Như `03`, mục 11 |
| Ghép video từ ảnh từng bước | Video 10 phút đúng hình, tiếng không lệch quá 0,1 giây ở cuối, tua được, mở được trên Safari iOS; đo thời gian và bộ nhớ |
| Hàng đợi trong PostgreSQL | Hai worker không nhận trùng việc; giết worker giữa chừng thì việc được thử lại |
