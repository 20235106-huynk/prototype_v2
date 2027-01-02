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

Module Python của package tên là `pkg_<mã>`, tên trong `package.json` là `@pkg/<mã>`; CI dựa vào hai tên này để soát import.

Chỉ `deploy/` biết có những package nào. Thêm một môn là thêm thư mục ở `packages/` và một dòng ở `deploy/`.

## 2. Core tìm thấy package

**Máy chủ.** Package khai báo entry point trong nhóm `lecture_core.packages`. Lúc khởi động core đọc nhóm này, nạp từng package riêng rẽ; một package hỏng không kéo theo package khác.

**Web.** Trình duyệt không tự tìm package được. Bước build nhận danh sách package qua tham số, sinh một file import rồi đóng gói cùng core. Không có tham số thì danh sách rỗng, nên core build được một mình. File sinh ra không được commit vào `core/`. Nó chỉ được đọc trong component chạy ở trình duyệt.

Bước build web ghi danh sách mã và phiên bản ra `generated/packages.json`. Lúc khởi động máy chủ đọc file này và so danh sách của hai bên. Mã hoặc phiên bản lệch nhau thì tắt package đó và báo lý do.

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
- **Làm thay:** package tự làm cả bước, trả kết quả đúng mẫu của core. Không khai báo thì core dùng cách làm chung. Chỉ mở cho hai bước soạn và viết cảnh, vì bản mẫu tiếng Anh cũ cho thấy bài tập và hội thoại cần cách soạn riêng.

| Bước | Thêm vào | Làm thay | Package lỗi thì |
|---|---|---|---|
| Xem tài liệu | `inspect`: trả phần còn thiếu, dữ liệu rút ra, người nói của bài | – | Bỏ qua, cảnh báo |
| Dàn ý | `outline_brief`, `check_outline` | – | Bỏ qua, cảnh báo |
| Soạn một phần | `compose_brief`, `check_slides` | `compose_section`: trả slide và người nói mới nếu có | Thêm vào: bỏ qua, cảnh báo. Làm thay: lần chạy lỗi, hoàn tiền |
| Xem lại cả bài | `check_deck` | – | Bỏ qua, cảnh báo |
| Soạn lại một slide | Dùng lại các hàm của bước soạn, kèm mã slide cần làm | Như trên | Như trên |
| Lời đọc | `narration_brief`, `check_narration` | `make_scene` | Như trên |
| Trước khi làm video | `check_video`: cảnh báo hiện cạnh nút, trước khi trừ credit | – | Bỏ qua |

Quy tắc:
1. Các hàm là bất đồng bộ, có giờ hạn cho mỗi lần gọi và giờ hạn cho cả lần chạy. Hủy là hủy hợp tác: lần gọi `ctx` kế tiếp ném lỗi dừng, và kết quả về muộn bị bỏ. Việc nặng không có `await` phải chạy qua `ctx.run_blocking`.
2. Hàm nhận bản chép dữ liệu, không nhận đối tượng của cơ sở dữ liệu.
3. Hàm kiểm tra chỉ trả danh sách chỗ cần xem, không tự sửa. Mỗi chỗ ghi slide, khối, lời nhắc và mức: chỉ nhắc, hoặc phải duyệt.
4. `check_slides` luôn nhận đủ các slide của phần, kèm mã các slide vừa đổi.
5. Kết quả làm thay vẫn qua đủ bước kiểm tra của core: đúng mẫu, có nguồn, vừa slide. Không đạt thì core gọi lại một lần kèm danh sách lỗi. Vẫn sai mẫu thì lần chạy lỗi; lỗi khác thì giữ kết quả và đánh dấu cần xem.

### Công cụ core đưa cho package
Mỗi hàm nhận một `ctx`:

| Công cụ | Dùng để |
|---|---|
| `ctx.lesson` | Thông tin bài, loại tiết, tùy chọn |
| `ctx.material` | Mục, trang, ảnh trang, hình; cắt thêm một vùng; đăng ký nguồn trích dẫn mới từ ảnh trang hoặc từ học liệu đã xử lý, ví dụ lời của file nghe |
| `ctx.ai` | Gọi model chữ và model xem ảnh, trả kết quả theo mẫu; core đo chi phí và thử lại. Lời gọi nào cũng kèm một câu trả lời mẫu để bản giả dùng |
| `ctx.files` | Lưu và đọc file của package |
| `ctx.db` | Đọc bảng của package; ghi bằng giao dịch ngắn, không mở giao dịch trong lúc chờ AI |
| `ctx.progress` | Báo tiến độ; ném lỗi khi lần chạy đã bị hủy |
| `ctx.settings` | Cấu hình của package |

