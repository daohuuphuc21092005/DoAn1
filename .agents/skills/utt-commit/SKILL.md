---
name: utt-commit
description: Soạn commit theo Conventional Commits, chỉ commit khi được xác nhận.
argument-hint: "[phạm vi hoặc gợi ý nội dung]"
disable-model-invocation: true
---

# Commit: $ARGUMENTS

Theo skill `git-workflow`.

1. Xem `git status --porcelain | grep -v '^ D'`, `git diff`, `git diff --cached`.
2. Chọn file thuộc đúng một mục đích. File không rõ thuộc việc nào thì hỏi.
3. Kiểm tra: khóa, `Data/`, chỉ mục, trọng số, câu hỏi test, file lớn.
4. Trình bày danh sách file và thông điệp dạng `feat(phạm-vi): mô tả tiếng Việt`, kèm kiểm tra đã và chưa chạy.
5. **Chờ người dùng xác nhận**, rồi mới `git add <từng đường dẫn>`, xem `git diff --cached --stat` và commit.

Không push. Hook chặn thì sửa nguyên nhân, không dùng `--no-verify`.
