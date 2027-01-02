# Core 08. API

Trạng thái: bản nháp, chưa duyệt.

## 1. Quy ước
- Gốc `/api/v1`, JSON, đăng nhập bằng cookie (`05`, mục 7).
- Kiểu dữ liệu cho web sinh từ OpenAPI của máy chủ, không viết tay.
- Thứ không phải của mình trả `404`, không trả `403`.
- Danh sách phân trang bằng `cursor`, tối đa 50 dòng.
- Lệnh mở lần chạy trả `202` kèm lần chạy. Gửi kèm `expected_cost` và `request_id`; gửi lại cùng `request_id` thì nhận lại lần chạy cũ, không trừ hai lần.
- Lệnh ghi bài gửi số bản; bản cũ trả `409`.

## 2. Đường dẫn

### Tài khoản
| Lệnh | Việc |
|---|---|
| `POST /auth/login`, `POST /auth/logout` | Đăng nhập, đăng xuất |
| `GET /me`, `PUT /me/password` | Thông tin, số dư; đổi mật khẩu |
| `GET /me/credits` | Lịch sử credit |

### Package
| Lệnh | Việc |
|---|---|
| `GET /packages` | Package đang chạy: tên, loại tiết, tùy chọn, khối, giọng |
| `/packages/<mã>/...` | API riêng của package |

### Tài liệu
| Lệnh | Việc |
|---|---|
| `POST /materials` | Tải một file hoặc nhiều ảnh, trả số trang |
| `POST /materials/text` | Lưu chữ dán vào hoặc chữ của file TXT, MD; trả các mục đã chia |
| `GET /materials`, `GET`, `DELETE /materials/{id}` | Danh sách, chi tiết, xóa |
| `POST /materials/{id}/read` | Đọc khoảng trang; chỉ làm trang chưa đọc hoặc lỗi |
| `GET /materials/{id}/events` | Kênh tiến độ đọc, trước khi có bài |
| `GET /materials/{id}/pages?from=&to=` | Ảnh nhỏ, trạng thái và chữ của từng trang |

### Bài
| Lệnh | Việc |
|---|---|
| `POST /lessons`, `GET /lessons` | Tạo bài nháp, danh sách |
| `GET`, `PATCH`, `DELETE /lessons/{id}` | Chi tiết, sửa thông tin, xóa |
| `POST /lessons/{id}/duplicate` | Nhân bản |
| `GET /lessons/{id}/costs` | Giá, lượt miễn phí còn lại và lý do chưa bấm được (`unavailable`) của mọi việc; với video thì kèm cảnh báo của `check_video` |
| `POST /lessons/{id}/supplies`, `DELETE .../supplies/{sid}` | Thêm, bỏ học liệu |
| `PATCH /lessons/{id}/sources/{code}` | Sửa chữ hoặc xác nhận đã soát một nguồn thêm |
| `PUT /lessons/{id}/outline` | Lưu dàn ý: `{rev, sections}`; chưa có dàn ý thì `rev` là null |
| `PATCH /lessons/{id}/deck` | Lưu slide đã đổi, mục 3 |
| `POST /lessons/{id}/deck/restore` | Đổi chỗ với bộ slide trước |
| `POST /lessons/{id}/slides/{sid}/restore` | Đổi chỗ với bản trước của slide |
| `POST /lessons/{id}/slides/{sid}/reviewed` | Tôi đã kiểm tra |
| `GET /lessons/{id}/export.pptx` | Tải PowerPoint |
| `POST /files` | Tải hình hoặc âm thanh để đưa lên slide |

### Lần chạy
| Lệnh | Việc |
|---|---|
| `POST /lessons/{id}/runs` | Mở một lần chạy: `{kind, input, expected_cost, request_id}` |
| `GET /runs/{id}` | Trạng thái |
| `POST /runs/{id}/cancel` | Dừng; trả số credit đã hoàn |
| `GET /lessons/{id}/events` | Kênh tiến độ |
| `GET /lessons/{id}/runs` | Các lần chạy đang hoạt động và `content_version`, giống `snapshot` |

Một đường dẫn cho mọi loại lần chạy, kể cả của package. `input` được kiểm theo mẫu của từng loại.

### Video và link
| Lệnh | Việc |
|---|---|
| `GET /lessons/{id}/video` | Video mới nhất: đường dẫn có hạn, phụ đề, mốc từng slide |
| `GET /lessons/{id}/voice` | Giọng đã có của từng câu |
| `PUT`, `DELETE /lessons/{id}/share` | Bật hoặc gia hạn, tắt link |
| `GET /share/{token}` | Cho học sinh, không cần đăng nhập |

