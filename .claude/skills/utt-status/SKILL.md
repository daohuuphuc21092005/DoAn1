---
name: utt-status
description: Xem tuần, Git, việc đang làm và bước tiếp theo. Không sửa file.
disable-model-invocation: true
disallowed-tools: Edit, Write, NotebookEdit
---

# Trạng thái dự án

Chỉ đọc, không sửa file.

1. `git branch --show-current`, `git status --porcelain | grep -v '^ D'`, `git log --oneline -5`. Báo số tệp cũ đang xóa chưa commit thành một dòng riêng.
2. `doc/plan.md`: đếm ô `[x]` và `[ ]`, tìm việc chưa xong sớm nhất. Đối chiếu với file thật trong repo; dấu tích không có sản phẩm đi kèm thì nêu ra.
3. `doc/project.md` mục "Cần xác nhận": điểm nào đang chặn việc sắp tới.

Trả lời ngắn: đang ở tuần nào, đang làm gì, vướng gì, bước tiếp theo (một việc, kèm "Xong khi"). Không đoán tiến độ khi không có bằng chứng.
