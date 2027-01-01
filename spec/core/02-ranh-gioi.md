# Core 02. Ranh giới giữa core và package

Trạng thái: bản nháp, chưa duyệt.

## 1. Định nghĩa
- **Core** là phần nền, chứa mọi thứ dùng chung. Core không biết tên hay nội dung của môn nào.
- **Package** gói trọn một môn: code máy chủ, giao diện, thư viện riêng, dịch vụ gọi ngoài, logic, prompt, dữ liệu và test.
- **Hợp đồng** là phần công khai duy nhất của core mà package được gọi. Nội dung ở `03-hop-dong-package.md`.

## 2. Xếp một phần vào đâu
Hỏi lần lượt, dừng ở câu đầu tiên trả lời "có":

1. Phần này nhắc tới khái niệm của một môn? → package.
2. Bỏ hết package đi, core vẫn cần nó để đi hết luồng? → core.
3. Từ hai package trở lên đang dùng thật? → core, sau khi viết lại cho hết dấu vết của môn.
4. Còn lại → package. Không đưa vào core vì "sau này chắc sẽ cần".

## 3. Ai giữ gì

| Mảng | Core | Package |
|---|---|---|
| Người dùng | Tài khoản, quyền, credit, hạn mức | Giá cho việc riêng của package |
| Tài liệu | Tải lên, OCR, chia mục, trích dẫn, hình cắt từ trang | Hiểu nội dung theo môn, báo phần còn thiếu |
| Dàn ý | Cấu trúc phần, thời gian, duyệt | Loại tiết, khung hoạt động, mục tiêu theo môn |
| Chạy AI | Gọi model, thử lại, tiến độ, hủy, ghi kết quả, hoàn tiền | Prompt, dữ liệu đưa thêm, bước kiểm tra |
| Slide | Khung, bố cục, màu, khối trung tính, lưu, hoàn tác | Khối của môn: dữ liệu, vẽ, sửa, xuất |
| Lời đọc | Chia cảnh, lưu giọng theo câu, phụ đề, giọng tiếng Việt | Giọng và ngôn ngữ thêm, vai nói, cách đọc của môn |
| Xuất | PowerPoint, PNG, video | Phần của các khối mình thêm |
| Giao diện | Bốn màn hình, khung trang, thành phần dùng chung | Nội dung ở chỗ được mở, trang riêng khi cần |
| Dữ liệu | Bảng chung | Bảng riêng của package |

**Khối trung tính** trong core: tiêu đề, đoạn chữ, danh sách ý, hình, bảng, câu hỏi chọn đáp án, công thức. Công thức nằm ở core vì là cách viết chữ, như bảng hay hình; core không hiểu công thức nói gì.

## 4. Package được làm gì
- Thêm đường dẫn API, việc chạy nền, bảng dữ liệu, khối slide, giọng đọc, chỗ hiện trên bốn màn hình và trang riêng.
- Cài thư viện riêng ở cả máy chủ và web, gọi dịch vụ ngoài bằng khóa cấu hình của mình.
- Gắn việc trước và sau mỗi bước của core. Thay hẳn một bước chỉ được khi hợp đồng mở bước đó.

## 5. Những việc luôn đi qua core

| Việc | Lý do |
|---|---|
| Trừ, hoàn credit | Một chỗ giữ sổ thì không trừ hai lần |
| Tạo, hủy, kết thúc lần chạy | Giữ quy tắc một lần chạy trên mỗi bài |
| Ghi dàn ý, slide, lời đọc | Chống ghi đè, giữ bản trước |
| Kiểm tra quyền với bài và tài liệu | Package không tự quyết ai được xem |
| Đọc và ghi file | Giới hạn dung lượng, dọn file thừa |
| Gọi model AI chung | Đo chi phí, giới hạn, thử lại |

Package không đọc hay ghi thẳng bảng của core. Nó nhận bản chép dữ liệu và gửi yêu cầu thay đổi.

Package là code do nhóm viết, chạy cùng tiến trình với core. Các luật này giữ cho code gọn và đúng, không phải hàng rào bảo mật chống code độc hại.

## 6. Luật import
1. Core không import package. Core tìm package đã cài qua cơ chế đăng ký.
2. Package chỉ import hợp đồng của core và thư viện của chính nó.
3. Package không import package khác.
4. Mã của một môn không xuất hiện trong core: không trong code, prompt, dữ liệu mặc định, kiểu dữ liệu, chữ trên giao diện hay test.

## 7. Thư viện và dịch vụ riêng
- Mỗi package khai báo thư viện của mình trong `pyproject.toml` và `package.json` của nó, không thêm vào core.
- Package và core chạy chung môi trường nên phiên bản thư viện phải hợp nhau; xung đột bị phát hiện lúc khóa phiên bản.
- Thư viện cần GPU, cần phiên bản xung đột hoặc quá nặng thì chạy thành dịch vụ riêng trong thư mục của package, package gọi qua mạng.
- Khóa cấu hình của package mang tiền tố mã package. Thiếu khóa thì tính năng đó tắt và báo rõ, core vẫn chạy.

## 8. Khi package lỗi, đổi phiên bản hoặc bị gỡ

| Tình huống | Kết quả |
|---|---|
| Không nạp được lúc khởi động | Core vẫn chạy, package tắt, quản trị viên thấy lý do |
| Bước thêm vào bị lỗi hoặc quá giờ | Bước bắt buộc thì lần chạy lỗi và hoàn tiền; bước phụ thì bỏ qua kèm cảnh báo |
| Giao diện của package lỗi | Chỉ vùng đó hiện lỗi, phần còn lại của trang dùng được |
| Package nâng phiên bản | Bài cũ vẫn mở được; package tự chuyển dữ liệu khối cũ |
| Package bị gỡ | Bài cũ vẫn xem, trình chiếu và tải được, không soạn bằng AI được |

Để có dòng cuối, mỗi khối của package luôn lưu kèm **bản dự phòng** chỉ gồm khối trung tính. Core dùng bản này khi không có package.

## 9. CI giữ ranh giới

| Kiểm tra | Chặn điều gì |
|---|---|
| Xóa `packages/`, build và chạy test core với package giả | Core lệ thuộc vào package |
| Soát import ở Python và TypeScript | Vi phạm mục 6, luật 1 đến 3 |
| Tìm mã của mọi package trong `core/` | Vi phạm luật 4 ở dạng dễ thấy |
| Chạy bộ test hợp đồng cho từng package | Package khai báo sai hoặc thiếu |
| Gỡ package, mở một bài mẫu đã soạn bằng nó | Bản dự phòng hỏng |

Máy không bắt được hết luật 4. Người duyệt PR trả lời thêm một câu: *thay đổi này trong core có ích cho một môn khác không?*
