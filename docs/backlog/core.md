# Backlog core (giai đoạn 1)

Trạng thái: chủ dự án duyệt ngày 02/01/2027. Spec là căn cứ; thẻ chỉ nói làm phần nào và xong khi nào.

## Cách dùng
- Một thẻ là một nhánh và một PR. Thẻ to quá khoảng 800 dòng code (không tính test và file sinh ra) thì tách PR.
- Chỉ bắt đầu khi các thẻ ở cột **Cần trước** đã gộp.
- Thẻ nào cũng phải: có test cho phần **Xong khi**, CI xanh, chạy được với AI giả, không có chữ nào về môn học trong `core/`.
- Thẻ đụng hợp đồng thì sửa luôn package giả và bộ test hợp đồng trong cùng PR.
- Cột **Lấy từ v1** là chỗ để tham khảo. Chép sang thì bỏ phần theo môn và viết lại cho khớp spec.
- Cỡ: **N** nhỏ, **V** vừa, **L** lớn.

## Các mốc

| Mốc | Xong thì làm được gì |
|---|---|
| A. Nền | Đăng nhập, mở một lần chạy giả, thấy tiến độ, trừ và hoàn credit đúng |
| B. Đường mỏng | Từ một file chữ đi tới video ngắn, với package giả và AI giả. Xấu và thiếu nhiều, nhưng thông |
| C. Slide dùng được | Model thật soạn bài từ PDF; giáo viên sửa, trình chiếu, tải PowerPoint |
| D. Lời đọc và video dùng được | Giọng thật, sửa lời đọc, làm video, gửi link |
| E. Hợp đồng đủ | Mọi chỗ cắm chạy được với package giả |
| F. Lên máy chủ thật | Một người đi hết luồng trên máy chủ thật |

Mốc B đặt sớm vì rủi ro lớn nhất là các phần không ghép được với nhau. Sau mốc B, C, D và E làm song song được.

## Mốc A. Nền

| Thẻ | Việc | Spec | Cần trước | Cỡ |
|---|---|---|---|---|
| **A1** | Khung repo và CI | 02 §6, §10; 03 §1; 09 §2 | – | V |
| **A2** | Bản khai, nạp package, sinh kiểu TypeScript | 03 §2, §3; 04 §10 | A1 | V |
| **A3** | Cơ sở dữ liệu, tài khoản, đăng nhập | 05 §2, §7; 08 §1, §5 | A1 | V |
| **A4** | Lần chạy, worker, credit và hạn mức | 05 §4, §5, §6 | A3 | L |
| **A5** | Kho file | 05 §3 | A3 | V |
| **A6** | Kênh tiến độ và khung web | 07 §1 đến §3, §10; 08 §4 | A2, A4 | V |
| **A7** | Cổng gọi model và bản giả | 06 §2 | A1 | V |
| **A8** | Khung máy GPU | 09 §4; 08 §5 | A4 | N |

**A1. Khung repo và CI**
- Làm: `core/{contract,api,web,renderer,testing}`, `deploy/`, file khóa riêng của core; việc CI `core` và `boundary`; kiểm import hai phía, tìm mã package trong `core/`, so thư viện của core ở hai file khóa; lệnh chạy trên máy lập trình.
- Xong khi: CI xóa `packages/` và `deploy/` mà core vẫn cài, kiểm kiểu, build được; thử thêm một import sai thì CI đỏ.
- Dùng lại: `trials/locks`.

**A2. Bản khai, nạp package, sinh kiểu**
- Làm: bản khai trong hợp đồng; nạp qua entry point, tắt package lỗi kèm lý do; `GET /packages`; sinh và so kiểu TypeScript từ Pydantic và từ OpenAPI; package giả với một loại tiết và một khối rất nhỏ.
- Xong khi: package giả hiện ở `GET /packages`; package hỏng hoặc lệch phiên bản bị tắt mà core vẫn chạy; kiểu sinh ra lệch thì CI đỏ.
- Dùng lại: `trials/types`, `trials/locks`.