### Quản trị và vận hành
| Lệnh | Việc |
|---|---|
| `/admin/users`, `/admin/users/{id}/credits` | Tài khoản, cấp credit |
| `GET /admin/runs`, `GET /admin/status` | Lần chạy lỗi; package, GPU, hàng đợi, tiền AI |
| `GET /health` | Cơ sở dữ liệu và kho file còn sống |

## 3. Lưu slide

```json
{
  "changed": [{"rev": 4, "slide": {"id": "s_12", "title": "…", "blocks": []}}],
  "added":   [{"after": "s_12", "slide": {"id": "s_13", "blocks": []}}],
  "deleted": [{"id": "s_07", "rev": 2}],
  "order":   null
}
```

- Gửi cả slide, không gửi riêng trường vừa đổi. Chỉ `scene` được bỏ trống, nghĩa là giữ cảnh cũ.
- Cả yêu cầu thành công hoặc không lưu gì. Sai thì `invalid_input` kèm mọi chỗ sai.
- Slide có `rev` cũ hơn máy chủ: `409 version_conflict` kèm mã và bản mới của slide đó (null nếu đã bị xóa) và thứ tự hiện tại.
- `order` là danh sách đủ các mã sau khi sắp xếp; thiếu hoặc thừa mã thì `409`. `after` là null thì thêm lên đầu.
- Trả về `content_version` mới, các slide đã đổi kèm bản chữ, bước, dấu vết và chỗ cần xem.
- Sửa, xóa hoặc khôi phục phần đang được AI làm: `409 content_locked`.

## 4. Kênh tiến độ

Dùng SSE. Máy chủ bắt đầu nghe trước rồi mới đọc trạng thái hiện tại để gửi, nên nối lại không sót gì. Kênh của bài gồm cả tiến độ đọc tài liệu của bài đó.

| Sự kiện | Dữ liệu |
|---|---|
| `snapshot` | Các lần chạy đang hoạt động, `content_version` |
| `run` | Lần chạy vừa đổi: loại, trạng thái, phần trăm, lời nhắn, số credit đã hoàn |
| `lesson` | `content_version` mới và phần đã đổi; web tự tải lại phần đó |

- Gửi dòng giữ kết nối mỗi 15 giây.
- `NOTIFY` chỉ mang mã bài và mã lần chạy; dữ liệu đọc từ cơ sở dữ liệu. Vì thế không vướng giới hạn kích thước của `NOTIFY` và không báo sai thứ tự.
- Kênh tự đóng sau 30 phút hoặc khi máy chủ mất kết nối nghe; web mở lại và nhận `snapshot` mới.
- Không mở được kênh thì web hỏi lại `GET /lessons/{id}/runs` mỗi 3 giây. Việc vừa biến khỏi danh sách thì hỏi kết quả ở `GET /runs/{id}`.
- Máy chủ đứng trước không được nén hay giữ lại kênh này.

## 5. Lỗi

```json
{"code": "run_active", "message": "Bài đang được soạn. Bạn đợi xong rồi thử lại.", "details": {}}
```

`message` hiện thẳng cho giáo viên; web xử lý theo `code`.

| HTTP | `code` |
|---|---|
| 401 | `login_required`, `wrong_credentials` |
| 402 | `not_enough_credit` |
| 403 | `bad_origin`, `account_locked` |
| 404 | `not_found` |
| 409 | `version_conflict`, `content_locked`, `run_active`, `not_ready`, `cost_changed`, `request_reused`, `in_use`, `package_unavailable` |
| 413 | `file_too_large` |
| 422 | `invalid_input` kèm vị trí ô sai; `wrong_password`: mật khẩu hiện tại sai khi đổi mật khẩu; `unreadable_file` |
| 429 | `too_many_requests` kèm `Retry-After` |
| 503 | `service_off`: dịch vụ chưa bật, ví dụ máy GPU |

`service_off` được kiểm tra trước khi trừ credit.

## 6. Giới hạn tần suất
- Đăng nhập: 10 lần sai mỗi 15 phút cho một tài khoản, 50 lần cho một địa chỉ mạng (IPv6 tính theo khối /64). Đang bị chặn thì mật khẩu đúng cũng phải đợi. Nhập sai mật khẩu hiện tại khi đổi mật khẩu cũng tính vào đây.
- Mở lần chạy: 20 mỗi phút cho một người.
- Trang xem video: không giới hạn ở máy chủ, vì cả lớp có thể chung một địa chỉ mạng.
