# Phản biện đợt 3

Ngày 02/01/2027, cho `core/05` đến `core/09`. Hai lượt Gemini Neon chạy song song: A là kỹ sư máy chủ; B là người làm quy trình AI và dùng thử như giáo viên.

| Điểm | Kết quả |
|---|---|
| A1. Lượt thử vừa đếm vừa làm khóa nên worker cũ ghi đè được sau khi nâng cấp | Nhận: tách `lease`, `retries`, `run_after` |
| A2. Gửi lại yêu cầu có thể bị báo lỗi giả; lượt miễn phí cuối bị dùng hai lần | Nhận: tra `request_id` trước, so phí sau khi khóa người dùng |
| A3. Lưu slide cùng lúc AI ghi slide khác làm mất chữ | Nhận: mọi chỗ ghi đều khóa bài và chỉ gộp phần của mình |
| A4. Xóa bài đụng sổ credit; dừng khi đang chạy được trả lượt miễn phí | Nhận |
| A5. Bộ dọn xóa nhầm file | Nhận |
| A6. Kênh tiến độ làm cạn kết nối, sót sự kiện | Nhận |
| A7. Chỉ mục không chặn được việc học liệu chạy cùng việc soạn | Nhận: kiểm tra khi đang khóa bài |
| A8. Xuất PowerPoint giữ kết nối lâu | Nhận: chưa sẵn sàng thì báo ngay, bấm trùng thì dùng chung |
| A9. Vận hành quá nặng cho nhóm 3 người | Nhận: một worker, nâng cấp có gián đoạn ngắn, bỏ lưu đệm PowerPoint, chỉ hai cảnh báo |
| A10. Migration của package lỗi giữa chừng | Nhận: tắt package đó |
| B1. Sửa lỗi bỏ quên `compose_section`; `03` và `06` nói khác nhau | Nhận, sửa cả `03`, mục 4 |
| B2. Đo slide trước khi `prepare` vẽ xong hình | Nhận |
| B3. `inspect`, `narration_brief`, `check_video` không có chỗ gọi đúng | Nhận |
| B4. Remotion quá nặng khi hình chỉ đổi theo bước | Nhận: ảnh từng bước ghép bằng FFmpeg. Chưa thử, và video mất chuyển động nên cần chủ dự án xác nhận |
| B5. Câu hai ngôn ngữ dùng sai giọng đã lưu, chuẩn hóa sai | Nhận |
| B6. Quên nguồn thêm và slide ẩn khỏi video | Nhận |
| B7. Báo nhầm gần hết slide Toán; mất công thức dạng ảnh | Nhận |
| B8. Chèn xuống dòng cứng làm PowerPoint khó sửa | Nhận |
| B9. Code tự tách slide dễ tách hình khỏi câu hỏi | Nhận: để bên soạn tự tách, đo số slide còn tràn |
| B10. Tự sinh biểu mẫu sửa khối | Nhận: bỏ |

Vòng hai: cả hai không còn lỗi chặn. Mỗi bên góp một ý nhỏ, đã sửa.
