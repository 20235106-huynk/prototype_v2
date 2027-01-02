# Core 05. Dữ liệu, lần chạy và credit

Trạng thái: bản nháp, chưa duyệt. Mức phí và hạn mức theo `01`, mục 5.

## 1. Nơi lưu

| Nơi | Giữ gì |
|---|---|
| PostgreSQL | Mọi dữ liệu, cả hàng đợi và sổ credit |
| Kho file (chuẩn S3, một bucket riêng tư) | File tải lên, ảnh trang, hình, giọng đọc, video |

Không dùng Redis và ARQ như v1. ARQ chỉ còn được bảo trì, và hàng đợi nằm ngoài cơ sở dữ liệu buộc v1 phải đối chiếu hai nơi khi worker chết. Ở v2 bảng `runs` là hàng đợi: worker lấy việc bằng `SELECT … FOR UPDATE SKIP LOCKED`, tiến độ báo qua `LISTEN/NOTIFY`. Mỗi tiến trình `api` giữ đúng một kết nối để nghe rồi chia cho các trình duyệt đang mở. Worker quét bảng mỗi 2 giây, nên mất một thông báo chỉ làm chậm chứ không mất việc.

## 2. Bảng

| Bảng | Một dòng là | Cột đáng chú ý |
|---|---|---|
| `users` | Tài khoản | email, mật khẩu đã băm (Argon2), vai trò, khóa hay mở, `credit_balance` (không âm) |
| `sessions` | Một lần đăng nhập | mã băm, người dùng, hạn |
| `credit_entries` | Một lần đổi số dư, chỉ ghi thêm | số, số dư sau đó, loại, `run_id`, người cấp, lý do |
| `quota_uses` | Một lượt miễn phí đã dùng | người dùng, ngày, loại việc, `run_id` |
| `materials` | Một tài liệu | chủ, file gốc, loại, số trang |
| `material_pages` | Một trang | số trang, ảnh, chữ, cách đọc, lỗi |
| `material_sections` | Một mục | mã, tiêu đề, chữ, trang |
| `material_figures` | Một hình | mã, file, trang, tọa độ |
| `lessons` | Một bài | chủ, tài liệu, khoảng trang, mã và phiên bản package, loại tiết, tùy chọn, lớp, số phút, người nói, `outline`, `deck`, `previous_deck` (JSON), `content_version`, các dấu vết |
| `lesson_supplies` | Một học liệu bổ sung | bài, file, loại, ai đưa vào, trạng thái, kết quả |
| `lesson_sources` | Một nguồn thêm | bài, mã, chữ, vị trí, đã soát chưa |
| `derived_blocks` | Kết quả `prepare` của một khối | bài, khối, dấu vết dữ liệu, kết quả, lỗi |
| `runs` | Một lần chạy | mục 4; `request_id` duy nhất theo người dùng |
| `run_parts` | Một phần việc đã làm xong | lần chạy, khóa, kết quả |
| `voice_clips` | Giọng của một câu | chủ, dấu vết của cả danh sách đoạn trong câu, file, độ dài, lần dùng cuối |
| `videos` | Một video | bài, lần chạy, file, mốc từng slide, dấu vết đầu vào |
| `share_links` | Một link | video hoặc bài, mã ngẫu nhiên, hạn, đã tắt chưa |
| `files`, `file_refs` | File và chỗ đang dùng | mục 3 |
| `ai_calls` | Một lần gọi model, kể cả lần hỏng | vai, model, kết quả, số token, thời gian, tiền USD, `run_id` (chỉ là mã) |
| `login_attempts` | Một lần đăng nhập sai | để giới hạn tần suất |

- Khóa chính là UUID. Giờ lưu theo UTC; ngày của hạn mức tính theo giờ Việt Nam.
- Dàn ý và bộ slide để dạng JSON vì luôn đọc và ghi cả cụm, và mỗi package có kiểu khối riêng.
- Bảng của package nằm trong schema `pkg_<mã>` (`03`, mục 9).
- `run_id` ở `credit_entries` và `quota_uses` chỉ là mã, không phải khóa ngoại, nên xóa bài không đụng tới sổ.
- Nguồn thêm gắn với bài, không gắn với tài liệu, vì hai bài cùng tài liệu có thể soát khác nhau.

## 3. File

