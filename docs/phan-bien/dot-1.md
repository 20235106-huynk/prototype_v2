# Phản biện đợt 1

Ngày 02/01/2027. Claude viết, Gemini Neon (`gemini-4-neon-medium`) phản biện ba vòng, chỉ đọc. Neon được xem thêm v1 và bản mẫu tiếng Anh cũ.

## Vòng 1

| Điểm Neon nêu | Kết quả |
|---|---|
| N1. Core chưa có file âm thanh trong slide, PowerPoint, video | Nhận: âm thanh thành khối và học liệu của core |
| N2. Bước hiện chỉ có ở video nên lệch với trình chiếu | Nhận: bước hiện dùng chung ba nơi |
| N3. Một câu có thể trộn Việt và Anh | Nhận: câu chia thành đoạn, core ghép |
| N4. OCR bỏ sót chữ trong tranh (Docling đọc 13/28, DeepSeek OCR 15/28 bóng thoại) | Nhận: package được xem ảnh trang và cắt thêm vùng |
| N5. Chưa rõ cách xuất khối của package ra PowerPoint | Nhận: bộ hình cơ bản trong hợp đồng |
| N6. Bản dự phòng khi gỡ package vừa thừa vừa không đạt | Nhận một nửa: bỏ cam kết trình chiếu; giữ bản chữ vì core cần để đối chiếu nguồn và viết lời đọc |
| N7. Chung môi trường mâu thuẫn với việc CI xóa package | Nhận: hai file khóa, model chạy thành dịch vụ riêng |
| N8. CI bỏ sót nâng phiên bản, tìm chữ dễ báo sai | Nhận |
| N9. Xử lý file nghe và duyệt đáp án chưa có chỗ trong luồng | Nhận |
| N10. Công thức trái với luật xếp chỗ | Nhận: bỏ khỏi bản đầu, danh sách trung tính là danh sách đóng |
| N11. Mâu thuẫn về IPA; máy đọc tên chữ cái thay vì âm | Nhận |
| N12. Tự quyết thay chủ dự án | Nhận phần cấp học, mức phí, người xem thử. Không đổi mặc định để trống file nghe. Kho hình chờ câu trả lời về bản quyền |

## Vòng 2: lỗi do chính bản sửa gây ra

| Điểm | Kết quả |
|---|---|
| M1. Tài khoản cơ sở dữ liệu riêng làm mất giao dịch chung | Nhận: chỉ tách schema |
| M2. Bấm soạn rồi chờ ngầm dễ kẹt và mập mờ lúc trừ tiền | Nhận: khóa nút, có lối bỏ qua |
| M3. PowerPoint không làm nổi bước hiện | Nhận một nửa: bản mẫu cũ đã xuất được, nhưng chưa ai mở bằng PowerPoint thật. Giữ, có đường lùi, phải thử trước `core/04` |
| M4. Giáo viên phải gán bước hiện bằng tay | Nhận: khối tự sinh bước |
| M5. Tên model nằm sai file | Nhận |

## Vòng 3
Neon kết luận không còn lỗi chặn. Còn ba câu hỏi cho chủ dự án ở `spec/00-ke-hoach.md`, mục 6.
