---
name: utt-update-docs
description: Đối chiếu tài liệu với code thật và cập nhật phần lệch.
argument-hint: "[phạm vi, tùy chọn]"
disable-model-invocation: true
---

# Cập nhật tài liệu: $ARGUMENTS

1. Lấy thay đổi: `git diff HEAD --stat -- <phạm vi>` và tệp mới. Không có tham số thì xét các thay đổi hiện tại.
2. Tìm chỗ bị ảnh hưởng: API, bảng, mã lỗi, cấu trúc trong `doc/architecture.md`; FR trong `doc/requirements.md`; lệnh chạy trong `CLAUDE.md` và `AGENTS.md`; hướng dẫn trong `docs/`.
3. Chỉ ghi điều đã thấy trong code hoặc đã chạy. Đánh dấu trạng thái theo `.claude/rules/documentation.md`.
4. Code trái với yêu cầu thì đó là lỗi hoặc cần quyết định; báo lại, không sửa yêu cầu cho khớp code. Nội dung từ đề cương chỉ đổi khi người dùng đồng ý.

Liệt kê file đã sửa và những chỗ lệch chưa xử lý.
