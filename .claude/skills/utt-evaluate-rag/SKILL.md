---
name: utt-evaluate-rag
description: Đánh giá truy hồi, câu trả lời và trích dẫn trên bộ câu hỏi.
argument-hint: "[file câu hỏi, mặc định dev]"
disable-model-invocation: true
---

# Đánh giá RAG: $ARGUMENTS

Theo skill `rag-evaluation`. Mặc định dùng `evaluation/questions/dev.jsonl`. Tập test chỉ chạy ở tuần 11 sau khi cấu hình đã có tag; được yêu cầu sớm hơn thì nêu hệ quả và chờ xác nhận.

1. Kiểm tra có đủ: pipeline chạy được, chỉ mục khớp phiên bản, bộ câu hỏi hợp lệ. Thiếu phần nào thì báo BLOCKED và dừng, không ước lượng kết quả.
2. Báo thời gian dự kiến trước khi chạy; Qwen3-4B trên CPU có thể mất hàng giờ cho 100 câu.
3. Đo: truy hồi; groundedness; trích dẫn đúng nguồn và đúng trang; từ chối đúng và từ chối nhầm; ca phân quyền.
4. Tách kết quả theo nhóm câu hỏi, câu tiếng Việt với nguồn tiếng Việt, câu tiếng Việt với nguồn tiếng Anh, và câu không có tài liệu.

Mỗi số kèm số câu, cấu hình, phiên bản. Phân tích lỗi theo bước hỏng đầu tiên.