**A3. Cơ sở dữ liệu, tài khoản, đăng nhập**
- Làm: kết nối, Alembic, `users`, `sessions`, `login_attempts`; cookie; kiểm `Origin`; mẫu lỗi chung, phân trang `cursor`, `GET /health`; giới hạn tần suất; lệnh tạo tài khoản; trang đăng nhập.
- Xong khi: đăng nhập, đăng xuất, đổi mật khẩu làm mất mọi phiên; sai 10 lần trong 15 phút cho một tài khoản, hoặc 50 lần cho một địa chỉ mạng, thì nhận `429` kèm `Retry-After`.
- Lấy từ v1: `core/security.py`, `domains/auth`, `cli.py`.

**A4. Lần chạy, worker, credit và hạn mức**
- Làm: `runs`, `run_parts`, `credit_entries`, `quota_uses`; mở, nhận, chạy, kết thúc, dừng, thu hồi; thử lại một lần; số chỗ riêng cho từng nhóm việc; tối đa 20 lần mở mỗi phút một người; bảng giá trong cấu hình; việc so sổ hằng ngày; một loại việc giả để test; `lessons` ở mức tối thiểu. Lần chạy gắn với tài liệu để tới thẻ làm phần đọc tài liệu.
- Xong khi: cả 12 tình huống của `trials/queue` thành test thật và đạt, trong đó có năm trường hợp đầu ở 09 §1.
- Dùng lại: `trials/queue`.

**A5. Kho file**
- Làm: `files`, `file_refs`, tải lên, đường dẫn có hạn, kiểm loại file theo nội dung, bộ dọn 7 ngày; bản lưu trên đĩa cho test.
- Xong khi: file quá 25 MB nhận `413`; người này không lấy được file của người kia; file được dùng lại trong 7 ngày thì không bị xóa; hai bài dùng chung một file thì xóa một bài không mất file.
- Lấy từ v1: `core/storage.py`, `core/private_files.py`.

**A6. Kênh tiến độ và khung web**
- Làm: SSE một kết nối nghe cho mỗi tiến trình; khung bốn bước, thanh lần chạy có nút **Dừng**, số dư, hộp xác nhận phí; thành phần dùng chung đặt ở hợp đồng.
- Xong khi: tải lại trang giữa chừng vẫn thấy tiến độ; mất kênh thì web hỏi lại mỗi 3 giây; bấm **Dừng** hiện đúng số credit được hoàn; mở kênh của bài người khác thì nhận `404`.
- Lấy từ v1: `features/job-progress`, `features/cost-confirm`.

**A7. Cổng gọi model và bản giả**
- Làm: các vai, ép mẫu, gửi lại khi sai mẫu, thử lại lỗi tạm thời, trần tiền, nhật ký chi phí; bản giả cho mọi vai.
- Xong khi: test với máy chủ giả cho từng kiểu lỗi: sai mẫu, bị cắt, quá tải, hết giờ, chạm trần tiền.
- Lấy từ v1: `core/llm_json.py`, `core/temporary_errors.py`, phần gọi model của `composer.py`.

**A8. Khung máy GPU**
- Làm: bật, tắt, tự trả máy; hỏi trạng thái mỗi phút; kiểm dịch vụ đã bật trước khi trừ credit. OCR, giọng đọc và trang quản trị dùng chung.
- Xong khi: với máy chủ giả, máy tắt thì nhận `service_off` và không trừ credit; thuê máy thật thì hỏi chủ dự án trước.
- Lấy từ v1: `infra/vast`, `core/vast.py`.

## Mốc B. Đường mỏng

| Thẻ | Việc | Spec | Cần trước | Cỡ |
|---|---|---|---|---|
| **B1** | Mô hình bài, slide, khối và lưu | 04 §3 đến §6, §8, §9, §11; 08 §3; 05 §4 | A2, A4, A5 | L |
| **B2** | Thành phần vẽ và khối chữ, danh sách | 03 §5; 07 §6 | A2 | V |
| **B3** | Renderer: đo và chụp | 07 §6 | B1, B2 | V |
| **B4** | Đường mỏng tới slide | 01 §3; 06 §4, §5 | A6, A7, B1, B2 | V |
| **B5** | Đường mỏng tới video | 04 §6; 07 §8 | B3, B4 | V |

