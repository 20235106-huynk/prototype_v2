# Kế hoạch viết bộ spec

Trạng thái: bản nháp ngày 01/01/2027, chờ chủ dự án duyệt.

## 1. Đã chốt

1. Core là phần nền: chứa mọi thứ dùng chung, không biết tên môn nào.
2. Package gói trọn một môn: code máy chủ, giao diện, thư viện gọi ngoài, logic xử lý và dữ liệu.
3. Repo mới, không phát triển tiếp trong repo v1.
4. Bản đầu hoàn thiện core và package tiếng Anh.

## 2. Bài học từ v1

| Chuyện đã xảy ra | Spec v2 phải trả lời |
|---|---|
| Cổng cho môn được thêm sau khi core đã viết xong, nên khoảng 8.500 trên 62.600 dòng theo môn nằm lại trong core | Hợp đồng viết trước core |
| Khối `timeline_strip` nằm rải ở 10 file của core | Thêm một khối chỉ động vào một package |
| Package import thẳng kiểu slide và hàm dàn chữ của core | Cái gì là công khai, cái gì là ruột của core |
| 7 gói viết cứng chạy song song với 2 gói cắm vào | Chỉ một cách khai báo môn |
| Kiểu slide khai hai lần, ở Python và TypeScript | Khai một lần, sinh ra phía còn lại |
| Spec trộn hiện trạng, mục tiêu và backlog | Spec chỉ mô tả hệ thống; backlog để riêng |

## 3. Cách chia đề xuất

Một câu hỏi để xếp chỗ: **bỏ package này đi thì còn môn nào cần phần đó không?** Còn thì thuộc core, không thì thuộc package.

| Core | Package tiếng Anh |
|---|---|
| Tài khoản, credit, kho file | Cách dạy, loại tiết, tùy chọn cho giáo viên |
| Đọc tài liệu, OCR, chia mục và trích dẫn | Nhận ra từ vựng, ngữ pháp, hội thoại trong tài liệu |
| Khung chạy AI, tiến độ, hủy, hoàn tiền | Prompt và bước kiểm tra riêng của môn |
| Khung slide, khối chung (chữ, ảnh, bảng, âm thanh, câu hỏi) | Khối từ vựng, mẫu câu, hội thoại, luyện âm, bài nghe |
| Khung sửa slide, trình chiếu, PowerPoint, video | Phần vẽ, phần sửa và phần xuất PowerPoint của các khối đó |
| Khung giọng đọc và giọng tiếng Việt | Giọng tiếng Anh, chia vai hội thoại |

Cột phải là giả định để viết nháp; phạm vi thật của package được chốt ở file `packages/english/01`.

Cấu trúc thư mục dự kiến:

```text
core/               api, web, renderer, contract (phần công khai cho package)
packages/english/   manifest, backend, frontend, data, tests, pyproject.toml, package.json
spec/               core/, packages/english/, decisions/
```

### Cách kiểm tra ranh giới
- CI xóa thư mục `packages/` rồi build và chạy test của core. Test dùng một package giả. Không qua thì không gộp.
- CI chặn core import package, package import ruột của core, và package import package khác.
- Thêm hoặc gỡ một package không sửa file nào trong `core/`.

## 4. Các file spec

### Core
| File | Trả lời câu hỏi |
|---|---|
| `core/01-pham-vi-va-luong.md` | Giáo viên đi qua những bước nào, thế nào là xong bản đầu |
| `core/02-ranh-gioi.md` | Cái gì thuộc core, cái gì thuộc package, CI chặn ra sao |
| `core/03-hop-dong-package.md` | Package khai báo gì, cắm vào đâu, thư viện riêng cài thế nào, lỗi thì sao, đổi phiên bản thế nào |
| `core/04-mo-hinh-noi-dung.md` | Bài, slide, khối, trích dẫn được lưu và sinh kiểu ra sao |
| `core/05-du-lieu-va-credit.md` | Bảng dữ liệu, lần chạy AI, trừ và hoàn credit |
| `core/06-quy-trinh-ai.md` | Đọc tài liệu, dàn ý, soạn, kiểm tra, lời đọc |
| `core/07-giao-dien-va-xuat.md` | Khung màn hình, PowerPoint, video |
| `core/08-api.md` | Đường dẫn, sự kiện tiến độ, mã lỗi |
| `core/09-kiem-thu-va-van-hanh.md` | Test, CI, triển khai, GPU |

### Package tiếng Anh
| File | Trả lời câu hỏi |
|---|---|
| `packages/english/01-pham-vi.md` | Cấp học, loại tiết, ngôn ngữ trên slide và lời đọc |
| `packages/english/02-noi-dung-va-khoi.md` | Các khối, dữ liệu, cách vẽ, sửa và xuất |
| `packages/english/03-quy-trinh-va-kiem-tra.md` | Package chen việc gì vào từng bước, kiểm tra lỗi gì |
| `packages/english/04-am-thanh-va-dich-vu-ngoai.md` | Giọng tiếng Anh, nhận dạng file nghe, chi phí, bản quyền |

Quyết định khó đổi ghi ở `decisions/`, mỗi quyết định một file ngắn. Backlog chỉ chia sau khi spec được duyệt và để ngoài thư mục `spec/`.

## 5. Thứ tự viết

| Đợt | Việc | Xong khi |
|---|---|---|
| 1 | `core/01`, `core/02`, `packages/english/01` | Chủ dự án duyệt phạm vi và ranh giới |
| 2 | `core/03`, `core/04`, `packages/english/02`, `packages/english/03` viết cùng nhau | Mọi nhu cầu của tiếng Anh đi qua hợp đồng, core không có ngoại lệ nào |
| 3 | Thử hợp đồng trên giấy với một bài tiếng Anh thật, rồi với Toán | Toán không cần sửa core; nếu cần thì sửa hợp đồng, không thêm ngoại lệ |
| 4 | `core/05` đến `core/09`, `packages/english/04` | Chủ dự án duyệt cả bộ |
| 5 | Chia backlog | Mỗi thẻ trỏ về một mục trong spec |

Toán chỉ dùng để thử hợp đồng, không nằm trong bản đầu.

Trước khi viết đợt 2 cần tra tài liệu chính thức cho ba việc: cách máy chủ tìm package đã cài, cách web nạp giao diện của package khi build, và cách sinh kiểu giữa Python và TypeScript.

Trước khi viết `core/04`, mở thử bằng PowerPoint thật một file có chữ sửa được, âm thanh và bước hiện. Bản mẫu cũ đã xuất được loại file này nhưng mới kiểm bằng LibreOffice.

## 6. Quyết định của chủ dự án

Đã chốt ngày 02/01/2027:
- Package được có API, việc chạy nền, bảng dữ liệu và trang riêng; credit, lần chạy AI và lưu bài luôn qua core.
- Nội dung bài bằng tiếng Anh, giải thích bằng tiếng Việt, giáo viên đổi được.
- Spec được phản biện qua lại giữa Claude và Gemini Neon trước khi trình duyệt. Biên bản ở `docs/phan-bien/`.

Cần chốt trước đợt 2:

| Câu hỏi | Đề xuất |
|---|---|
| Bản đầu làm tiếng Anh cho cấp nào? | Lớp 3, sách *Global Success* tập một |
| Video có tranh và file nghe của sách được gửi bằng link công khai không? | Được, nhưng link có hạn và giáo viên được nhắc về bản quyền |
| Giữ bảng phí của v1? | Giữ tạm; soi ảnh trang và nhận dạng file nghe miễn phí trong hạn mức ngày, quá thì 1 credit |