Hàm của API và của khối cũng nhận `ctx`, gồm `files`, `db`, `settings`, và `material`, `lesson` khi có bài.

Dữ liệu package cần ghi cùng lúc với bài thì trả kèm trong kết quả. Core gọi `save_result` của package trong đúng giao dịch ghi bài; lần chạy lỗi hoặc bị hủy thì không có gì được ghi.

Package gọi dịch vụ ngoài của riêng nó bằng thư viện riêng. Nó phải báo lỗi tạm thời bằng `TemporaryError` để core biết mà thử lại.

## 5. Khối slide

Một khối gồm phần máy chủ và phần web, cùng tên `<mã>.<khối>`.

| Phần máy chủ | Bắt buộc | Dùng để |
|---|---|---|
| `Model` | Có | Kiểu dữ liệu, kiểm tra hợp lệ. File khai bằng kiểu `FileRef`, phần tử của danh sách có `id` cố định |
| `version`, `upgrade` | Có | Nâng dữ liệu và danh sách ý cần kiểm lên đúng một phiên bản; core gọi lần lượt tới bản mới nhất |
| `text` | Có | Bản chữ: đối chiếu nguồn, viết lời đọc, hiện khi thiếu package |
| `steps` | Không | Danh sách bước hiện, bước nào là đáp án. Không khai thì khối hiện một lần |
| `example` | Có | Mẫu cho AI |
| `prepare` | Không | Việc nặng sau khi dữ liệu đổi, ví dụ vẽ hình từ thông số. Chạy nền sau khi AI soạn hoặc giáo viên sửa; trong lúc chờ khối hiện bản cũ |

Kết quả của `prepare` là dữ liệu dẫn xuất: máy chủ giữ riêng theo dấu vết của `data`, không sửa `data`, không tăng phiên bản nội dung của bài. Kết quả về muộn cho dữ liệu đã đổi thì bỏ. Tải PowerPoint và làm video chỉ mở khi `prepare` xong; nếu nó lỗi thì báo khối nào và dùng bản chữ.

Nhờ `FileRef`, core biết khối đang dùng file nào để điền đường dẫn và không dọn nhầm.

| Phần web | Bắt buộc | Dùng để |
|---|---|---|
| `Canvas` | Có | Vẽ khối; phần hiện sau khi bấm bọc trong `Step` kèm mã bước |
| `Editor` | Không | Ô sửa ở cột phải |
| `create` | Có | Khối mới khi giáo viên bấm Thêm |

### Vẽ một lần, dùng ba nơi
`Canvas` vẽ bằng các thành phần của hợp đồng: `Text`, `Picture`, `Shape`, `Line`, `Sound`, `Step`, `Raster`. Cùng một bản vẽ được dùng cho:
- **Màn hình và trình chiếu:** trình duyệt vẽ trực tiếp.
- **Video:** renderer chụp một ảnh cho mỗi bước, rồi ghép theo lời đọc.
- **PowerPoint:** renderer mở slide bằng Chromium, đo vị trí từng thành phần rồi core ghi thành hộp chữ, hình, đường nối, âm thanh và lần bấm.

Nhờ vậy package không phải viết phần xuất PowerPoint.

Xếp chỗ bằng `div` với flex hay grid. Màu và cỡ chữ chọn theo tên trong bộ của core, nên không có chữ dưới 28 px. `Line` nối hai thành phần theo tên và tự bám theo khi chúng dời chỗ.

Luật để đo được:
1. `Step` chỉ cho phần tử hiện thêm; không xóa, không dời phần tử của bước trước. Chỗ của bước sau được giữ sẵn từ đầu.
2. Mỗi chữ nằm trong ô của nó. Đo thấy chữ tràn ô là lỗi, báo ngay lúc soạn.
3. Phần muốn chụp thành ảnh phải bọc bằng `Raster`. Thứ nằm ngoài các thành phần trên không có trong file PowerPoint, và bộ test báo lỗi.
4. Chỉ dùng bộ phông của core.

