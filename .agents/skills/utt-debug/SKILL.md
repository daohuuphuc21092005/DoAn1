---
name: utt-debug
description: Tái hiện lỗi, tìm nguyên nhân gốc, sửa tối thiểu.
argument-hint: "[mô tả lỗi]"
disable-model-invocation: true
---

# Gỡ lỗi: $ARGUMENTS

1. Tái hiện bằng lệnh hoặc test nhỏ nhất. Không tái hiện được thì nói rõ đã thử gì và cần thêm thông tin gì.
2. Tìm bước hỏng đầu tiên. Với câu trả lời RAG sai, theo mục "Khi câu trả lời sai" của skill `rag-development`. Trên máy phát triển, kết quả bất thường từ GPU cần thử lại bằng CPU.
3. Nêu nguyên nhân gốc kèm bằng chứng. Mới là giả thuyết thì gọi là giả thuyết.
4. Sửa tối thiểu. Thêm test hồi quy: thất bại trước khi sửa, đạt sau khi sửa.
5. Chạy lại test liên quan.

Không nuốt lỗi bằng `except` rộng, không nới test hay tắt kiểm tra quyền để hết lỗi.
