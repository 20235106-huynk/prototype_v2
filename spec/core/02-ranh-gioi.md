# Core 02. Ranh giới giữa core và package

Trạng thái: bản nháp, chưa duyệt.

## 1. Định nghĩa
- **Core** là phần nền, chứa mọi thứ dùng chung. Core không biết tên hay nội dung của môn nào.
- **Package** gói trọn một môn: code máy chủ, giao diện, thư viện riêng, dịch vụ gọi ngoài, logic, prompt, dữ liệu và test.
- **Hợp đồng** là phần công khai duy nhất của core mà package được gọi. Nội dung ở `03-hop-dong-package.md`.

## 2. Xếp một phần vào đâu
Hỏi lần lượt, dừng ở câu đầu tiên trả lời "có":

1. Phần này nhắc tới khái niệm của một môn? → package.
2. Nó là cách trình bày hoặc phương tiện trung tính (chữ, hình, bảng, âm thanh, công thức), hay core cần nó để đi hết luồng? → core, làm khi package đầu tiên cần tới.
   Danh sách trung tính ở câu này là danh sách đóng. Thêm một loại mới phải có quyết định riêng trong `decisions/`.
3. Từ hai package trở lên đang dùng thật? → core, sau khi viết lại cho hết dấu vết của môn.
4. Còn lại → package. Không đưa vào core vì "sau này chắc sẽ cần".

## 3. Ai giữ gì

| Mảng | Core | Package |
|---|---|---|
| Người dùng | Tài khoản, quyền, credit, hạn mức | Giá cho việc riêng của package |
| Tài liệu | Tải lên, OCR, chia mục, trích dẫn; ảnh từng trang, hình cắt sẵn kèm tọa độ, lệnh cắt thêm một vùng | Đọc thêm từ ảnh trang, hiểu nội dung theo môn, chọn vùng cần cắt, báo phần còn thiếu |
| Dàn ý | Cấu trúc phần, thời gian, duyệt | Loại tiết, khung hoạt động, mục tiêu theo môn |
| Chạy AI | Gọi model, thử lại, tiến độ, hủy, ghi kết quả, hoàn tiền | Prompt, dữ liệu đưa thêm, bước kiểm tra |
| Slide | Khung, bố cục, màu, khối trung tính, bước hiện, lưu, hoàn tác | Khối của môn: dữ liệu, vẽ, sửa, xuất |
| Lời đọc | Dòng thời gian của cảnh, lưu giọng theo câu, ghép các đoạn về cùng tần số và độ to, phụ đề, giọng tiếng Việt | Giọng và ngôn ngữ thêm, cách tách câu thành đoạn, vai nói, cách đọc của môn |
| Xuất | PowerPoint, PNG, video | Phần của các khối mình thêm |
| Giao diện | Bốn màn hình, khung trang, thành phần dùng chung | Nội dung ở chỗ được mở, trang riêng khi cần |
| Dữ liệu | Bảng chung | Bảng riêng của package |

**Khối trung tính** trong core: tiêu đề, đoạn chữ, danh sách ý, hình, bảng, âm thanh, câu hỏi chọn đáp án. Công thức cũng thuộc core vì là cách viết trung tính, nhưng bản đầu không làm vì chưa package nào cần.

## 4. Package được làm gì
- Thêm đường dẫn API, việc chạy nền, bảng dữ liệu, khối slide, giọng đọc, chỗ hiện trên bốn màn hình và trang riêng.
- Cài thư viện riêng ở cả máy chủ và web, gọi dịch vụ ngoài bằng khóa cấu hình của mình.
- Gắn việc trước và sau mỗi bước của core. Thay hẳn một bước chỉ được khi hợp đồng mở bước đó; hiện mở hai bước là soạn một phần và viết cảnh.

## 5. Những việc luôn đi qua core

| Việc | Lý do |
|---|---|
| Trừ, hoàn credit | Một chỗ giữ sổ thì không trừ hai lần |
| Tạo, hủy, kết thúc lần chạy | Giữ quy tắc một lần chạy trên mỗi bài |
| Ghi dàn ý, slide, lời đọc | Chống ghi đè, giữ bản trước |
| Kiểm tra quyền với bài và tài liệu | Package không tự quyết ai được xem |
| Đọc và ghi file | Giới hạn dung lượng, dọn file thừa |
| Gọi model AI chung | Đo chi phí, giới hạn, thử lại |

