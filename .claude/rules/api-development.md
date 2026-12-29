---
paths:
  - "backend/**/{api,routes,routers,schemas}/**"
  - "backend/**/{main,app,schemas}.py"
---

# API

- Hợp đồng API ở `doc/architecture.md` mục 7 và 8. Đổi route, trường hay mã lỗi thì cập nhật tài liệu cùng lúc.
- Validate request và response bằng schema. Lỗi có một dạng thống nhất, không lộ stack trace hay đường dẫn.
- Mỗi route xác thực và kiểm tra quyền, chủ sở hữu ở máy chủ.
- Trường mới là tùy chọn; bỏ hoặc đổi nghĩa trường cũ cần thống nhất với phía giao diện.
- Test hợp đồng: thành công, dữ liệu sai, chưa đăng nhập, không có quyền, dịch vụ phụ trợ lỗi.
- Chi tiết: skill `api-development`.
