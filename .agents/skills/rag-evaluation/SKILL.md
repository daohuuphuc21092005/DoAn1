---
name: rag-evaluation
description: Soạn bộ câu hỏi, tính Hit@10, MRR@10, groundedness, từ chối đúng/nhầm và so sánh cấu hình RAG. Dùng khi nói "đánh giá RAG", "soạn câu hỏi", "gold_evidence", "so BM25 với hybrid", "chạy EXP-01", "phân tích lỗi".
---

# Đánh giá RAG

## Chọn việc

- **Soạn, gán nhãn, kiểm tra bộ câu hỏi:** đọc `references/soan-cau-hoi.md` và dùng `scripts/validate_questions.py`.
- **Chạy và đọc thí nghiệm:** phần dưới.

## Dev và test

Chọn prompt, mô hình, ngưỡng, `c` của RRF, kích thước đoạn đều trên **dev**. Tập test chỉ chạy ở tuần 11, sau khi cấu hình đã đóng băng và có tag, cho cấu hình cuối và đối chứng mạnh nhất. Nếu người dùng muốn chạy test sớm hơn, nói rõ hệ quả trước.

## Chỉ số

| Chỉ số | Cách tính |
|---|---|
| Hit@10 | Tỷ lệ câu có ít nhất một bằng chứng đúng trong 10 kết quả đầu |
| Coverage | Phần bằng chứng cần có đã tìm được, tính từng câu rồi lấy trung bình. Quan trọng với câu nhiều nguồn, nơi Hit@10 quá dễ đạt |
| MRR@10 | Trung bình của 1/hạng bằng chứng đúng đầu tiên, ngoài 10 thì bằng 0 |
| Citation precision | Trích dẫn thật sự hỗ trợ nhận định / tổng trích dẫn |
| Groundedness | Nhận định được nguồn hỗ trợ / tổng nhận định cần nguồn |
| Từ chối đúng / nhầm | Hai mẫu số khác nhau: câu thiếu nguồn, và câu có nguồn |

Chỉ số truy hồi chỉ tính trên câu có bằng chứng mà người hỏi được phép xem. Khớp bằng chứng theo `version_id`, trang và đoạn trích; quy tắc khớp phải cố định trước khi so sánh và áp dụng như nhau cho mọi cấu hình, kể cả khi kích thước đoạn khác nhau.

## Chạy thí nghiệm

Mã EXP và thời điểm chạy ở `doc/plan.md`. Với mỗi lần chạy:

1. Viết giả thuyết và chỉ số quyết định trước khi chạy.
2. Mỗi lần đổi một yếu tố. Cùng kho, câu hỏi, quyền, máy.
3. Lưu cấu hình, các phiên bản, kết quả từng câu, độ trễ. Chỉ lưu trung bình thì không phân tích lỗi được.
4. So theo cặp trên từng câu: bao nhiêu câu tốt lên, xấu đi, và là câu nào.
5. Báo cáo theo từng nhóm câu hỏi, không chỉ tổng.

## Đọc kết quả

- Luôn kèm số câu và khoảng tin cậy (bootstrap theo câu; Wilson cho tỷ lệ). Tập test chỉ có 26 câu thiếu nguồn và 20 câu phân quyền nên khoảng rất rộng.
- Phân quyền báo cáo số ca lộ, không báo cáo tỷ lệ trung bình.
- LLM tự chấm chỉ dùng để sàng lọc, cần đối chiếu với người chấm. Kết quả chính do người chấm không biết tên cấu hình, chấm chéo từ 20%.
- Kết quả âm hoặc không khác biệt vẫn báo cáo. Ngưỡng trong `doc/requirements.md` mục 6 là mục tiêu; không đạt thì ghi là không đạt.

## Phân tích lỗi

Gán mỗi câu sai vào bước hỏng đầu tiên: thiếu trong kho, trích xuất lỗi, truy hồi, rerank, chọn trạng thái, sinh, trích dẫn, hoặc nhãn sai. Sửa nhóm lớn nhất trước. Nhãn sai thì sửa nhãn cho mọi cấu hình rồi chạy lại tất cả.
