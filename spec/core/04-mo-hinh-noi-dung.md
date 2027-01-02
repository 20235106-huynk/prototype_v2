# Core 04. Mô hình nội dung

Trạng thái: bản nháp, chưa duyệt.

## 1. Toàn cảnh

```text
Tài liệu ── trang, mục, hình
Bài ─┬─ thông tin tiết dạy, package
     ├─ tài liệu chính, học liệu bổ sung
     ├─ dàn ý ── phần
     └─ bộ slide ── slide ─┬─ khối ── bước hiện
                           ├─ ghi chú đứng lớp
                           └─ cảnh ── câu đọc, đoạn âm thanh, khoảng lặng
```

Mọi thứ trên slide đều là khối. Slide không có trường riêng cho ý, công thức, hình hay code như v1, nên khối của core và khối của package đi chung một đường.

## 2. Tài liệu

| Thành phần | Nội dung |
|---|---|
| Trang | Số trang, ảnh trang, chữ, cách đọc (chữ có sẵn hoặc OCR), trang lỗi |
| Mục | Mã cố định trong tài liệu, tiêu đề, chữ, trang |
| Hình | Mã, file, trang, tọa độ trên trang |
| Nguồn thêm | Chữ do package đọc từ ảnh trang (kèm trang, tọa độ) hoặc từ học liệu (kèm mã file, mốc giây). Trích dẫn được như một mục. Ghi rõ giáo viên đã soát chưa |

Một bài có một tài liệu chính và không hoặc nhiều **học liệu bổ sung** (hình, âm thanh). Học liệu ghi rõ ai đưa vào, trạng thái xử lý và kết quả.

## 3. Dàn ý

Mỗi phần có mã cố định, tên, loại hoạt động, số phút, mục tiêu, các mục nguồn, và `data` dành cho package. Loại hoạt động lấy từ bản khai của package. Core hiểu bốn vai: mở đầu, kiến thức, luyện tập, vận dụng.

## 4. Slide

| Trường | Ý nghĩa |
|---|---|
| `id` | Cố định, sắp xếp lại không đổi |
| `rev` | Số bản: lấy theo số phiên bản nội dung của bài lúc slide đổi lần cuối, nên xóa rồi thêm lại không trùng số cũ |
| `section_id` | Thuộc phần nào của dàn ý |
| `title` | Tiêu đề |
| `layout` | Bố cục: cách chia vùng trên slide |
| `blocks` | Danh sách khối, mỗi khối nằm ở một vùng của bố cục |
| `notes` | Ghi chú đứng lớp |
| `scene` | Cảnh cho video, trống tới khi viết lời đọc |
| `trust`, `issues` | Độ tin cậy và các chỗ cần xem, mục 7 |
| `previous` | Bản trước khi AI soạn lại slide |
| `hidden_in_video` | Ẩn khỏi video |

Bố cục của core: mở đầu, một vùng, hai vùng, hình lớn, tóm tắt. Package không thêm bố cục; cần cách sắp đặt riêng thì làm trong khối.

## 5. Khối

Mỗi khối có `id`, `type`, `v` (phiên bản dữ liệu), `zone`, `data`, `text` do máy chủ tạo lúc lưu, và kết quả `prepare` nếu có, cũng do máy chủ giữ.

| Khối của core | Ghi chú |
|---|---|
| `text` | Đoạn chữ, có đậm, nghiêng, màu nhấn |
| `list` | Danh sách ý |
| `image` | Hình hoặc khung chờ kèm gợi ý |
| `table` | Bảng |
| `audio` | File âm thanh, đoạn phát, nhãn |
| `choice` | Câu hỏi chọn đáp án; đáp án là bước hiện riêng |

- Chữ trong mọi khối ghi được ngôn ngữ, để máy đọc đúng giọng và trình duyệt tách từ đúng.
- File luôn được tham chiếu bằng mã. Máy chủ gửi kèm bài một bảng đường dẫn có hạn theo mã; dữ liệu khối không chứa đường dẫn. Danh sách file của khối được lưu cạnh khối, nên gỡ package thì file vẫn không bị dọn.
- Khối lạ hoặc hỏng dữ liệu không làm hỏng slide: hiện bản chữ, giữ nguyên dữ liệu gốc.

## 6. Bước hiện và cảnh

**Bước hiện.** Mỗi khối trả về danh sách bước có mã ổn định và cờ đáp án. Mọi khối hiện trạng thái đầu của nó ngay khi slide mở. Mỗi lần bấm chạy một bước tiếp theo, hết các bước của khối trước rồi tới khối sau. Bản đầu không ghép bước của hai khối vào một lần bấm.

Máy chủ tính bước mỗi lần lưu và trả về cho trình duyệt. Mã bước lấy từ `id` của phần tử trong khối, không lấy từ số thứ tự.

**Cảnh** là một dãy, mỗi phần tử gắn với một bước:

| Loại | Nội dung |
|---|---|
| `say` | Một câu, gồm một hoặc nhiều đoạn: chữ hiện ở phụ đề, chữ để đọc nếu khác, ngôn ngữ, người nói, tốc độ |
| `clip` | Đoạn của một file âm thanh: mã file, từ giây, tới giây, lời nếu có |
| `pause` | Khoảng lặng, số giây, lý do (ngắt, chờ nói theo, chờ trả lời) |

