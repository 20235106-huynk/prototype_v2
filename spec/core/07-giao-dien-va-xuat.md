# Core 07. Giao diện, PowerPoint và video

Trạng thái: bản nháp, chưa duyệt. Luồng ở `01`, thành phần vẽ ở `03`, mục 5.

## 1. Nguyên tắc giao diện
1. Mỗi màn hình có một nút chính, ghi rõ việc và giá.
2. Nút có chữ, không chỉ có biểu tượng. Chữ giao diện từ 16 px.
3. Không dùng từ kỹ thuật: không có "job", "token", "render".
4. Lỗi nói chuyện gì xảy ra, credit thế nào, làm gì tiếp.
5. Dùng được bằng bàn phím, đủ độ tương phản WCAG AA.
6. Làm cho máy tính, từ 1280 px. Trên điện thoại chỉ bảo đảm trang xem video của học sinh.

## 2. Các trang

| Đường dẫn | Trang |
|---|---|
| `/login` | Đăng nhập |
| `/` | Bài của tôi: danh sách, tìm, tạo, nhân bản, xóa |
| `/lessons/new` | Tạo bài: dán chữ hoặc chọn file, nhập thông tin. Thẻ C3 gộp vào màn hình Tài liệu |
| `/lessons/<id>/material`, `/slides`, `/narration`, `/video` | Bốn màn hình của bài |
| `/lessons/<id>/present` | Trình chiếu, kèm cửa sổ cho giáo viên |
| `/account` | Số dư, lịch sử credit, đổi mật khẩu |
| `/admin` | Tài khoản, cấp credit, lần chạy lỗi, trạng thái package và dịch vụ |
| `/p/<mã>/...` | Trang riêng của package |
| `/s/<mã link>` | Trang xem video, không cần đăng nhập |

## 3. Khung màn hình của bài
- Trên cùng: tên bài, bốn bước, trạng thái lưu, số dư.
- Bước chưa mở được thì hiện lý do khi đưa chuột hoặc bấm vào.
- Lần chạy đang hoạt động hiện thành một thanh chung ở mọi màn hình: việc gì, tới đâu, nút **Dừng**. Tải lại trang không mất.
- Phần đã cũ có nhãn và nút làm lại, không tự chạy.

## 4. Màn hình Slide

Ba cột: danh sách slide, slide đang sửa, cột phải.

- Bấm vào chữ trên slide để sửa. Ô sửa của khối ở cột phải; khối không có `Editor` thì chỉ sửa được chữ ngay trên slide.
- Cột phải còn có nguồn của ý đang chọn, chỗ cần xem và nút **Tôi đã kiểm tra**.
- Trong lúc sửa, trình duyệt tự đo tràn chữ và báo ngay trên slide.
- Khối vẽ lỗi thì chỉ khối đó hiện bản chữ kèm thông báo.

### Lưu
- Tự lưu sau 1 giây ngừng gõ, mỗi lúc một yêu cầu. Chỉ gửi slide đã đổi.
- Mỗi slide có số bản riêng. Hai thẻ trình duyệt sửa hai slide khác nhau thì cả hai đều được lưu. Cùng một slide thì bản sau nhận báo xung đột và được chọn giữ bản nào; chữ đang gõ không mất.
- Mất mạng thì giữ thay đổi trong trình duyệt và thử lại. Đóng trang khi chưa lưu thì hỏi.
- Hoàn tác và làm lại trong phiên đang mở, tối thiểu 50 bước.
- AI đang làm phần nào thì chỉ khóa phần đó (`05`, mục 4).

## 5. Trình chiếu
- Toàn màn hình. Phím mũi tên, phím cách và bút trình chiếu đều chuyển bước.
- Bước đáp án chỉ hiện khi bấm. Lùi lại thì ẩn bước vừa hiện.
- Cửa sổ giáo viên: slide hiện tại, bước kế tiếp, ghi chú, đồng hồ.
- Tải sẵn mọi hình và âm thanh khi mở. Mất mạng giữa giờ vẫn chiếu tiếp được.
- Chuyển slide thì dừng tiếng.

## 6. Vẽ và phông chữ

Một bản vẽ dùng cho màn hình, video và PowerPoint. Renderer là dịch vụ chạy Chromium, mở một trang nội bộ của web nên không phải đóng gói package thêm lần nữa. Nó có hai việc:

| Việc | Vào | Ra |
|---|---|---|
| Đo | Một hoặc nhiều slide | Vị trí từng thành phần và bước làm nó hiện ra, các lỗi vẽ, ảnh của phần `Raster` và nút âm thanh |
| Ảnh slide | Một slide, một bước | PNG |

Mỗi lúc chỉ làm một số ít slide, việc đến sau xếp hàng; việc đo lúc giáo viên đang chờ được ưu tiên hơn video. Mỗi yêu cầu kèm khóa bí mật.

Trang nội bộ `/render` là trang trống, không tự lấy dữ liệu: renderer đưa slide vào, nên ai mở cũng không thấy gì. Hai lần vẽ cùng một slide cho ảnh giống hệt. Lỗi vẽ gồm: tràn chữ, ký hiệu không có phông, chữ nhỏ hơn 28 px, chữ nằm ngoài thành phần vẽ, hình không tải được, bước máy chủ không biết, khối chỉ còn bản chữ.

