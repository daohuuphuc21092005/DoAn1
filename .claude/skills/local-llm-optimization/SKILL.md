---
name: local-llm-optimization
description: Chạy, đo LLM Qwen cục bộ và làm thí nghiệm QLoRA/SFT cho chatbot UTT trên máy 4 GB VRAM. Dùng khi cấu hình llama.cpp, quantization, context, fine-tune MD-01/MD-02, hoặc khi LLM chậm, hết bộ nhớ, ra chữ rác.
---

# LLM cục bộ

Đã chốt 28/12/2026: chatbot chạy cục bộ Qwen3-4B-Instruct-2507, không gọi API LLM bên ngoài (NFR-08). Giữ một interface nhỏ quanh LLM để thay mô hình và để test bằng LLM giả.

## Ba mô hình

| Mã | Mô hình | Vai trò | Tham số | Lưu ý từ thẻ mô hình |
|---|---|---|---|---|
| MD-01 | `Qwen/Qwen3-0.6B` | Baseline + QLoRA | 0,6B | **Mặc định bật suy nghĩ**: đặt `enable_thinking=False` ở cả baseline, huấn luyện và đánh giá |
| MD-02 | `Qwen/Qwen2.5-1.5B-Instruct` | QLoRA + SFT | 1,54B | Không có chế độ suy nghĩ; thẻ nêu đích danh tiếng Việt |
| MD-03 | `Qwen/Qwen3-4B-Instruct-2507` | LLM của chatbot | 4,0B | Chỉ có chế độ không suy nghĩ |

Cả ba dùng Apache-2.0. Thẻ của hai bản Qwen3 không nêu tên tiếng Việt, nên phải đo trên dev, không giả định. Transformers tối thiểu 4.51.0 cho Qwen3, 4.37.0 cho Qwen2.5.

- Thẻ Qwen3 khuyến nghị cho chế độ không suy nghĩ: temperature 0.7, top_p 0.8, top_k 20, min_p 0. Khi đánh giá phải cố định seed và ghi tham số đã dùng.
- Phục vụ MD-03 bằng llama.cpp với GGUF Q4_K_M (khoảng 2,5 GB, bản cộng đồng, ghi hash). Context 262.144 token trên thẻ không dùng được với RAM 16 GB; bắt đầu ở 2048 đến 4096.
- Dùng chat template có sẵn của mô hình, không tự ghép chuỗi.
- Không tự tải mô hình: nêu tên, dung lượng rồi chờ người dùng đồng ý.
- Làm MD-01 hoặc MD-02: đọc `references/qlora-sft.md` trước.

## Mốc đã đo ở bản cũ

Máy: GTX 1650 Max-Q 4 GB, RAM khoảng 16 GB. Cùng dòng mô hình với MD-03: Qwen3-4B Instruct Q4_K_M, llama.cpp, chạy CPU (`git show dc3af80:docs/reports/RAG_UPGRADE_REPORT.md`):

| Context | Token/s | RAM đỉnh |
|---|---|---|
| 4096 | 4,42 | 4.999 MiB |
| 2048 | 5,87 | 4.697 MiB |

Đây là số tham khảo cho bậc độ lớn, không phải kết quả của bản mới. Với tốc độ này, câu trả lời vài trăm token mất khoảng một phút, nên cần hiển thị dần và giới hạn độ dài.

GPU trên máy này từng tính sai qua cả Vulkan (ra chữ rác) và CUDA, chưa rõ nguyên nhân. Mặc định dùng CPU. Muốn thử lại GPU: chạy cùng bộ câu hỏi, temperature 0, qua pipeline thật chứ không chỉ gọi trực tiếp máy chủ, và so với CPU. Ở bản cũ, có cấu hình qua được phép thử gọi trực tiếp rồi hỏng khi chạy trong pipeline.

## Cách đo

- Cố định prompt, seed, độ dài đầu ra; bỏ lượt khởi động; lặp nhiều lượt và ghi trung vị cùng p95.
- Tách: thời gian đến token đầu, token/s, tổng thời gian, RAM/VRAM đỉnh. Ghi cắm sạc hay dùng pin và chương trình khác đang chạy.
- Chạy cùng encoder, reranker, PostgreSQL như lúc phục vụ; đo riêng LLM sẽ đánh giá thấp bộ nhớ cần.
- Đo chất lượng cùng lúc trên dev. Mô hình nhanh hơn nhưng sai trích dẫn thì không phải cải thiện.

## Thứ tự tối ưu

1. Giảm token đầu vào: ít đoạn hơn, đoạn ngắn hơn, prompt gọn.
2. Giới hạn token đầu ra và đặt timeout trả `MODEL_TIMEOUT`.
3. Tái sử dụng phần đầu prompt cố định bằng cache của máy chủ.
4. Số luồng CPU, kích thước lô.
5. Mô hình nhỏ hơn hoặc lượng tử hóa thấp hơn, kèm đo lại chất lượng.

Tham số thay đổi theo phiên bản llama.cpp: xem `--help` của đúng bản đang dùng. Ghim phiên bản llama.cpp, mô hình, hash tệp GGUF. Máy chủ LLM chỉ lắng nghe `127.0.0.1`.

## Không dùng API ngoài

Không thêm SDK hay địa chỉ của Gemini, OpenAI, Anthropic vào mã chatbot, kể cả làm phương án dự phòng khi LLM lỗi: lúc đó trả danh sách nguồn (NFR-06). `llama-server` có API dạng OpenAI ở `127.0.0.1`; dùng thư viện client với địa chỉ đó là chấp nhận được. Nghiệm thu bằng cách ngắt mạng rồi hỏi đáp.
