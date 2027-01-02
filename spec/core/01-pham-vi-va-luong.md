# Core 01. Phạm vi và luồng của giáo viên

Trạng thái: bản nháp, chưa duyệt. File này là căn cứ về luồng sử dụng, mức phí và trạng thái; file khác nói khác thì theo file này.

## 1. Ai dùng, để làm gì
Người dùng chính là giáo viên, phần lớn ngoài 30 tuổi. Họ cần trước hết một bộ slide để đứng lớp; một phần không nhỏ muốn gửi thêm video cho học sinh tự xem.

Bốn nguyên tắc:
1. **Slide là chính.** Bài nào cũng có slide; video làm thêm từ slide đã duyệt.
2. **Hỏi theo cách giáo viên nghĩ:** lớp, bài, số phút. Không hỏi số slide hay tên model.
3. **Duyệt trước, tốn tiền sau.** Giá ghi ngay trên nút.
4. **Không làm mất công của giáo viên.** Bước nào hỏng thì chỉ hỏng bước đó; lấy lại được bản trước.

## 2. Bài và package
- Mỗi bài thuộc đúng một package, chọn lúc tạo. Core không có môn mặc định. Chỉ có một package được cài thì core chọn sẵn.
- Bài ghi lại mã và phiên bản package đã soạn ra nó.
- Đã có dàn ý hoặc slide thì không đổi package được; muốn đổi thì tạo bài mới từ cùng tài liệu.
- Chưa cài package nào thì core vẫn chạy, nhưng chỗ tạo bài chỉ hiện thông báo chưa có môn.

## 3. Luồng

| Màn hình | Giáo viên làm gì | Mở được khi | Package thêm được gì |
|---|---|---|---|
| **Tài liệu** | Tải tài liệu, chọn khoảng trang, chọn môn, nhập lớp, tên bài, số phút | Luôn mở | Loại tiết, tùy chọn, học liệu bổ sung, điều cần hỏi sau khi đọc tài liệu |
| **Slide** | Duyệt dàn ý, sửa slide, trình chiếu, tải PowerPoint | Đã lưu bài nháp | Mục trong dàn ý, khối slide, ô sửa khối, công cụ, cảnh báo, bảng rà soát cả bài |
| **Lời đọc** | Sửa lời đọc từng cảnh, nghe thử, chọn giọng | Bài có slide | Giọng, cách chia câu và ngôn ngữ, cảnh báo |
| **Video** | Chọn tùy chọn, làm video, tải về, gửi link | Bài có slide | Cảnh báo trước khi làm video |

Package cũng có thể có trang riêng cho việc không gắn với một bài, ví dụ quản lý dữ liệu của môn. Trang đó nằm trong khung chung của core và không thay bốn màn hình trên.

### 3.1. Tài liệu
1. Giáo viên tải PDF, DOCX, PPTX, TXT, MD hoặc nhiều ảnh chụp trang sách (tối đa 30 ảnh, 25 MB).
2. Tài liệu có trang thì chọn khoảng cần dạy, tối đa 30 trang. Core chỉ đọc phần đã chọn.
3. Core đọc chữ, hình và bảng, chia thành mục có mã để trích dẫn. Trang không đọc được phải báo.
4. Package xem kết quả đọc, cùng ảnh từng trang, rồi báo bài còn thiếu gì. Giáo viên bổ sung hoặc bỏ qua; thiếu không chặn việc soạn.
5. Học liệu bổ sung có thể là hình hoặc file âm thanh. Package được chạy nền để xử lý chúng; màn hình hiện tiến độ.

Trong lúc bước 5 đang chạy, nút đề xuất dàn ý và nút soạn bị khóa, bên cạnh có **Bỏ qua file đang xử lý** để đi tiếp ngay. Không có chuyện bấm trước rồi chờ ngầm, nên chưa trừ credit nào. Xử lý lỗi hoặc quá giờ thì nút mở lại, file mang dấu lỗi.

Đã xử lý xong mà giáo viên chưa soát thì vẫn soạn được; phần đó mang dấu cần xem. Khi đang đề xuất dàn ý hoặc soạn slide thì không thêm, sửa hay xóa học liệu của bài.

Bài nháp tự lưu từ lúc tạo. Đóng trang giữa chừng không mất gì.

### 3.2. Dàn ý
AI đề xuất các phần của tiết dạy theo khung của package, nội dung lấy từ tài liệu. Mỗi phần có tên, loại hoạt động, số phút, mục tiêu và nguồn. Giáo viên sửa, thêm, bớt, đổi thứ tự rồi bấm **Duyệt và soạn slide**.

Bỏ chọn **Duyệt dàn ý trước** thì hệ thống hỏi xác nhận phí rồi chạy liền tới slide.