**B1. Mô hình bài, slide, khối và lưu**
- Làm: `lessons` đủ cột, trừ tài liệu và khoảng trang (C1); kiểu slide, khối, dàn ý; bản chữ và bước do máy chủ tính; nâng phiên bản khối; khối lạ giữ nguyên; `PATCH /deck` theo từng slide; khóa phần AI đang làm; các giới hạn ở 04 §11; khung tính dấu cũ; cảnh lưu danh sách mã bước, mất bước thì dồn lời về bước trước và đánh dấu cần xem.
- Xong khi: lưu hai slide từ hai nơi cùng được; cùng một slide thì nơi sau nhận `409` kèm bản mới; sửa slide khác được khi bài có khối của package đã gỡ; lưu không làm mất `rev`, bản chữ, bước; quá giới hạn bị từ chối kèm chỗ sai; bài của người khác trả `404`.

**B2. Thành phần vẽ và khối chữ, danh sách**
- Làm: `Text`, `Picture`, `Shape`, `Line`, `Sound`, `Step`, `Raster`; năm bố cục; màu, cỡ chữ; phông Arimo và STIX Two Math; khối `text`, `list`.
- Xong khi: trang xem thử vẽ được mọi thành phần ở mọi bước; chữ tiếng Việt và ký hiệu toán đủ phông; ký hiệu không phông nào có thì bị báo; không có chữ dưới 28 px.
- Lấy từ v1: `themes.json` và cách chia cỡ chữ của `SlideCanvas.tsx`.

**B3. Renderer: đo và chụp**
- Làm: dịch vụ Chromium mở trang nội bộ của web; trả vị trí, chỗ tràn, ảnh từng bước; hàng chờ có ưu tiên; khóa bí mật; việc CI `render` so ảnh slide mẫu.
- Xong khi: slide tràn chữ bị báo, slide vừa thì không; cùng slide cho ảnh giống nhau; gọi không có khóa thì bị từ chối.
- Dùng lại: `trials/powerpoint`.

**B4. Đường mỏng tới slide**
- Làm: dán chữ hoặc tải TXT; tạo bài với package giả; AI giả trả dàn ý và slide; duyệt dàn ý ở dạng danh sách đơn giản; xem slide.
- Xong khi: test trình duyệt đi từ đăng nhập tới thấy slide; lỗi giữa chừng thì hoàn credit và bài giữ nguyên.

**B5. Đường mỏng tới video**
- Làm: cảnh, người nói, giọng giả; mốc thời gian; ghép ảnh và tiếng; phụ đề; khoảng lặng mặc định trước đáp án; nút làm video và tải về.
- Xong khi: việc CI `e2e` đi từ file TXT tới MP4; hình đổi đúng bước, tiếng lệch dưới 0,1 giây.
- Dùng lại: `trials/video`. Lấy từ v1: `media/wav.py`, `media/captions.py`.

## Mốc C. Slide dùng được

| Thẻ | Việc | Spec | Cần trước | Cỡ |
|---|---|---|---|---|
| **C1** | Đọc PDF, DOCX, PPTX, ảnh và chia mục | 06 §3; 04 §2; 01 §3.1; 05 §8 | B4 | L |
| **C2** | OCR trên máy GPU | 06 §3; 09 §4 | A8, C1 | V |
| **C3** | Màn hình Tài liệu và danh sách bài | 01 §3.1; 07 §2 | C1 | L |
| **C4** | Dàn ý thật và màn hình dàn ý | 06 §4; 01 §3.2 | C1 | V |
| **C5** | Soạn slide thật | 06 §5 | B3, C4, C6 | L |
| **C6** | Khối hình, bảng, âm thanh, chọn đáp án | 04 §5 | B1, B2 | V |
| **C7** | Đối chiếu nguồn và dấu cần xem | 04 §7; 06 §5 | C5, C8 | V |
| **C8** | Màn hình Slide: sửa và tự lưu | 07 §4 | B4, C6 | L |
| **C9** | Thêm, bớt, sắp xếp slide; tải hình; khôi phục | 01 §3.3 | C8 | V |
| **C10** | Trình chiếu và cửa sổ giáo viên | 07 §5 | B4, C6 | V |
| **C11** | Xuất PowerPoint | 07 §7 | B3, C6 | L |
| **C12** | AI soạn lại một slide, tạo hình AI | 06 §5, §6 | C5, C9 | V |

**C1. Đọc tài liệu.** Xong khi: bộ file mẫu (chữ sạch, hai cột, có hình, hỏng, bom nén, quá dài) ra đúng mục, trang, hình hoặc đúng lỗi; đọc thêm trang không đổi mã mục cũ; tối đa 30 ảnh, 30 trang, 25 MB; có kênh tiến độ trước khi có bài; xóa tài liệu còn bài dùng thì nhận `in_use`. Lấy từ v1: `domains/materials/{parser,isolated,office_zip,images,reading}.py`.

