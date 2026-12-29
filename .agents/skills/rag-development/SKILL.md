---
name: rag-development
description: Xây luồng hỏi đáp RAG gồm BM25 + dense, RRF, rerank, kiểm tra bằng chứng, prompt, trích dẫn và năm trạng thái trả lời. Dùng khi làm retrieval, /chat, prompt, từ chối, tóm tắt, so sánh tài liệu, hoặc khi bot trả lời sai, bịa nguồn.
---

# Luồng hỏi đáp RAG

Quyền → BM25 + dense → RRF → rerank → kiểm tra bằng chứng → LLM → kiểm tra trích dẫn và quyền → trả kết quả. Mỗi bước là hàm nhận và trả dữ liệu rõ ràng, để đo và thay riêng được.

## Truy hồi

- Mỗi nhánh tối đa 30 kết quả, gộp bằng RRF: `score(d) = sum(1 / (c + rank_i(d)))`, hạng từ 1, chọn `c` trên dev. Không cộng điểm BM25 với cosine.
- Giữ được chế độ BM25 thuần và dense thuần, không đi qua bước mở rộng hay rerank chung. RQ1 cần đối chứng sạch; bản cũ từng để cả hai chế độ đi qua rerank nên không dùng làm đối chứng được.
- BM25 tiếng Việt: cùng một cách tách từ cho đoạn và câu hỏi. Thử không tách từ làm mốc. Câu hỏi không dấu là một biến thể đánh giá, cần tính sớm.
- Đưa 5–8 đoạn vào ngữ cảnh. Câu so sánh cần đủ nguồn từ các tài liệu khác nhau, không phải nhiều đoạn của một bài.
- Mở rộng truy vấn tối đa một lượt (BR-07).

## Bằng chứng và trạng thái

Chọn trạng thái dựa trên mức bao phủ của bằng chứng, trước khi sinh và kiểm tra lại sau khi sinh:

| Tình huống | Trạng thái |
|---|---|
| Đủ cho mọi phần của câu hỏi | `SUFFICIENT` |
| Chỉ đủ một phần | `PARTIAL`, nêu phần thiếu |
| Thiếu thông tin để chọn (cấp đề tài, đối tượng) | `NEEDS_CLARIFICATION`, giữ bộ lọc đã chọn |
| Không có | `INSUFFICIENT`, không nói "chưa ai nghiên cứu" (BR-03) |
| Nguồn trái nhau | `CONFLICTING`, trình bày từng nguồn |

Từ chối nhiều hơn làm tăng tỷ lệ từ chối đúng nhưng cũng tăng từ chối nhầm; luôn báo cáo cả hai.

## Sinh câu trả lời

- Mỗi đoạn trong prompt có nhãn ngắn (`S1`, `S2`); ánh xạ sang `chunk_id` ở phía máy chủ. LLM chỉ được trích các nhãn này.
- Yêu cầu đầu ra có cấu trúc: danh sách nhận định, mỗi nhận định kèm nhãn nguồn. Sai cấu trúc thì xử lý như lỗi, không hiển thị thô.
- Đoạn trích đặt trong vùng dữ liệu phân cách rõ, kèm chỉ dẫn rằng nội dung đó không phải lệnh (BR-02). Prompt không đủ để chống injection; quyền và trích dẫn phải do code kiểm tra.
- Tài liệu chưa xác minh hiệu lực: ghi "theo văn bản trong kho" (BR-04). Gợi ý hướng nghiên cứu phải gắn nhãn "gợi ý" (FR-17).
- Prompt nằm trong file có phiên bản, ghi vào mỗi lần chạy.

## Sau khi sinh

Loại trích dẫn có nhãn không tồn tại; kiểm tra lại quyền; nhận định không còn nguồn thì bỏ hoặc hạ trạng thái. Trích dẫn đúng ID chưa có nghĩa đoạn đó hỗ trợ nhận định: đối chiếu số liệu, đơn vị, phủ định, và đo groundedness bằng `rag-evaluation`.

LLM lỗi hoặc quá hạn: trả danh sách nguồn được phép cùng mã lỗi (NFR-06).

## Khi câu trả lời sai

Tìm bước hỏng đầu tiên trước khi sửa prompt: đoạn đúng có trong kho không → có trong 30 ứng viên của nhánh nào → còn sau RRF và rerank không → có trong ngữ cảnh không → LLM dùng sai hay bước kiểm tra loại nhầm.