### 3.3. Slide
- Sửa chữ ngay trên slide, tự lưu, hoàn tác được.
- Mỗi ý lấy từ tài liệu đều dẫn về nguồn. Ý không thấy trong nguồn được đánh dấu cần xem; chỉ giáo viên mới tắt được dấu này.
- AI soạn lại cả bộ hoặc một slide; bản trước được giữ và khôi phục được.
- Thiếu hình thì để khung chờ kèm gợi ý. Giáo viên tạo bằng AI hoặc tải hình lên. Khung chờ không hiện khi trình chiếu hay trong video.
- Slide có thể chia thành các **bước hiện**. Mỗi lần bấm khi trình chiếu là một bước; đáp án là bước được đánh dấu riêng, chỉ hiện khi giáo viên bấm.
- Slide chứa được file âm thanh. Trình chiếu có nút phát và tự dừng tiếng khi chuyển slide.
- Trình chiếu có cửa sổ riêng cho giáo viên.
- PowerPoint tải về giữ chữ ở dạng sửa được và có file âm thanh. Các bước hiện thành lần bấm trong PowerPoint; khối nào không làm ổn định được thì tách thành slide đề và slide đáp án.

### 3.4. Lời đọc và video
- Mỗi slide là một cảnh. Cảnh là một dãy gồm câu đọc, đoạn âm thanh có sẵn và khoảng lặng.
- Mỗi phần tử trong dãy gắn với một bước hiện; nhiều phần tử gắn cùng một bước được. Trình chiếu, PowerPoint và video dùng chung các bước này, nên sửa lời đọc không làm lệch hình. Câu dẫn và khoảng lặng chỉ dành cho video thì không thêm lần bấm nào khi trình chiếu.
- Bước hiện do khối tự sinh, giáo viên không phải gán. Sửa slide làm mất một bước thì lời đọc của bước đó dồn về bước liền trước và cảnh được đánh dấu cần xem.
- Giọng lưu theo câu: sửa câu nào chỉ đọc lại câu đó. Một câu có thể gồm nhiều đoạn khác ngôn ngữ, người nói và tốc độ.
- Chữ trên phụ đề luôn theo chính tả chuẩn; cách đọc riêng chỉ gửi cho máy đọc.
- Video dựng từ bản chụp lúc bấm nút, nên trong khi chờ vẫn sửa slide được.
- Học sinh xem qua link, không cần tài khoản. Giáo viên tắt link lúc nào cũng được.

## 4. Trạng thái

Bài có ba mốc và không lùi: `draft` → `outline_ready` → `slides_ready`.

Lần chạy AI tách khỏi bài. Một lần chạy có loại, tiến độ, phí và lỗi riêng; lỗi thì nội dung bài giữ nguyên.

Quy tắc:
1. Mỗi bài chỉ có một lần chạy ghi vào bài tại một thời điểm. Việc chỉ xử lý học liệu không ghi vào bài nên không bị giới hạn này.
2. Kết quả chỉ thay nội dung cũ khi lần chạy thành công.
3. Phần trước đổi thì phần sau được đánh dấu cũ, không tự chạy lại.
4. Lưu đè bản mới hơn bị từ chối, và chữ giáo viên đang gõ không mất.
5. Lỗi tạm thời được thử lại một lần, không trừ thêm credit.

Các quy tắc này áp dụng cho cả lần chạy do package thêm.

## 5. Chi phí

Mức phí dưới đây lấy từ v1, chủ dự án chốt dùng tạm ngày 02/01/2027. Đo lại khi chọn xong model.

| Việc | Credit |
|---|---|
| Đọc tài liệu, sửa, trình chiếu, tải PowerPoint | 0 |
| Xử lý học liệu bằng AI của package, đề xuất dàn ý, viết lời đọc, nghe thử | 0 trong hạn mức ngày, sau đó 1 mỗi lần |
| Soạn cả bộ slide | 10 |
| AI soạn lại một slide | 1 |
| Tạo hình AI | 2 mỗi hình |
| Làm video lần đầu | 15 |
| Cập nhật video | 2, cộng 1 mỗi slide phải đọc lại, tối đa 15 |

- Lượt miễn phí mỗi ngày, lấy từ v1: đề xuất dàn ý 15, viết lời đọc 10, nghe thử 30. Đổi được trong cấu hình.
- Lần chạy lỗi do hệ thống thì được hoàn đủ, đúng một lần cho mỗi lần chạy.
- Giáo viên bấm **Dừng**: chưa bắt đầu xử lý thì hoàn đủ, đã bắt đầu thì không hoàn.
- Package khai báo giá cho việc riêng của nó. Core hiện giá, trừ và hoàn.

## 6. Ngoài phạm vi bản đầu
- Nạp chương trình dạy cả năm.
- Kho hình dùng chung giữa các giáo viên.
- Package do người ngoài viết; tạo package bằng AI.
- Giao bài, chấm điểm, thống kê học sinh.
- Dựng phim nhiều lớp, nhạc nền.
- Đưa bản sửa trong PowerPoint trở lại web.
- Chuyển dữ liệu từ v1.

## 7. Xong giai đoạn 1 khi
1. Core build và qua hết test khi không có package môn nào, chỉ có package giả.
2. Với package giả, một người đi hết luồng từ tải tài liệu tới video trên máy chủ thật.
3. Một lần chạy lỗi ở bất kỳ bước nào không làm mất nội dung và hoàn đúng credit.
4. Package giả dùng hết mọi chỗ cắm của hợp đồng, kể cả âm thanh, nhiều giọng, bước hiện, việc chạy nền, bảng riêng và trang riêng.

Giai đoạn 2 xong khi đạt các điều kiện ở `packages/english/01-pham-vi.md`.