Đã thử với năm slide, kết quả ở `docs/thu-nghiem/thu-powerpoint.md`: hai bản gần như trùng khi mở bằng LibreOffice. Còn phải mở bằng PowerPoint thật. Không đạt thì mỗi khối có thêm hàm `export` mô tả bằng cùng các thành phần đó.

## 6. Giọng đọc

Package đăng ký một hoặc nhiều nguồn giọng. Mỗi nguồn khai báo: các giọng, ngôn ngữ, giới tính, có chỉnh được tốc độ không.

`speak(đoạn) → âm thanh`, với mỗi đoạn gồm chữ để đọc, giọng và tốc độ. Core lo phần còn lại: gom đoạn, lưu theo câu, đưa về cùng tần số và độ to, ghép, làm phụ đề.

Package có thể đưa hàm `split_sentence` để chia một câu thành đoạn theo ngôn ngữ. Không có thì cả câu là một đoạn.

## 7. Việc chạy thêm

| Loại | Ghi vào bài | Giới hạn |
|---|---|---|
| `lesson` | Có, trả về đề nghị thay đổi | Theo quy tắc một lần chạy trên mỗi bài |
| `supply` | Không, chỉ xử lý học liệu | Khóa nút soạn trong lúc chạy |

Trong lúc AI đang soạn bài thì không chạy thêm việc nào của cùng bài. Tên là `<mã>.<việc>`. Core lo hàng đợi, tiến độ, hủy, trừ và hoàn credit, thu hồi khi treo. Package chỉ viết hàm làm việc.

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
- File package lưu cho một bài thuộc về bài đó; core dọn khi bài bị xóa.
- Nhân bản bài thì core gọi `copy_lesson(bài cũ, bài mới)` trong cùng giao dịch.
- Gỡ package không xóa schema. Xóa dữ liệu là lệnh riêng do quản trị viên chạy.

## 10. Phiên bản

- `contract_version` là một số nguyên. Thêm phần không bắt buộc thì giữ số; đổi hoặc bỏ phần đang có thì tăng số và sửa mọi package trong cùng PR.
- Dữ liệu khối ghi kèm phiên bản của khối. Lúc đọc, máy chủ nâng lên bản mới; chỉ ghi lại khi giáo viên lưu.
- Nâng cấp lỗi thì khối hiện bản chữ và dữ liệu gốc được giữ.
- Core và các package phát hành cùng nhau trong một repo. Không hỗ trợ nhiều phiên bản hợp đồng cùng lúc.

## 11. Kiểm tra

**Package giả** ở `core/testing/sample/` không thuộc môn nào. Nó làm mỗi chỗ cắm một lần ở mức nhỏ nhất: một khối nhiều bước có âm thanh, một giọng thứ hai, một việc chạy mỗi loại, một bảng, một trang trống. Nó không cần đẹp hay có nội dung thật, nhưng phải đi được tới video.

**Bộ test hợp đồng** chạy cho mọi package:
1. Bản khai hợp lệ, tên có đúng tiền tố.
2. Mẫu của mỗi khối hợp lệ, có bản chữ, vẽ được ở mọi bước, xuất được PowerPoint.
3. Dữ liệu mẫu của mọi phiên bản khối cũ nâng lên được.
4. Hàm ném lỗi hoặc quá giờ thì core xử lý đúng bảng ở mục 4.
5. Package chỉ import hợp đồng.

**Cần thử trước khi viết code:**

| Việc thử | Đạt khi |
|---|---|
| Đo slide bằng Chromium rồi ghi PowerPoint (đã thử bằng LibreOffice) | Mở bằng PowerPoint thật không báo lỗi; chữ sửa được, không tràn khung; âm thanh phát được; bấm đúng số bước |
| Hai file khóa cho core và cho bản triển khai | Cài và build được core khi xóa `packages/` và `deploy/`; thư viện của core cùng phiên bản ở cả hai file khóa |
| Sinh kiểu TypeScript từ model Python | Khối có nhiều kiểu con ra đúng kiểu. Ở cấp slide, `data` của khối là `unknown` và được thu hẹp tại khối đó |
