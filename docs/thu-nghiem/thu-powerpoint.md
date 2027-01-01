# Thử: vẽ slide một lần, xuất ra PowerPoint

Ngày 02/01/2027. File: [thu-powerpoint.pptx](thu-powerpoint.pptx). So sánh: [thu-powerpoint.jpg](thu-powerpoint.jpg) (trái là trình duyệt, phải là PowerPoint mở bằng LibreOffice).

**Cách làm.** Vẽ ba slide bằng HTML, mỗi phần tử có nhãn loại và số bước. Chromium đo vị trí, rồi ghi thành đối tượng PowerPoint. Ba slide: bài nối có đường nối đáp án, hội thoại hiện từng lượt, bài điền có âm thanh.

**Đã thấy**
- Vị trí khung, chữ, đường nối gần như trùng giữa hai bên. Dựng cả file mất 3,6 giây.
- Chữ là chữ thật, sửa được. Đủ 3, 2 và 3 lần bấm.
- Mỗi slide có đúng một khối hiệu ứng, không trùng mã, không trỏ tới hình không tồn tại. File mp3 nằm trong gói.

**Lỗi gặp và luật rút ra**
- Chữ dài hơn ô thì PowerPoint ngắt giữa từ ("Goodbye"). Chữ tràn ô phải bị coi là lỗi ngay lúc đo.
- Đoạn bốn dòng ngắt lệch một chữ ở dòng đầu, vì ô chữ được nới rộng 12 px. Cần ghi chỗ xuống dòng theo bản đo hoặc không nới ô.

**Chưa biết, cần mở bằng PowerPoint thật**
1. Có báo file hỏng không?
2. Bấm có hiện đúng từng bước không?
3. Âm thanh ở slide 3 có phát khi bấm vào nút tròn xanh không? (hai tiếng bíp)
4. Chữ sửa được không?
