---
paths:
  - "**/migrations/**"
  - "**/*.sql"
  - "backend/**/{db,models,database}/**"
  - "backend/**/models.py"
---

# Cơ sở dữ liệu

- Schema theo `doc/architecture.md` mục 6. Mọi thay đổi qua migration có thể xem lại.
- Migration xóa cột, bảng hoặc dữ liệu cần người dùng xác nhận và có bản sao lưu đã thử khôi phục.
- Truy vấn dùng tham số.
- PostgreSQL là nguồn sự thật về quyền và phiên bản. BM25, FAISS và bảng `chunks` phải cùng `corpus_version`; lệch thì trả `INDEX_NOT_READY`.
- Đổi quyền có hiệu lực ngay ở truy vấn, không chờ dựng lại chỉ mục.