**C2. OCR.** Lời gọi và lệnh thuê máy đã có ở A8, đang dùng image của v1; cần sửa model thì chuyển mã nguồn image sang đây. Xong khi: trang ảnh đọc được trên máy GPU; máy tắt thì ảnh trang vẫn lưu và giáo viên thấy lý do; đọc lại chỉ làm trang lỗi. Lấy từ v1: `infra/vast`, `core/vast.py`, `domains/materials/ocr.py`.

**C3. Màn hình Tài liệu.** Xong khi: tải lên, chọn trang bằng ảnh nhỏ, điền thông tin, tùy chọn của package tự hiện; đóng trang rồi mở lại không mất gì; danh sách bài tìm, nhân bản, xóa được; bài đang có lần chạy thì không xóa được. Lấy từ v1: `features/create-lecture`, `features/lecture-history`.

**C4. Dàn ý.** Xong khi: tổng số phút khớp, không có mã mục lạ; giáo viên sửa, thêm, bớt, đổi thứ tự được; đổi thông tin bài thì dàn ý mang dấu cũ; đã chạy tay một lần với model thật và ghi kết quả vào PR. Lấy từ v1: `outline_rules.py`, `features/outline-review`.

**C5. Soạn slide.** Xong khi: các phần chạy song song; kiểm mẫu, đo tràn, sửa một lượt; worker chết giữa chừng thì dùng lại phần đã xong; không slide nào tràn chữ mà thiếu dấu phải duyệt; chạy liền không duyệt dàn ý chỉ trừ một mức phí; đổi dàn ý thì slide mang dấu cũ; đã chạy tay một lần với model thật. Lấy từ v1: các prompt và vòng kiểm của `composer.py`, bỏ phần theo môn.

**C6. Khối còn lại của core.** Xong khi: mỗi khối có mẫu, bản chữ, bước, ô sửa và vẽ đúng ở mọi bước; đáp án là bước riêng; khung chờ hình không hiện khi chiếu.

**C7. Đối chiếu nguồn.** Xong khi: câu trích sai và số không có trong nguồn bị báo, ý `ai` không bị báo hai lần; sửa chữ không tắt dấu cần xem, chỉ nút **Tôi đã kiểm tra** mới tắt; bước kiểm tra hỏng thì slide cần xem. Lấy từ v1: phần đối chiếu của `composer.py`, `GroundingPanel.tsx`.

**C8. Màn hình Slide.** Xong khi: gõ trên slide, tự lưu sau 1 giây, hoàn tác 50 bước; mất mạng, xung đột hai thẻ, AI ghi slide khác: không mất chữ đang gõ; tràn chữ báo ngay. Lấy từ v1: `deck-draft.ts`, `deck-history.ts`.

**C9. Sửa bộ slide.** Xong khi: thêm, xóa, sắp xếp slide; tải hình lên, chọn hình trong tài liệu; khôi phục một slide hoặc cả bộ. Lấy từ v1: `slide_images.py`, `deck-actions.ts`.

**C10. Trình chiếu.** Xong khi: bàn phím và bút trình chiếu chuyển đúng bước; đáp án không lộ sớm; cửa sổ giáo viên đồng bộ; tắt mạng vẫn chiếu tiếp; chuyển slide thì dừng tiếng. Lấy từ v1: `features/presenter`.

**C11. PowerPoint.** Xong khi: file mẫu của mọi khối đạt kiểm cấu trúc và trùng ảnh đã duyệt khi mở bằng LibreOffice; khối không dựng được bước thì tách slide đề và slide đáp án; bấm hai lần chỉ dựng một lần; **một người mở bằng PowerPoint thật và ghi lại kết quả**. Dùng lại: `trials/powerpoint`.

**C12. AI trên từng slide.** Xong khi: soạn lại một slide trong lúc giáo viên sửa slide khác, cả hai được giữ; tạo nhiều hình mà một hình lỗi thì hoàn riêng hình đó; bản cũ khôi phục được. Lấy từ v1: `media/image_gen.py`.

## Mốc D. Lời đọc và video dùng được

