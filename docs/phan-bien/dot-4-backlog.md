# Soát backlog core

Ngày 02/01/2027. Hai lượt Gemini Neon chạy song song: một lượt dò từng mục spec xem thẻ nào nhận, một lượt đọc như trưởng nhóm sẽ giao thẻ.

16 điểm, nhận cả 16. Chính:
- Chưa thẻ nào nhận: quy tắc xóa, giới hạn tần suất, bảng giới hạn, hai việc CI, dồn lời khi mất bước, dọn giọng đọc. Đã gắn vào thẻ.
- Phụ thuộc thiếu ở C6, C10, E1, E4, F2. Đã sửa.
- OCR và giọng đọc cùng cần máy GPU: tách thẻ A8.
- C9 và E2 quá to: tách đôi.
- Dấu cũ không còn là thẻ riêng, chia về từng bước sinh ra nó.

Sau khi sửa, thứ tự phụ thuộc được kiểm bằng script: không có vòng, không có mã sai. Chưa cho Neon đọc lại.
