# CLAUDE.md

Dự án đang ở bước viết spec. Chưa viết code khi spec liên quan chưa được chủ dự án duyệt.

## Ranh giới
- Core chứa mọi thứ dùng chung và không biết tên môn nào, kể cả trong prompt, dữ liệu mặc định, kiểu dữ liệu và chữ trên giao diện.
- Package chứa tất cả mọi thứ của một môn: code máy chủ, giao diện, thư viện riêng, dịch vụ gọi ngoài, logic, prompt, dữ liệu, test.
- Package chỉ gọi core qua hợp đồng công khai. Core và các package khác không import package.
- Prototype v1 chỉ để tham khảo. Chép phần nào sang thì phần đó phải hợp ranh giới ở trên.

## Cách làm việc
- Không chạy test nặng, build web, build Docker, render video hay tải model trên máy local. Dùng GitHub Actions hoặc Colab.
- Chưa chắc thì tra tài liệu chính thức; không áp dụng cách chưa kiểm chứng.
- Spec, chú thích trong code và chữ trên giao diện viết bằng tiếng Việt. Commit và PR viết bằng tiếng Anh.
