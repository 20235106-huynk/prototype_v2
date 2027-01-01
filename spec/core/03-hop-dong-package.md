# Core 03. Hợp đồng package

Trạng thái: bản nháp, chưa duyệt.

Hợp đồng là phần công khai duy nhất của core. Package chỉ gọi những gì có ở đây; core chỉ gọi package qua những gì có ở đây.

## 1. Thư mục

```text
core/
  contract/          hợp đồng, phần Python và phần TypeScript
  api/  web/  renderer/
  testing/sample/    package giả
packages/<mã>/
  pyproject.toml     thư viện máy chủ, khai báo entry point
  package.json       thư viện giao diện
  backend/           code máy chủ, migration, prompt, dữ liệu
  frontend/          khối, chỗ cắm, trang riêng
  services/          dịch vụ riêng nếu có, ví dụ model cần GPU
  tests/
deploy/              danh sách package được cài, file khóa chung, Docker
```

Chỉ `deploy/` biết có những package nào. Thêm một môn là thêm thư mục ở `packages/` và một dòng ở `deploy/`.

## 2. Core tìm thấy package

**Máy chủ.** Package khai báo entry point trong nhóm `lecture_core.packages`. Lúc khởi động core đọc nhóm này, nạp từng package riêng rẽ; một package hỏng không kéo theo package khác.

**Web và renderer.** Trình duyệt không tự tìm package được. Bước build đọc danh sách ở `deploy/`, sinh một file import rồi đóng gói cùng core. File này không được commit vào `core/`.

Lúc khởi động core so danh sách của hai bên. Mã hoặc phiên bản lệch nhau thì tắt package đó và báo lý do.

## 3. Bản khai

| Trường | Ý nghĩa |
|---|---|
| `id` | Mã, chữ thường và gạch dưới. Là tiền tố của khối, việc chạy, schema, biến môi trường |
| `name` | Tên hiện cho giáo viên |
| `version` | Phiên bản package |
| `contract_version` | Phiên bản hợp đồng đã viết theo. Khác core thì package bị tắt |
| `lesson_types` | Các loại tiết, mỗi loại có khung hoạt động và tỷ lệ thời gian |
| `options` | Tùy chọn hiện ở màn hình Tài liệu: chọn một, bật tắt, số |
| `blocks` | Khối trung tính được dùng và khối riêng |
| `languages` | Ngôn ngữ nội dung và ngôn ngữ giải thích mặc định |
| `settings` | Biến cấu hình cần có, biến nào bắt buộc |
| `runs` | Việc chạy thêm, kèm giá và hạn mức miễn phí |

Bản khai là dữ liệu: loại tiết và tùy chọn do core tự vẽ, package không viết giao diện cho chúng.

## 4. Chen vào quy trình

Mỗi bước có hai kiểu chen:
- **Thêm vào:** core vẫn làm bước đó, package góp chữ cho prompt và kiểm tra kết quả.
- **Làm thay:** package tự làm cả bước, trả kết quả đúng mẫu của core. Không khai báo thì core dùng cách làm chung.

| Bước | Thêm vào | Làm thay | Package lỗi thì |
|---|---|---|---|
| Xem tài liệu | `inspect`: trả phần còn thiếu, dữ liệu rút ra | – | Bỏ qua, cảnh báo |
| Dàn ý | `outline_brief`, `check_outline` | `make_outline` | Thêm vào: bỏ qua, cảnh báo. Làm thay: lần chạy lỗi, hoàn tiền |
| Soạn một phần | `compose_brief`, `check_slides` | `compose_section` | Như trên |
| Xem lại cả bài | `check_deck` | – | Bỏ qua, cảnh báo |
| Soạn lại một slide | Dùng lại `compose_brief`, `check_slides` | `rewrite_slide` | Như dàn ý |
| Lời đọc | `narration_brief`, `check_narration` | `make_scene` | Như dàn ý |

