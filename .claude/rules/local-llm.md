---
paths:
  - "backend/**/*llm*"
  - "backend/**/*llm*/**"
  - "**/prompts/**"
  - "configs/**"
  - "deployment/**"
  - "training/**"
---

# LLM cục bộ

- Chatbot dùng `Qwen/Qwen3-4B-Instruct-2507` chạy cục bộ (MD-03). `Qwen/Qwen3-0.6B` (MD-01) và `Qwen/Qwen2.5-1.5B-Instruct` (MD-02) chỉ dùng cho thí nghiệm QLoRA. Đổi mô hình cần nhóm duyệt.
- Không gọi API LLM bên ngoài (Gemini, ChatGPT, Claude...), kể cả làm dự phòng. Máy chủ LLM chỉ nghe `127.0.0.1`.
- Giới hạn RAM 16 GB, VRAM 4 GB cho toàn hệ thống, gồm encoder, reranker, PostgreSQL.
- Không tự tải mô hình, huấn luyện hay chạy tác vụ dài; nêu dung lượng, thời gian rồi chờ đồng ý.
- Fine-tune chỉ trong MD-01, MD-02, chỉ trên mẫu đã duyệt từ nguồn có quyền huấn luyện, không dùng câu hay nguồn của dev và test. Adapter không vào chatbot khi chưa được duyệt.
- Ghi bộ nhớ đỉnh, độ trễ, số token đầu vào và đầu ra. Đầu vào vượt context phải được cắt có chủ đích và báo ra.
- Hết bộ nhớ hoặc quá giờ: trả `MODEL_TIMEOUT` hoặc `SERVICE_UNAVAILABLE` cùng danh sách nguồn được phép.
- Chỉ nói hỗ trợ GPU sau khi kết quả khớp với CPU trên cùng bộ câu.
- Chi tiết: skill `local-llm-optimization`; phần huấn luyện ở `references/qlora-sft.md` của skill đó.