| Thẻ | Việc | Spec | Cần trước | Cỡ |
|---|---|---|---|---|
| **D1** | Nguồn giọng, giọng tiếng Việt, lưu theo câu | 06 §8; 03 §6; 09 §4 | A8, B5 | L |
| **D2** | AI viết lời đọc | 06 §7 | B5, C6 | V |
| **D3** | Màn hình Lời đọc | 01 §3.4 | D1, D2 | L |
| **D4** | Làm và cập nhật video | 07 §8; 05 §6 | D1 | V |
| **D5** | Màn hình Video, link và trang học sinh | 07 §8, §9 | D4 | V |

**D1. Giọng đọc.** Xong khi: câu đã có giọng không đọc lại; câu hai người nói, hai ngôn ngữ ghép liền, cùng độ to; giọng lỗi báo đúng câu; máy GPU tắt thì không trừ credit; giọng không dùng 90 ngày thì được dọn. Lấy từ v1: `media/tts.py`, `tts_normalizer.py`, `infra/vast/tts_worker`.

**D2. Viết lời đọc.** Xong khi: bước nào cũng có lời hoặc được bỏ qua có chủ ý; không lộ đáp án; slide ẩn khỏi video bị bỏ qua; cảnh giáo viên đã sửa không bị ghi đè; chữ hoặc số bước của slide đổi thì cảnh mang dấu cũ, đổi màu hay thứ tự thì không. Lấy từ v1: prompt của `narration.py`.

**D3. Màn hình Lời đọc.** Xong khi: sửa câu, người nói, khoảng lặng, đoạn âm thanh; nghe một câu hoặc cả cảnh; đọc lại một câu; sửa cách đọc mà phụ đề giữ nguyên.

**D4. Video.** Xong khi: sửa slide trong lúc dựng không ảnh hưởng video; phí cập nhật đúng với các ví dụ trong test; có mốc từng slide, phụ đề bật tắt được; hiện vị trí chờ; đổi lời, giọng hay slide thì video mang dấu cũ; lỗi thì hoàn đúng một lần. Lấy từ v1: `video_update.py`.

**D5. Màn hình Video và link.** Xong khi: cảnh báo hiện trước khi trừ credit; link tắt hoặc quá 90 ngày thì không xem được, gia hạn được; trang học sinh không lộ tên giáo viên hay ghi chú, và không bị giới hạn tần suất; **mở thử trên iPhone và Android thật**. Lấy từ v1: `routes_share.py`.

## Mốc E. Hợp đồng đủ

| Thẻ | Việc | Spec | Cần trước | Cỡ |
|---|---|---|---|---|
| **E1** | Chen vào các bước AI | 03 §4 | C7, C12, D2, D5 | L |
| **E2** | Việc chạy thêm của package | 03 §7; 05 §4 | C3, C5 | V |
| **E3** | `prepare` | 03 §5 | C5, C11, D4 | V |
| **E4** | API, trang riêng, chỗ cắm | 03 §8 | C3, C7, C9, D3 | V |
| **E5** | Bảng riêng của package | 03 §9; 09 §3 | A5, B1 | V |
| **E6** | Học liệu, `inspect`, nguồn thêm | 01 §3.1; 03 §4; 04 §2 | E2, E4 | V |
| **E7** | Bộ test hợp đồng và chạy khi thiếu package | 03 §11; 02 §8, §10 | E1 đến E6 | V |

**E1. Chen vào các bước AI.** Xong khi: mỗi hàm ở bảng 03 §4, trừ `inspect`, được package giả dùng một lần; hàm ném lỗi, quá giờ hoặc trả sai mẫu thì core làm đúng như bảng.

**E2. Việc chạy thêm.** Xong khi: package giả chạy được một việc `lesson` và một việc `supply`, có giá và hạn mức riêng; mở việc học liệu và việc soạn cùng lúc thì một việc bị từ chối.

**E3. `prepare`.** Xong khi: sửa thông số thì hình vẽ lại ở nền, kết quả về muộn bị bỏ; PowerPoint và video báo chưa sẵn sàng khi còn đang chạy.

**E4. API, trang và chỗ cắm.** Xong khi: năm chỗ cắm đều hiện; chỗ cắm ném lỗi thì phần còn lại của trang vẫn dùng được; API của package không đọc được bài của người khác.

**E5. Bảng riêng.** Xong khi: xóa và nhân bản bài kéo theo dữ liệu của package; migration lỗi thì package bị tắt, core vẫn chạy.

