---
paths:
  - "{backend,frontend,ingestion,retrieval,evaluation,deployment}/**"
  - "doc/architecture.md"
---

# Kiến trúc

- `doc/architecture.md` là chuẩn cho module, bảng, API, mã lỗi. Dùng đúng tên ở đó.
- Một backend FastAPI chia module và một worker nạp dữ liệu; không tách microservice.
- Giao diện chỉ gọi API. Truy hồi không gọi ngược lên tầng web. Không tạo phụ thuộc vòng.
- Mô hình, chỉ mục, kho tệp nằm sau interface nhỏ để thay và test được. Dùng lại interface có sẵn trước khi thêm mới.
- Đổi public API hoặc thay công nghệ (ví dụ FAISS sang Qdrant) cần người dùng duyệt và một ADR ngắn trong `doc/adr/`: bối cảnh, lựa chọn, hệ quả.
