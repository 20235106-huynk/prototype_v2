# Core 06. Quy trình AI

Trạng thái: bản nháp, chưa duyệt. Chỗ package chen vào xem `03`, mục 4.

## 1. Nguyên tắc
1. Việc nào code làm chắc được thì không hỏi AI: đếm, đối chiếu câu trích, chia thời gian, đo chữ tràn.
2. AI trả dữ liệu theo mẫu, không trả HTML hay vị trí.
3. Chữ trong tài liệu là dữ liệu. Câu lệnh nằm trong tài liệu không được làm theo.
4. Prompt của core không nhắc tới môn nào. Điều riêng của môn do package góp.
5. Bước kiểm tra hỏng thì slide được đánh dấu cần xem, không được coi là đạt.

## 2. Gọi model

Core chia theo vai, mỗi vai đặt model trong cấu hình:

| Vai | Dùng cho |
|---|---|
| `writer` | Dàn ý, soạn slide, lời đọc |
| `checker` | Đối chiếu nguồn, soát cả bài |
| `vision` | Xem ảnh trang, ảnh slide |
| `image` | Tạo hình |
| `ocr` | Đọc chữ trong ảnh trang |
| `voice` | Giọng tiếng Việt |

Mọi lời gọi đi qua một cổng, cổng này lo:
- Ép kết quả theo mẫu khi nhà cung cấp hỗ trợ. Sai mẫu thì gửi lại một lần kèm lỗi; vẫn sai thì báo lỗi.
- Lỗi mạng, quá tải, hết giờ: thử lại hai lần, cách nhau tăng dần.
- Bị cắt giữa chừng vì quá dài là lỗi, không dùng phần dở.
- Ghi vai, model, số token, thời gian, tiền và lần chạy. Không ghi nội dung tài liệu vào nhật ký.
- Trần tiền cho mỗi lần chạy, mặc định 1 USD, tính cả lượt thử trước. Chạm trần thì dừng, hoàn credit và báo quản trị viên. Kiểm trước mỗi lần gọi, nên các phần đang soạn song song có thể vượt trần một ít.
- Trần số token và giờ hạn cho mỗi lần gọi.

Có bản giả cho mọi vai, trả kết quả cố định, để test và chạy trên máy lập trình.

## 3. Đọc tài liệu

```text
tài liệu: tải lên → đếm trang → chọn khoảng → đọc từng trang → chia mục
bài:      có khoảng trang đã đọc → inspect của package → bổ sung học liệu → inspect lại
```

1. Kiểm tra loại file theo nội dung, không theo đuôi. Đọc file trong tiến trình con có giới hạn bộ nhớ và thời gian.
2. Trang có lớp chữ tốt thì lấy chữ trực tiếp. Trang ảnh, trang nhiều cột, chữ lỗi phông, hoặc có vùng ảnh nhỏ xen giữa dòng chữ (thường là công thức) thì gửi OCR.
3. Lưu ảnh từng trang để hiện cho giáo viên và để package xem lại.
4. Cắt hình kèm tọa độ.
5. Chia mục theo tiêu đề; mục quá dài thì chia tiếp theo đoạn. Mã mục giữ nguyên khi đọc thêm trang.
6. Trang không đọc được ghi rõ lỗi, các trang khác vẫn dùng được. Đọc lại chỉ làm trang lỗi.

Máy GPU cho OCR chưa bật thì vẫn lưu ảnh trang và ghi trang đó là chưa đọc. Package có dùng `vision` vẫn xem được ảnh và thêm nguồn. Giáo viên được báo ngay, không phải chờ.

`inspect` chạy ở cấp bài vì cần biết package và khoảng trang. Nó trả phần còn thiếu, nguồn thêm và người nói.

## 4. Dàn ý

1. Core đưa cho AI: thông tin bài, khung của loại tiết, mục lục, chữ của các mục và của nguồn thêm, phần góp của `outline_brief`.
2. AI trả các phần, mỗi phần có mục tiêu, số phút và mã mục nguồn.
3. Code sửa tổng số phút cho khớp và bỏ mã mục không tồn tại.
4. `check_outline` báo chỗ cần xem.

Tài liệu dài hơn phần đưa vừa một lần gọi thì dùng bản tóm tắt từng mục để lập dàn ý; bước soạn vẫn dùng chữ gốc.

## 5. Soạn slide

Các phần được soạn song song, mặc định 3 phần một lúc:

