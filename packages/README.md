# Các package

Mỗi môn một thư mục, tên thư mục là mã của package. Giai đoạn 1 chưa có package nào.

| Phần | Quy ước |
|---|---|
| Module Python | `backend/pkg_<mã>/` |
| Tên trong `package.json` | `@pkg/<mã>` |
| Phần web | `frontend/index.tsx`, xuất mặc định `definePackage(...)` |
| Được import | Hợp đồng (`lecture_contract`, `@core/contract`), chính nó, thư viện nó tự khai báo |

Thư viện Python có tên import khác tên cài đặt thì ghi thêm vào `pyproject.toml` của package:

```toml
[tool.lecture.import-names]
slugify = "python-slugify"
```
