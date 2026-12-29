---
name: utt-plan
description: Lập Execution Plan cho một việc, chưa viết code.
argument-hint: "[tuần, mã FR hoặc mô tả việc]"
disable-model-invocation: true
disallowed-tools: Edit, Write, NotebookEdit
---

# Kế hoạch cho: $ARGUMENTS

Chưa tạo hay sửa file. Nếu không có tham số, hỏi việc cần lập kế hoạch.

1. Đọc phần liên quan của `doc/requirements.md`, `doc/architecture.md`, `doc/plan.md`. Yêu cầu còn mơ hồ thì dùng skill `spec-driven-development`; chia cả tuần hoặc mốc thì dùng `execution-planning`.
2. Trình bày:

```
Việc và "Xong khi":
Yêu cầu liên quan: <FR/BR/NFR>
Tiêu chí nghiệm thu: <mỗi dòng kiểm tra được>
File tạo/sửa: <đường dẫn, mục đích>
Phụ thuộc và thư viện mới:
Rủi ro:
Test:
Các bước nhỏ: <mỗi bước chạy và kiểm tra được>
Ngoài phạm vi:
Cần quyết:
```

3. Dừng lại chờ người dùng duyệt. Khi được duyệt, chạy `/utt-implement`.
