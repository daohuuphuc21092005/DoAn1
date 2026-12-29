---
paths:
  - "**/tests/**"
  - "**/test_*.py"
  - "**/*.{test,spec}.{ts,tsx,js}"
  - "evaluation/**"
---

# Kiểm thử

- Unit test cho logic nghiệp vụ: chia đoạn, RRF, metric, kiểm tra trích dẫn, lọc quyền. Integration test cho API, database, luồng RAG. Lỗi đã sửa có test hồi quy.
- Chất lượng truy hồi và câu trả lời đo bằng bộ đánh giá, không bằng unit test.
- Không mock chính hành vi đang cần kiểm chứng. LLM có thể thay bằng bản giả; bộ lọc quyền thì không.
- Không xóa, skip hay nới test để đạt. Skip phải có lý do.
- Chạy test trước khi sửa để phân biệt lỗi có sẵn với lỗi mới.
- Fixture là dữ liệu tự tạo, không lấy từ `Data/`. Không dùng câu hỏi test để chỉnh hệ thống.
