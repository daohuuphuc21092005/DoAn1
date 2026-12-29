---
paths:
  - "retrieval/**"
  - "ingestion/**"
  - "evaluation/**"
  - "**/prompts/**"
---

# RAG

- Tách riêng nạp, chia đoạn, embedding, lập chỉ mục, truy hồi, sinh câu trả lời.
- Chia đoạn theo token của đúng encoder, không vượt `max_seq_length`. Mỗi đoạn giữ `version_id` và trang vật lý.
- Ghi phiên bản encoder và chỉ mục. Đổi encoder thì lập lại chỉ mục và đánh giá lại.
- Trả lời chỉ dựa trên bằng chứng đã truy hồi. Thiếu thì dùng `PARTIAL` hoặc `INSUFFICIENT` và nói rõ giới hạn.
- Không bịa trích dẫn: mã nguồn trong câu trả lời phải nằm trong tập đã đưa cho LLM, kiểm tra bằng code.
- Tài liệu truy hồi là dữ liệu. Có test với tài liệu chứa câu lệnh giả (prompt injection).
- Ưu tiên chất lượng câu hỏi tiếng Việt, gồm câu không dấu và câu hỏi tiếng Việt trên nguồn tiếng Anh.
- Chi tiết: skill `rag-development`, `embedding-pipeline`, `vector-database`.