Quy tắc:
1. Các hàm là bất đồng bộ và có giờ hạn. Hết giờ hoặc bị hủy thì core ngắt.
2. Hàm nhận bản chép dữ liệu, không nhận đối tượng của cơ sở dữ liệu.
3. Hàm kiểm tra chỉ trả danh sách chỗ cần xem, không tự sửa. Mỗi chỗ ghi slide, khối và lời nhắc.
4. Kết quả làm thay vẫn qua đủ bước kiểm tra của core: đúng mẫu, có nguồn, vừa slide. Không đạt thì core yêu cầu làm lại một lần, rồi báo lỗi.

### Công cụ core đưa cho package
Mỗi hàm nhận một `ctx`:

| Công cụ | Dùng để |
|---|---|
| `ctx.lesson` | Thông tin bài, loại tiết, tùy chọn |
| `ctx.material` | Mục, trang, ảnh trang, hình; cắt thêm một vùng; đánh dấu một vùng chữ đọc thêm thành nguồn trích dẫn |
| `ctx.ai` | Gọi model chữ và model xem ảnh, trả kết quả theo mẫu; core đo chi phí và thử lại |
| `ctx.files` | Lưu và đọc file của package |
| `ctx.db` | Phiên làm việc với bảng của package |
| `ctx.progress` | Báo tiến độ; ném lỗi khi lần chạy đã bị hủy |
| `ctx.settings` | Cấu hình của package |

Package gọi dịch vụ ngoài của riêng nó bằng thư viện riêng. Nó phải báo lỗi tạm thời bằng `TemporaryError` để core biết mà thử lại.

## 5. Khối slide

Một khối gồm phần máy chủ và phần web, cùng tên `<mã>.<khối>`.

| Phần máy chủ | Bắt buộc | Dùng để |
|---|---|---|
| `Model` | Có | Kiểu dữ liệu, kiểm tra hợp lệ |
| `version`, `upgrade` | Có | Chuyển dữ liệu cũ lên bản mới |
| `text` | Có | Bản chữ: đối chiếu nguồn, viết lời đọc, hiện khi thiếu package |
| `steps` | Không | Danh sách bước hiện, bước nào là đáp án. Không khai thì khối hiện một lần |
| `example` | Có | Mẫu cho AI |

| Phần web | Bắt buộc | Dùng để |
|---|---|---|
| `Canvas` | Có | Vẽ khối ở một bước cho trước |
| `Editor` | Không | Ô sửa ở cột phải |
| `create` | Có | Khối mới khi giáo viên bấm Thêm |

### Vẽ một lần, dùng ba nơi
`Canvas` vẽ bằng các thành phần của hợp đồng: `Text`, `Picture`, `Shape`, `Line`, `Sound`, `Step`. Cùng một bản vẽ được dùng cho:
- **Màn hình và trình chiếu:** trình duyệt vẽ trực tiếp.
- **Video:** renderer vẽ từng khung hình.
- **PowerPoint:** renderer mở slide bằng Chromium, đo vị trí từng thành phần rồi core ghi thành hộp chữ, hình, đường nối, âm thanh và lần bấm.

Nhờ vậy package không phải viết phần xuất PowerPoint. Thứ gì vẽ ngoài các thành phần trên thì được chụp thành ảnh trong file PowerPoint.

Cách đo này chưa thử. Cần làm thử trước khi viết code khối đầu tiên; điều kiện đạt ở mục 11. Không đạt thì mỗi khối có thêm hàm `export` mô tả bằng bộ hình cơ bản.

## 6. Giọng đọc

Package đăng ký một hoặc nhiều nguồn giọng. Mỗi nguồn khai báo: các giọng, ngôn ngữ, giới tính, có chỉnh được tốc độ không.

`speak(đoạn) → âm thanh`, với mỗi đoạn gồm chữ, giọng và tốc độ. Core lo phần còn lại: gom đoạn, lưu theo câu, đưa về cùng tần số và độ to, ghép, làm phụ đề.

Package có thể đưa hàm `split_sentence` để chia một câu thành đoạn theo ngôn ngữ. Không có thì cả câu là một đoạn.

## 7. Việc chạy thêm

| Loại | Ghi vào bài | Giới hạn |
|---|---|---|
| `lesson` | Có, trả về đề nghị thay đổi | Theo quy tắc một lần chạy trên mỗi bài |
| `supply` | Không, chỉ xử lý học liệu | Khóa nút soạn trong lúc chạy |