- Mỗi file có một dòng ở `files`: khóa, chủ, loại, dung lượng, mã băm.
- `file_refs` ghi ai đang dùng: tài liệu, bài, học liệu, kết quả `prepare`, giọng đọc, video, bản chụp của lần chạy đang mở, hoặc package. Lưu bài thì core tính lại danh sách này từ các `FileRef` của bộ slide hiện tại, bộ slide trước và bản trước của từng slide, trong cùng giao dịch.
- Nhân bản bài chỉ thêm chỗ dùng, không chép file.
- File không còn ai dùng thì ghi thời điểm đó, 7 ngày sau mới xóa; được dùng lại thì xóa dấu. Khoảng chờ này để hoàn tác không mất hình. Bộ dọn khóa dòng file, kiểm lại là chưa ai dùng, xóa dòng trước rồi xóa file.
- Giọng đọc không dùng trong 90 ngày thì bỏ.
- Trình duyệt nhận đường dẫn có hạn, không nhận khóa. Lưu một mã file thì máy chủ kiểm tra file đó thuộc về chính người dùng.

## 4. Lần chạy

Mọi việc chạy nền đều là một dòng ở `runs`, kể cả đọc tài liệu. V1 có ba cách theo dõi riêng cho bài, tài liệu và chương trình dạy; v2 chỉ có một.

| Loại | Gắn với | Ghi vào bài |
|---|---|---|
| `read_material` | Tài liệu | Không |
| `inspect`, việc `supply` của package | Bài | Chỉ thêm nguồn, người nói và kết quả học liệu; không đụng dàn ý, slide |
| `outline`, `slides`, `rewrite_slide`, `image`, `narration` | Bài | Có |
| `video`, `preview_voice` | Bài | Không |
| `prepare` | Bài | Không, ghi vào `derived_blocks` |
| Việc `lesson` của package | Bài | Có |

Cột chính: loại, bài hoặc tài liệu, người dùng, trạng thái, tiến độ, lời nhắn, đầu vào đã chụp, phí, nhịp sống, lỗi, và ba cột để chạy lại an toàn:
- `lease`: tăng mỗi lần có worker nhận việc, không bao giờ giảm.
- `retries`: chỉ tăng khi lỗi hoặc mất nhịp sống.
- `run_after`: chưa tới giờ này thì chưa nhận.

```text
queued → running → completed
   │        ├─→ failed
   │        └─→ queued      thử lại một lần
   └────────┴─→ cancelled
```

**Giới hạn chạy cùng lúc**
- Một lần chạy ghi dàn ý, slide hoặc cảnh. Chặn bằng chỉ mục duy nhất trong cơ sở dữ liệu.
- Một lần làm video. Làm video chạy cùng lúc với việc ghi bài được, vì nó dùng bản chụp.
- Việc xử lý học liệu và việc soạn không chạy cùng nhau (`01`, mục 3.1). Chỉ mục không chặn được luật này, nên lệnh mở hai loại việc và lệnh thêm, bỏ học liệu đều khóa bài rồi kiểm tra `runs`.
- Một lần đọc cho mỗi tài liệu, chặn bằng chỉ mục duy nhất.

### Mở
Trong một giao dịch:
1. Khóa bài (hoặc tài liệu), kiểm tra quyền.
2. Đã có lần chạy cùng `request_id`, cùng bài và cùng loại thì trả lại nó và dừng ở đây. Trùng mã mà khác bài hoặc khác loại thì báo lỗi.
3. Kiểm tra dịch vụ GPU cần tới đang bật, rồi kiểm tra điều kiện và giới hạn ở trên.
4. Khóa người dùng, đếm lượt miễn phí, tính phí rồi so với phí giáo viên đã thấy. Khác thì trả lỗi `cost_changed`.
5. Tạo dòng `runs` kèm bản chụp đầu vào, ghi lượt miễn phí hoặc trừ credit.

Giao dịch thành công là việc đã nằm trong hàng đợi. Không có bước đẩy riêng nên không có trường hợp đã trừ tiền mà việc không chạy.

### Chạy
- Worker nhận việc thì tăng `lease` và ghi nhịp sống mỗi 15 giây.
- Mỗi phần tốn tiền làm xong thì lưu vào `run_parts`. Lượt thử sau dùng lại phần đã có.
- Lỗi tạm thời, hoặc worker mất nhịp sống quá 2 phút, thì về `queued`, chờ 20 giây và được thử thêm đúng một lần. Lần nữa thì `failed`.
- Tắt worker để nâng cấp không tăng `retries`.
- Mỗi loại có giờ hạn riêng, tính cho từng lượt chạy, không tính lúc chờ. Quá giờ thì `failed` luôn, không thử lại.
- Tiến trình bị treo giữa giao dịch quá 60 giây thì PostgreSQL tự ngắt kết nối của nó. Không có giới hạn này thì nó giữ khóa mãi và không ai thu hồi được việc.
- Việc đang chờ của một package đã tắt thì `failed` và hoàn credit.
- Nhật ký chỉ ghi loại lỗi và chỗ lỗi, không ghi lời lỗi, vì trong đó có thể có nội dung bài.