Package không đọc hay ghi thẳng bảng của core. Nó nhận bản chép dữ liệu và gửi yêu cầu thay đổi. Bảng của package nằm trong schema riêng, chung tài khoản cơ sở dữ liệu và chung giao dịch với core khi cần, để xóa hoặc nhân bản bài không để lại dữ liệu lệch. Máy chỉ chặn được việc import bảng của core; câu SQL viết tay thì người duyệt PR phải soát.

Package là code do nhóm viết, chạy cùng tiến trình với core. Các luật này giữ cho code gọn và đúng, không phải hàng rào bảo mật chống code độc hại.

## 6. Luật import
1. Core không import package. Core tìm package đã cài qua cơ chế đăng ký.
2. Package chỉ import hợp đồng của core và thư viện của chính nó.
3. Package không import package khác.
4. Mã và khái niệm của một môn không xuất hiện trong core: không trong code, prompt, dữ liệu mặc định, kiểu dữ liệu, chữ trên giao diện hay test.

## 7. Thư viện và dịch vụ riêng
- Mỗi package khai báo thư viện của mình trong `pyproject.toml` và `package.json` của nó, không thêm vào core.
- Core có file khóa phiên bản của riêng nó, cài được khi không có package. Bản triển khai cài core cùng các package và có file khóa chung; xung đột bị phát hiện ở đây.
- Model AI, thư viện cần GPU hoặc cần phiên bản khác với core thì chạy thành dịch vụ riêng trong thư mục của package, package gọi qua mạng.
- Khóa cấu hình của package mang tiền tố mã package. Thiếu khóa thì tính năng đó tắt và báo rõ, core vẫn chạy.

## 8. Khi package lỗi, đổi phiên bản hoặc bị gỡ

| Tình huống | Kết quả |
|---|---|
| Không nạp được lúc khởi động | Core vẫn chạy, package tắt, quản trị viên thấy lý do |
| Bước thêm vào bị lỗi hoặc quá giờ | Bước bắt buộc thì lần chạy lỗi và hoàn tiền; bước phụ thì bỏ qua kèm cảnh báo |
| Giao diện của package lỗi | Chỉ vùng đó hiện lỗi, phần còn lại của trang dùng được |
| Package nâng phiên bản | Bài cũ vẫn mở được; package tự chuyển dữ liệu khối cũ |
| Package bị tắt hoặc gỡ | Bài cũ mở được ở chế độ chỉ đọc, khối của package hiện dạng chữ; dữ liệu giữ nguyên, cài lại thì như cũ |

Mỗi loại khối phải có hàm trả về **bản chữ** của nó. Máy chủ tạo bản chữ mỗi lần lưu nên không lệch với dữ liệu thật. Core dùng nó để đối chiếu nguồn, viết lời đọc, và để hiện khối khi thiếu package.

## 9. Xuất khối của package

Package không dùng thẳng thư viện PowerPoint. Nó vẽ khối một lần bằng các thành phần của hợp đồng: chữ, hình, khung, đường nối, âm thanh, bước hiện. Core dùng bản vẽ đó cho màn hình, video và PowerPoint. Phần nào không tả được bằng các thành phần này thì package đánh dấu để xuất thành ảnh, nhưng chữ của bài vẫn phải sửa được.

## 10. CI giữ ranh giới

| Kiểm tra | Chặn điều gì |
|---|---|
| Xóa `packages/`, build và chạy test core với package giả | Core lệ thuộc vào package |
| Soát import ở Python và TypeScript | Vi phạm mục 6, luật 1 đến 3 |
| Tìm mã package ở dạng chuỗi, khóa và tên file trong `core/` | Vi phạm luật 4 ở dạng dễ thấy |
| Chạy bộ test hợp đồng cho từng package | Package khai báo sai hoặc thiếu |
| Mở bài mẫu của các phiên bản package cũ | Hỏng khi nâng phiên bản |
| Mở bài mẫu khi không có package | Mất bài khi package tắt |

Máy không bắt được hết luật 4. Người duyệt PR trả lời thêm một câu: *thay đổi này trong core có ích cho một môn khác không?*