- Cảnh chỉ dùng cho video và nghe thử. Trình chiếu và PowerPoint chỉ dùng bước hiện.
- Hình đổi sang bước nào khi phần tử đầu tiên của bước đó bắt đầu.
- Cảnh lưu kèm danh sách mã bước lúc viết. Bước mất đi thì nhờ danh sách này, phần tử của nó chuyển về bước liền trước, và cảnh được đánh dấu cần xem.
- Video hiện đáp án thì phải có khoảng lặng trước đó. Thiếu thì core tự thêm khoảng lặng mặc định.

**Người nói** khai ở cấp bài: mã, tên, giọng. Người giảng luôn có sẵn. Package thêm người nói khác, ví dụ nhân vật, qua `inspect` hoặc `compose_section`.

## 7. Nguồn và độ tin cậy

Mỗi khối có `claims`: danh sách ý cần kiểm, mỗi ý ghi `id` phần tử, dấu vết của chữ lúc kiểm và căn cứ.

| Căn cứ | Nghĩa |
|---|---|
| `source` | Có trong tài liệu hoặc nguồn thêm, kèm mã nguồn và câu trích |
| `ai` | AI tự viết hoặc tự giải, ví dụ đáp án không có trong sách |
| `teacher` | Giáo viên thêm hoặc đã sửa |

Core đối chiếu câu trích với tài liệu bằng code trước, chỗ không khớp mới hỏi AI. Trạng thái của slide:
- `grounded`: mọi ý `source` đều khớp, không có ý `ai` chưa duyệt.
- `needs_review`: có ý không khớp, có ý `ai` chưa duyệt, hoặc bước kiểm tra bị lỗi.
- `manual`: slide giáo viên tự thêm.

Giáo viên sửa chữ của một ý thì căn cứ của ý đó thành `teacher`, nhưng slide đang `needs_review` vẫn giữ nguyên. Chỉ nút **Tôi đã kiểm tra** mới tắt được. AI soạn lại thì phải duyệt lại.

Chỗ cần xem do package hoặc core báo nằm ở `issues`. Mức "phải duyệt" đưa slide về `needs_review`; mức "chỉ nhắc" thì không. Chỗ cần xem của cả bài được lưu ở bộ slide.

## 8. Cái gì cũ khi cái trước đổi

| Đổi | Thành cũ |
|---|---|
| Thông tin bài, tài liệu, học liệu, tùy chọn | Dàn ý |
| Dàn ý | Bộ slide |
| Chữ nhìn thấy hoặc số bước của slide | Cảnh của slide đó |
| Chữ nhìn thấy, cảnh, giọng, cách đọc, tùy chọn video | Video |

Core tính bằng dấu vết của phần trước, lưu cạnh phần sau. Đổi màu, thứ tự slide hay ghi chú không làm cảnh thành cũ. Nâng phiên bản package không làm gì thành cũ.

## 9. Lưu

- Dàn ý và bộ slide lưu dạng JSON trong bảng bài, kèm số phiên bản nội dung. Dàn ý và từng slide có số bản riêng (`rev`), nên chỉ phần bị sửa hai nơi mới bị từ chối.
- Máy chủ kiểm tra từng khối bằng `Model` của nó trước khi lưu. Khối sai thì từ chối cả lần lưu và chỉ rõ ô sai. Khối thiếu package hoặc nâng cấp lỗi thì không kiểm tra: máy chủ giữ nguyên bản đã lưu, nên các slide khác vẫn sửa được.
- Trường do máy chủ giữ (bản chữ, file, dấu vết, bản trước) bị bỏ qua nếu trình duyệt gửi lên.
- Giáo viên sửa dàn ý hay cảnh đang mang dấu cũ thì dấu đó vẫn còn: sửa một chỗ không có nghĩa là cả phần đã khớp lại.
- Trước khi AI thay cả bộ slide, bộ cũ được giữ lại một bản.

## 10. Khai kiểu một lần

Kiểu dữ liệu khai bằng Pydantic ở máy chủ. Từ đó sinh JSON Schema rồi sinh kiểu TypeScript, cho cả core và từng package. File sinh ra được commit; CI sinh lại và báo lỗi nếu khác. Không sửa tay file sinh ra. Hai cấu hình cần có ghi ở `docs/thu-nghiem/README.md`.

Màu, cỡ chữ và kích thước vùng nằm trong một file dữ liệu (`lecture_contract/slide.json`), cả hai phía cùng đọc. Bản đầu có một bộ màu sáng; mọi màu chữ đạt tương phản 4,5 trên mọi nền.

## 11. Giới hạn

| Mục | Giá trị |
|---|---|
| Khung slide | 1920 × 1080 |
| Số slide mỗi bài | 60 |
| Số khối mỗi slide | 6 |
| Số bước mỗi slide | 20 |
| Học liệu bổ sung mỗi bài | 20 file, mỗi file 25 MB |
| Cỡ chữ nhỏ nhất | 28 px |

Số là mức ban đầu, đặt trong cấu hình.
