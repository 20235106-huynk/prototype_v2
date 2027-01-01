# Thử: vẽ slide một lần, xuất ra PowerPoint

Ngày 02/01/2027. File: [thu-powerpoint.pptx](thu-powerpoint.pptx). So sánh: [thu-powerpoint.jpg](thu-powerpoint.jpg) (trái là trình duyệt, phải là PowerPoint mở bằng LibreOffice). Code: `trials/powerpoint/`.

**Cách làm.** Vẽ năm slide bằng HTML với phông Arimo. Chromium đo vị trí, rồi ghi thành đối tượng PowerPoint với phông Arial.

**Đã thấy**
- Vị trí khung, chữ, đường nối và chỗ xuống dòng trùng nhau ở cả năm slide.
- Chữ là chữ thật. Số lần bấm của từng slide: 3, 2, 3, 0, 2. Mã hiệu ứng không trùng và không trỏ sai hình.

**Lỗi gặp và luật rút ra**
- Ô chữ một dòng vừa khít bề rộng thì chữ bị ngắt giữa từ. Ô một dòng phải nới 5% và tắt tự xuống dòng; ô nhiều dòng giữ đúng bề rộng đo.
- Hình mới có bóng đổ mặc định, phải tắt.
- Giãn dòng chỉ ghi cho ô nhiều dòng, không thì chữ bị đẩy thấp xuống.
- Arimo thiếu các ký hiệu ⇒ ⇔ ∀ ∃ ∅ ∈ ∉ ∠ ∥ ∪ ⊂ ⊆ ⊥. Bản thử dùng STIX Two Math cho trình duyệt và Cambria Math cho PowerPoint.

**Chưa biết, cần mở bằng PowerPoint thật**
1. Có báo file hỏng không?
2. Bấm có hiện đúng từng bước không?
3. Âm thanh ở slide 3 có phát khi bấm nút tròn xanh không? (hai tiếng bíp)
4. Chữ sửa được không?
5. Ký hiệu ở slide 4 có giống ảnh so sánh không?
