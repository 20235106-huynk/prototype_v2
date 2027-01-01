# Phản biện đợt 2

Ngày 02/01/2027, cho `core/03` và `core/04`. Hai lượt Gemini Neon chạy song song: A viết thử trên giấy package tiếng Anh và Toán; B đọc như người sẽ viết code.

| Điểm | Kết quả |
|---|---|
| A1. Core không biết khối dùng file nào | Nhận: kiểu `FileRef` |
| A2. Lời của file nghe không trích dẫn được | Nhận: nguồn thêm từ học liệu |
| A3. Không có chỗ cảnh báo trước khi làm video | Nhận: `check_video` |
| A4. Hình Toán vẽ từ thông số không có chỗ chạy | Nhận: `prepare` |
| A5. Thiếu cách đọc riêng và chỗ khai người nói | Nhận |
| A6. Cảnh báo của package không có chỗ lưu | Nhận: `issues` |
| A7. Bước của hai khối trên một slide chưa rõ | Nhận |
| A8, B1. Bỏ cách đo slide bằng Chromium | Không nhận. Đã thử ba slide, hai bản gần như trùng; viết hàm xuất riêng cũng vướng phông chữ. Nhận các luật đi kèm |
| B2. Mất bước thì không biết dồn lời đọc vào đâu | Nhận: cảnh lưu danh sách mã bước |
| B3. Giữ giao dịch trong lúc chờ AI | Nhận: giao dịch ngắn, `save_result` |
| B4. Một khối hỏng làm cả bài không lưu được | Nhận |
| B5. Sửa chữ có tắt cảnh báo không | Nhận: chỉ nút duyệt mới tắt |
| B6. Làm lại mà không biết lỗi gì; hủy không dứt | Nhận |
| B7. Build core khi thiếu `deploy/` | Nhận |
| A8, B8. Bỏ hàm làm thay, trang riêng, package giả đầy đủ | Nhận một nửa: giữ hai hàm làm thay, trang riêng ở mức nhỏ nhất theo yêu cầu của chủ dự án, thu nhỏ package giả |

Vòng chốt: A không còn lỗi chặn. B nêu một lỗi chặn mới, là kết quả của `prepare` chưa rõ ghi vào đâu. Đã sửa đúng theo đề xuất của B, và không chạy thêm vòng nữa.