### Kết thúc
Trong một giao dịch: khóa bài, khóa lần chạy, kiểm tra còn `running` và đúng `lease`, đọc bản mới nhất của bài, chỉ ghi đè phần mình phụ trách, tính lại `file_refs`, gọi `save_result` của package, đặt `completed`, rồi hoàn credit phần không làm được nếu có.

Worker cũ tỉnh lại sau khi việc đã giao cho worker khác thì không khớp `lease`, nên không ghi được gì.

### Ghi vào bộ slide
Mọi chỗ ghi bộ slide (lưu, khôi phục, kết thúc lần chạy) đều khóa bài, đọc bản mới nhất rồi chỉ gộp phần của mình.

| Đang chạy | Khóa với giáo viên |
|---|---|
| `outline`, `slides` | Dàn ý và cả bộ slide |
| `rewrite_slide`, `image` | Các slide đang làm: không sửa, xóa hay khôi phục |
| `narration` | Cảnh của các slide đang viết; vẫn sửa được slide |

Viết lời đọc xong mà slide đã bị xóa thì bỏ cảnh đó; slide đã đổi thì vẫn ghi cảnh nhưng đánh dấu cũ.

### Dừng
- Đang `queued`, kể cả đang chờ thử lại: hoàn đủ.
- Đang `running`: không hoàn credit, không trả lượt miễn phí. Worker biết ở lần gọi `ctx` kế tiếp hoặc ở nhịp sống kế tiếp, tùy cái nào đến trước.

## 5. Thứ tự khóa

Luôn khóa theo thứ tự **bài → lần chạy → file → người dùng**, bằng `FOR NO KEY UPDATE`. Không giữ khóa trong lúc gọi AI, kho file hay dịch vụ ngoài.

Loại khóa này không chặn việc thêm dòng trỏ tới bài hay người dùng, nên tránh được lỗi khóa chéo mà v1 phải xử lý bằng cách khóa người dùng trước.

## 6. Credit

1. Chỉ một hàm của core được đổi số dư: khóa người dùng, cộng hoặc trừ, ghi `credit_entries` trong cùng giao dịch.
2. Mỗi lần chạy có tối đa một dòng trừ và một dòng hoàn. Chặn bằng khóa duy nhất trên (`run_id`, loại).
3. Hoàn một phần, ví dụ 1 trong 3 hình lỗi, được tính một lần lúc kết thúc.
4. Lượt miễn phí được trả lại trong đúng những trường hợp hoàn credit, bằng cách xóa dòng ở `quota_uses`.
5. Xóa bài không xóa sổ credit và không trả lại lượt đã dùng, vì hai bảng này không phụ thuộc vào bài.
6. Mỗi ngày một việc định kỳ so tổng `credit_entries` với số dư; lệch thì báo quản trị viên.

**Phí cập nhật video.** Mỗi video lưu dấu vết giọng của từng slide. Slide có câu mới, hoặc đổi giọng, tốc độ hay cách đọc, thì tính là phải đọc lại. So với video thành công gần nhất, không phụ thuộc câu đó đã được nghe thử hay chưa. Slide ẩn khỏi video không tính.

## 7. Đăng nhập

- Phiên nằm trong cookie `HttpOnly`, `Secure`, `SameSite=Lax`. Web và API chung một tên miền nên kênh tiến độ cũng dùng cookie này, không phải đưa mã đăng nhập lên đường dẫn như v1.
- Lệnh thay đổi dữ liệu phải có `Origin` đúng tên miền.
- Phiên hết hạn sau 30 ngày. Cơ sở dữ liệu chỉ giữ mã băm của phiên.
- Mật khẩu dài từ 10 ký tự.
- Đổi mật khẩu hoặc khóa tài khoản thì xóa mọi phiên, kể cả phiên đang dùng.
- Quản trị viên tạo tài khoản và cấp credit. Bản đầu không mở tự đăng ký.

## 8. Xóa

| Xóa | Kết quả |
|---|---|
| Tài liệu | Bị từ chối khi còn bài dùng |
| Bài | Xóa lần chạy, video, link và dữ liệu của package. Bị từ chối khi đang có lần chạy |
| Tài khoản | Quản trị viên khóa. Xóa hẳn là lệnh riêng, giữ sổ credit ở dạng không còn tên |
