---
name: utt-review
description: Rà soát thay đổi, xếp Critical, High, Medium, Low.
argument-hint: "[đường dẫn, branch hoặc để trống]"
disable-model-invocation: true
disallowed-tools: Edit, Write, NotebookEdit
---

# Rà soát: $ARGUMENTS

Làm theo skill `code-review` của dự án; để trống thì xét các thay đổi chưa commit. Không sửa file.

Ngoài danh sách của skill đó, xem thêm: tuân thủ `doc/architecture.md`, hiệu năng, khả năng bảo trì, độ phủ test, tiêu chí nghiệm thu của FR liên quan.

| Mức | Dùng khi |
|---|---|
| Critical | Lộ tài liệu ngoài quyền, lộ khóa, mất dữ liệu |
| High | Kết quả sai, trích dẫn sai, rò rỉ tập test, hỏng luồng chính |
| Medium | Sai trong trường hợp ít gặp, thiếu test cho hành vi quan trọng |
| Low | Khó bảo trì, tài liệu lệch nhỏ |

Mỗi phát hiện: mức, `file:dòng`, tình huống cụ thể gây lỗi, cách sửa ngắn. Tách điều đã xác minh khỏi nghi vấn. Không có lỗi thì nói vậy và nêu phần chưa kiểm tra.
