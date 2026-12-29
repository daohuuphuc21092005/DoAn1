---
paths:
  - "**/*.py"
  - "**/*.{ts,tsx,js,jsx}"
  - "**/*.sql"
---

# Chuẩn code

- Hàm nhỏ, một nhiệm vụ. Type hints cho hàm công khai. Tên biến tiếng Anh; chú thích tiếng Việt khi cần nói lý do.
- Mở tệp văn bản luôn có `encoding="utf-8"`. So sánh chuỗi tiếng Việt sau khi chuẩn hóa NFC.
- Đường dẫn dùng `pathlib` và cấu hình; không ghi cứng đường dẫn máy cá nhân, khóa, địa chỉ dịch vụ.
- Bắt lỗi cụ thể, không nuốt lỗi. Lỗi ra API dùng mã trong `doc/architecture.md` mục 8.
- Log bằng `logging`, có request_id, không có nội dung câu hỏi hay tài liệu.
- Thư viện mới cần lý do và sự đồng ý. Không chép lại logic nghiệp vụ ở hai nơi.
