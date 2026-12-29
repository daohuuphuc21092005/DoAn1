---
name: utt-test
description: Chạy test theo phạm vi và báo passed, failed, skipped.
argument-hint: "[file, module, 'hooks' hoặc 'all']"
disable-model-invocation: true
---

# Chạy test: $ARGUMENTS

1. Lấy lệnh thật từ mục "Lệnh" của `AGENTS.md` và cấu hình trong repo. Không có test cho phạm vi này thì nói là không có, không tạo test giả để có kết quả.
2. Phạm vi `hooks`: `python -m unittest discover -s .claude/hooks/tests` bằng Python nêu trong `AGENTS.md`.
3. Chạy test hẹp trước, rồi rộng hơn nếu cần. Test cần mô hình, GPU, database: hỏi trước khi chạy.
4. Báo cáo: lệnh, số passed/failed/skipped, lý do skip, lỗi chính kèm `file:dòng`. Phân biệt lỗi có từ trước với lỗi mới.

Không sửa code hay test để làm đẹp kết quả. Muốn sửa lỗi thì dùng `/utt-debug`.