Tên là `<mã>.<việc>`. Core lo hàng đợi, tiến độ, hủy, trừ và hoàn credit, thu hồi khi treo. Package chỉ viết hàm làm việc.

## 8. API, trang và chỗ cắm

- **API:** package đưa một router, core gắn vào `/api/v1/packages/<mã>/`. Mọi đường dẫn đều cần đăng nhập. Đường dẫn nhận mã bài phải lấy bài qua `require_lesson` của hợp đồng; hàm này kiểm tra quyền.
- **Trang riêng:** ở `/p/<mã>/...`, nằm trong khung chung của core.
- **Chỗ cắm:** danh sách đóng dưới đây. Thêm chỗ mới là sửa hợp đồng.

| Chỗ cắm | Nằm ở |
|---|---|
| `material.supplies` | Dưới phần tài liệu: xin và soát học liệu bổ sung |
| `outline.section` | Trong mỗi phần của dàn ý |
| `slide.tools` | Menu Thêm ở màn hình Slide |
| `slide.review` | Bảng rà soát cả bài |
| `narration.panel` | Cột phải màn hình Lời đọc |

Mỗi chỗ cắm nhận dữ liệu chỉ đọc và các hàm gửi yêu cầu thay đổi. Nó được bọc riêng nên lỗi không lan ra ngoài. Giao diện dùng thành phần và màu có sẵn trong hợp đồng.

## 9. Dữ liệu riêng

- Bảng nằm trong schema `pkg_<mã>`.
- Mỗi package có chuỗi migration riêng với bảng phiên bản riêng, chạy sau migration của core.
- Bảng của package chỉ tham chiếu được hai khóa của core: mã bài và mã tài liệu, qua hàm `lesson_ref()` và `material_ref()`. Xóa bài thì dữ liệu kèm theo bị xóa.
- Nhân bản bài thì core gọi `copy_lesson(bài cũ, bài mới)` trong cùng giao dịch.
- Gỡ package không xóa schema. Xóa dữ liệu là lệnh riêng do quản trị viên chạy.

## 10. Phiên bản

- `contract_version` là một số nguyên. Thêm phần không bắt buộc thì giữ số; đổi hoặc bỏ phần đang có thì tăng số và sửa mọi package trong cùng PR.
- Dữ liệu khối ghi kèm phiên bản của khối. Lúc đọc, máy chủ nâng lên bản mới; chỉ ghi lại khi giáo viên lưu.
- Nâng cấp lỗi thì khối hiện bản chữ và dữ liệu gốc được giữ.
- Core và các package phát hành cùng nhau trong một repo. Không hỗ trợ nhiều phiên bản hợp đồng cùng lúc.

## 11. Kiểm tra

**Package giả** ở `core/testing/sample/` không thuộc môn nào và dùng hết mọi chỗ cắm: loại tiết, tùy chọn, hàm thêm vào và làm thay, khối nhiều bước có âm thanh, giọng thứ hai trong một câu, hai loại việc chạy, API, trang riêng, năm chỗ cắm, bảng riêng.

**Bộ test hợp đồng** chạy cho mọi package:
1. Bản khai hợp lệ, tên có đúng tiền tố.
2. Mẫu của mỗi khối hợp lệ, có bản chữ, vẽ được ở mọi bước, xuất được PowerPoint.
3. Dữ liệu mẫu của mọi phiên bản khối cũ nâng lên được.
4. Hàm ném lỗi hoặc quá giờ thì core xử lý đúng bảng ở mục 4.
5. Package chỉ import hợp đồng.

**Cần thử trước khi viết code:**

| Việc thử | Đạt khi |
|---|---|
| Đo slide bằng Chromium rồi ghi PowerPoint | Mở bằng PowerPoint thật không báo lỗi; chữ sửa được, không tràn khung; âm thanh phát được; bấm đúng số bước |
| Hai file khóa cho core và cho bản triển khai | Cài và build được core khi xóa `packages/` và `deploy/` |
| Sinh kiểu TypeScript từ model Python | Khối có nhiều kiểu con ra đúng kiểu, không có `any` |