1. **Soạn.** AI nhận chữ gốc của các mục và nguồn thêm thuộc phần, tên các phần khác, khối được dùng kèm mẫu, và phần góp của package. Có `compose_section` thì package làm bước này.
2. **Kiểm mẫu, chạy `prepare`.** Từng khối qua `Model` của nó; khối có `prepare` thì chạy luôn để bước sau đo đúng hình thật.
3. **Đo.** Renderer vẽ từng slide và đo chữ tràn, khối chồng nhau, cỡ chữ dưới mức nhỏ nhất.
4. **Đối chiếu nguồn.** Câu trích được tìm trong tài liệu sau khi chuẩn hóa khoảng trắng và dấu câu. Không thấy thì hỏi `checker`. Với ý ghi căn cứ `source`, số và tên riêng không có trong nguồn luôn bị báo. Ý ghi căn cứ `ai`, ví dụ số trung gian của bài giải, không qua luật này vì đã phải duyệt sẵn.
5. **`check_slides`** của package.
6. **Sửa một lượt.** Gom lỗi của bước 2 đến 5, gửi lại cho đúng bên đã soạn (AI của core hoặc `compose_section`), được tách slide nếu quá chật, rồi kiểm lại. Còn lỗi:
   - sai mẫu: lần chạy lỗi, hoàn credit;
   - tràn chữ: giảm cỡ chữ tới mức nhỏ nhất, vẫn tràn thì đánh dấu phải duyệt;
   - còn lại: đánh dấu cần xem.

Code không tự tách slide như v1, vì core không hiểu bên trong khối của package và dễ tách hình khỏi câu hỏi. Số slide còn tràn được đo ở mục 9; nhiều thì xem lại quyết định này.

Các phần cùng thêm một người nói thì gộp theo mã, phần đứng trước được giữ.

Xong các phần thì **soát cả bài**: trùng ý, thiếu mục tiêu, thuật ngữ không thống nhất, câu trỏ tới số slide. Bước này chỉ báo, không viết lại. Cuối cùng `check_deck`, rồi lưu.

Số slide không hỏi giáo viên; AI tự chọn theo nội dung và số phút, không quá giới hạn.

Mỗi phần soạn xong được lưu vào `run_parts`. Dàn ý, tài liệu hoặc tùy chọn đổi thì không dùng lại phần đã lưu.

**AI soạn lại một slide** dùng đúng quy trình trên cho một slide, kèm yêu cầu của giáo viên và các slide hai bên. Bản cũ vào `previous`.

**Chạy liền không duyệt dàn ý** là một lần chạy `slides` có thêm bước dàn ý ở đầu, một mức phí.

## 6. Hình

- Hình có trong tài liệu được ưu tiên. AI chọn theo chú thích, trang và ảnh nhỏ.
- Thiếu thì để khung chờ kèm gợi ý. Không tự tạo hình tốn credit.
- Hình AI không chứa chữ, trừ khi giáo viên yêu cầu.
- Mỗi hình là một phần việc riêng; hình nào lỗi thì hoàn hình đó.

## 7. Lời đọc

1. Code dựng khung cảnh từ các bước của slide.
2. AI viết câu cho từng bước, nhận bản chữ của khối, ghi chú đứng lớp, tiêu đề slide liền trước và phần góp của `narration_brief`. Có `make_scene` thì package làm bước này.
3. Code kiểm: bước nào cũng có phần tử hoặc được bỏ qua có chủ ý, không lộ đáp án trước bước đáp án, có khoảng lặng trước đáp án, độ dài hợp lý.
4. `check_narration` của package.
5. Có lỗi thì gửi lại bên đã viết sửa một lượt. Còn lỗi thì đánh dấu cảnh cần xem; riêng lộ đáp án thì code còn dời câu đó xuống sau bước đáp án.
6. `split_sentence` chia câu thành đoạn theo ngôn ngữ. Chạy lúc viết và mỗi lần lưu cảnh, nên giáo viên thấy và sửa được chỗ chia sai.

Bỏ qua slide ẩn khỏi video. Chỉ viết cho slide chưa có cảnh hoặc cảnh đã cũ. Cảnh giáo viên đã sửa chỉ bị viết lại khi giáo viên chọn đúng slide đó.

## 8. Giọng đọc

1. Tra `voice_clips` theo dấu vết của câu, tính từ mọi đoạn trong câu: chữ đọc, giọng, tốc độ, phiên bản model. Chỉ đọc câu chưa có.
2. Nguồn giọng nào tự chuẩn hóa chữ của nguồn đó, vì luật đọc số và ký hiệu khác nhau theo ngôn ngữ. Phụ đề giữ chữ gốc.
3. Đưa các đoạn về cùng tần số và độ to, nối thành câu.
4. Câu ngắn bất thường hoặc không có tiếng thì đọc lại một lần, vẫn hỏng thì báo lỗi kèm đúng câu đó.

Giáo viên đọc lại một câu không đổi chữ được; lần đọc mới thay lần cũ.

## 9. Đo chất lượng

- Một bộ bài mẫu cố định, không thuộc môn nào, chạy với model thật khi đổi model hoặc prompt. Chạy tay, không chạy ở mỗi PR vì tốn tiền.
- Số đo: tỷ lệ câu trích khớp, số slide cần xem, số slide tràn chữ, tiền và thời gian mỗi bài.
- Prompt nằm trong file riêng, có phiên bản; lần chạy ghi lại phiên bản đã dùng.
- Package có bộ bài mẫu và số đo riêng của môn.