**Phông chữ.** Máy của giáo viên không có phông lạ, PowerPoint sẽ thay phông và chữ lệch khung. Vì vậy slide vẽ bằng **Arimo**, có bề rộng chữ trùng với Arial, và file PowerPoint ghi phông **Arial**. Ký hiệu không có trong Arimo, ví dụ ∈ ⊂ ⇒, dùng phông phụ STIX Two Math; trong PowerPoint các ký hiệu đó ghi phông Cambria Math; thử thấy lệch hoặc thiếu trên macOS thì xuất thành ảnh. Ký hiệu không phông nào có, kể cả biểu tượng cảm xúc, thì bị báo lúc soạn.

**Cỡ chữ.** Nội dung không vừa vùng thì mọi chữ trong vùng cùng nhỏ lại, tối đa ba nấc và không dưới 28 px. Vẫn không vừa thì báo tràn.

Phông phụ và danh sách ký hiệu phải thử trong PowerPoint thật trước khi chốt.

## 7. PowerPoint

1. Còn khối đang chạy `prepare` thì báo chưa sẵn sàng, web tự thử lại. Xong thì renderer đo mọi slide.
2. Core ghi từng thành phần: chữ thành hộp chữ, hình thành ảnh, khung và đường nối thành hình vẽ, âm thanh thành file nhúng, bước thành lần bấm.
3. Ghi chú đứng lớp vào phần ghi chú của slide.
4. Kiểm tra file trước khi trả: mở lại được, không có hiệu ứng trỏ tới hình không tồn tại, đủ số slide.

- Hộp chữ nhiều dòng rộng đúng bằng bản đo. Hộp một dòng nới thêm 5% và tắt tự xuống dòng, không thì chữ bị ngắt giữa từ. Không tự co chữ và không chèn xuống dòng cứng, để giáo viên sửa chữ bình thường. Lúc đo chừa dự phòng 5% bề rộng; chữ vượt mức này bị coi là tràn.
- Khối không dựng được bước hiện ổn định thì tách thành slide đề và slide đáp án.
- Ẩn khung chờ hình.
- Khối thiếu package hoặc hỏng dữ liệu thì ghi bản chữ.
- Tải xuống miễn phí. File dựng lúc bấm, không lưu lại. Bấm hai lần cùng lúc thì dùng chung một lần dựng.

## 8. Video

Trước khi bấm, màn hình hiện giá, số slide sẽ có trong video và cảnh báo của `check_video`. Còn khối đang chạy `prepare` thì nút chưa mở.

1. Chụp bộ slide và tùy chọn lúc mở lần chạy. Bỏ slide ẩn khỏi video.
2. Tạo giọng cho câu còn thiếu. Giọng xong thì mới biết độ dài, nên code tính mốc thời gian sau bước này.
3. Chụp một ảnh cho mỗi bước của mỗi slide.
4. FFmpeg ghép các ảnh theo mốc thời gian, nối giọng và đoạn âm thanh, gắn phụ đề, ghi mốc từng slide, rồi tải lên kho.

| Tùy chọn | Mặc định |
|---|---|
| Giọng và tốc độ | Giọng đầu tiên, 1.0 |
| Phụ đề | Bật, có nút tắt ở trang xem |
| Độ phân giải | 1080p, 10 hình/giây; hình đứng yên giữa hai bước nên trông như 30 mà ghép nhanh hơn |

- Phụ đề là file riêng, không in vào hình, nên học sinh bật tắt được. Video tải về có phụ đề đi kèm trong file.
- Không dùng Remotion như v1. Hình chỉ đổi khi sang bước mới, nên vẽ lại 30 hình mỗi giây là thừa. Cách mới nhẹ máy hơn và không vướng giấy phép của Remotion, vốn tính phí công ty trên 3 nhân viên.
- Đổi lại, video bản đầu không có chuyển động: bước mới hiện ra ngay, không trượt hay mờ dần.
- Ảnh vẫn do Chromium vẽ từ cùng một bản vẽ, nên không lặp lại lỗi của đường dự phòng ở v1 là trông khác slide.
- Mỗi lúc dựng một video; video khác xếp hàng và hiện vị trí chờ.
- Giữ video mới nhất của bài. Bản cũ xóa khi có bản mới thành công.

## 9. Link cho học sinh
- Trang chỉ có tên bài, video, phụ đề và mục lục. Không có tên giáo viên, ghi chú hay nội dung khác.
- Mã link ngẫu nhiên, đủ dài để không đoán được. Trang yêu cầu máy tìm kiếm không lập chỉ mục.
- Làm video mới thì link cũ chiếu video mới.
- Link hết hạn sau 90 ngày, gia hạn bằng một nút.
- Lúc bật link, giáo viên được nhắc: video có thể chứa tranh và âm thanh của sách, chỉ nên gửi cho lớp của mình.

## 10. Thành phần dùng chung

Nằm trong hợp đồng để core và package trông như nhau: nút, ô nhập, chọn, thẻ, bảng, hộp thoại, thông báo, tiến độ, chọn file, trình phát âm thanh, nhãn cần xem. Màu, cỡ chữ và khoảng cách lấy từ một file dữ liệu chung. Loại nào chưa có thì làm trong thẻ đầu tiên dùng tới nó.
