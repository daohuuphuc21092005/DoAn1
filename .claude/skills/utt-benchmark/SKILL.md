---
name: utt-benchmark
description: So sánh cấu hình embedding, truy hồi hoặc LLM trên cùng bộ câu hỏi.
argument-hint: "[các cấu hình cần so]"
disable-model-invocation: true
---

# Benchmark: $ARGUMENTS

1. Viết ra trước khi chạy: giả thuyết, các cấu hình, yếu tố duy nhất thay đổi, chỉ số quyết định, bộ câu hỏi, ước tính thời gian và RAM/VRAM.
2. **Dừng và chờ người dùng đồng ý.** Không tự tải mô hình, không tự chạy tác vụ nặng.
3. Chạy trên cùng kho, câu hỏi, quyền và máy. Bỏ lượt khởi động.
4. Báo cáo Recall@K, Precision@K, MRR hoặc nDCG chỉ khi bộ câu hỏi có nhãn phù hợp; nDCG cần nhãn mức độ liên quan. Thêm p50/p95, RAM và VRAM đỉnh khi đo được.
5. So theo từng câu, kèm khoảng tin cậy (skill `rag-evaluation`). Kết quả từ GPU phải đối chiếu với CPU.

Chỉ số chưa đo ghi "chưa đo".
