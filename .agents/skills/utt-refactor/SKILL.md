---
name: utt-refactor
description: Cải thiện cấu trúc code, giữ nguyên hành vi.
argument-hint: "[file hoặc module]"
disable-model-invocation: true
---

# Refactor: $ARGUMENTS

1. Chạy test của phạm vi này trước khi sửa và ghi lại kết quả. Không có test thì viết test ghi nhận hành vi hiện tại trước.
2. Nêu vấn đề cụ thể và các bước. Chạm nhiều module thì chờ duyệt.
3. Mỗi bước một loại thay đổi, chạy test sau từng bước. Giữ nguyên public API, định dạng dữ liệu, mã lỗi.
4. Thấy lỗi trong lúc refactor thì báo riêng, không sửa lẫn.

So sánh kết quả test trước và sau trong báo cáo.