**E6. Học liệu và `inspect`.** Xong khi: thêm file nghe, xử lý nền, soát lời rồi trích dẫn được trên slide; trong lúc xử lý nút soạn bị khóa và **Bỏ qua file đang xử lý** mở lại được; cắt thêm một vùng của trang được; quá 20 file hoặc 25 MB thì bị từ chối.

**E7. Bộ test hợp đồng.** Xong khi: việc CI `packages` cài qua `deploy/` và chạy bộ test cho bất kỳ package nào; mở bài khi không có package thì chỉ đọc và dữ liệu không đổi; một package cố tình khai sai bị bắt ở từng mục.

## Mốc F. Lên máy chủ thật

| Thẻ | Việc | Spec | Cần trước | Cỡ |
|---|---|---|---|---|
| **F1** | Image, Compose, HTTPS, nâng cấp | 09 §3, §5 | B5 | V |
| **F2** | Trang quản trị, trang tài khoản, theo dõi | 07 §2; 09 §6; 05 §8 | A6, A7, A8 | V |
| **F3** | Sao lưu và phục hồi | 09 §7 | F1 | N |
| **F4** | Bộ bài mẫu với model thật | 06 §9 | C7, D2 | V |
| **F5** | Nghiệm thu giai đoạn 1 | 01 §7; 09 §8 | tất cả | V |

**F1. Triển khai.** Xong khi: image build trên GitHub Actions; một lệnh để lên máy chủ; nâng cấp giữa lúc có việc đang chạy không mất việc; cấu hình thiếu hoặc còn giá trị mẫu thì không khởi động; `api` lấy đúng địa chỉ mạng của người dùng sau Caddy, nếu không giới hạn đăng nhập sẽ tính cả trường là một địa chỉ của Caddy; image `api` kèm `generated/packages.json` của đúng bản web; bucket của kho file là riêng tư, và trình duyệt tới được địa chỉ `LECTURE_S3_ENDPOINT`, vì đường dẫn có hạn trỏ thẳng về đó; thử với kho S3 thật; kênh tiến độ qua Caddy không bị giữ tin; `uvicorn` có `--timeout-graceful-shutdown`, vì kênh tiến độ luôn mở.

**F2. Quản trị.** Xong khi: tạo tài khoản, cấp credit, xem lần chạy lỗi và trạng thái package, GPU; sổ lệch thì báo; người thường không vào được; khóa tài khoản làm mất mọi phiên; lệnh xóa hẳn tài khoản giữ sổ credit không còn tên. Giáo viên xem được lịch sử credit.

**F3. Sao lưu.** Xong khi: cơ sở dữ liệu và kho file được sao lưu mỗi ngày, hỏng thì báo; đã phục hồi thử một lần sang cơ sở dữ liệu mới và ghi lại các bước. Lấy từ v1: `infra/vps`.

**F4. Bộ bài mẫu.** Xong khi: chạy bằng một lệnh, ra bảng: câu trích khớp, slide cần xem, slide tràn chữ, tiền và thời gian mỗi bài; chọn xong model cho từng vai và đề xuất lại bảng phí.

**F5. Nghiệm thu.** Xong khi: một người đi hết luồng trên máy chủ thật với package giả; đo đủ bảng 09 §8; mọi điều kiện ở 01 §7 đạt.

## Thứ tự nên làm
1. A1, rồi A2, A3, A7 song song, rồi A4 và A5, rồi A6 và A8.
2. B1 và B2 song song, rồi B3 và B4, rồi B5. F1 làm ngay sau B5 để lên máy chủ sớm.
3. Ba nhánh song song: nội dung (C1, C4, C5, C12), màn hình (C6, C8, C7, C9, C10), xuất và giọng (C11, D1, D4).
4. Mốc E sau khi các bước AI đã ổn. F5 cuối cùng.

## Còn phải chốt khi tới nơi
- Mở `docs/thu-nghiem/thu-video.mp4` trên iPhone: trước B5.
- Mở `docs/thu-nghiem/thu-powerpoint.pptx` bằng PowerPoint thật: trước C11.
- Máy GPU cho giáo viên thật (09 §4): trước khi mở cho người ngoài nhóm.
- Máy chủ thật: cần có trước F1. Chưa có thì F1 dừng ở việc chạy thử trên máy Actions.
