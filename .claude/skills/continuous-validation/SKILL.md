---
name: continuous-validation
description: Chọn và chạy các bước kiểm tra trước khi báo xong, commit hoặc qua mốc, và dựng CI. Dùng khi nói "kiểm tra lại", "chạy hết test", "đã xong chưa", "thiết lập CI", hoặc vừa đổi prompt, mô hình, chỉ mục.
---

# Kiểm chứng liên tục

Chỉ nói "xong" cho điều đã chạy và đã xem kết quả. Lệnh cụ thể nằm ở mục "Lệnh" của `CLAUDE.md`; nếu mục đó chưa có lệnh test, nói rõ là chưa có, đừng đoán.

## Đổi gì thì kiểm tra gì

| Thay đổi | Kiểm tra |
|---|---|
| Code bất kỳ | Lint, unit test liên quan, rồi toàn bộ unit test |
| Trích xuất, chia đoạn | Mẫu trang đối chiếu với PDF gốc; dựng lại chỉ mục; đánh giá truy hồi trên dev |
| Encoder, FAISS, BM25, RRF, reranker | Kiểm tra khớp chỉ mục; đánh giá truy hồi trên dev; độ trễ |
| Prompt, LLM, kiểm tra bằng chứng | Đánh giá câu trả lời trên dev, gồm từ chối đúng và từ chối nhầm; ca prompt injection |
| Quyền, cache, API | Toàn bộ test phân quyền; ca thu hồi quyền |
| Schema database | Migration trên database trống và trên bản có dữ liệu |
| Giao diện | Mở thật trên màn hình máy tính và điện thoại; mở đúng trang PDF |
| Hook, `policy.json`, settings | `python -m unittest discover -s .claude/hooks/tests` |
| Câu hỏi đánh giá | Script `rag-evaluation/scripts/validate_questions.py` |
| Tài liệu trong `Data/` | Script `data-quality-validation/scripts/inventory.py` |

Unit test qua không nói gì về chất lượng truy hồi hay câu trả lời; đổi prompt mà chỉ chạy unit test là chưa kiểm chứng.

## So với mốc

Mỗi lần đánh giá trên dev lưu kèm cấu hình và phiên bản (NFR-05), để lần sau so được. Khi chỉ số giảm, xem từng câu đổi kết quả. Với 100 câu, chênh một hai câu có thể chỉ là nhiễu.

Test chập chờn thì tìm nguyên nhân, không chạy lại đến khi qua. Trên máy này, nghi ngờ cả GPU.

## CI

Khi đã có mã nguồn: lint và unit test trên mỗi pull request, không cần `Data/`, mô hình hay khóa. Đánh giá RAG chạy trên máy có dữ liệu. Không đưa tài liệu hay câu test lên CI.

## Qua mốc M1–M8

Đối chiếu "Xong khi" của từng việc trong `doc/plan.md`, chạy một câu hỏi thật từ đầu đến cuối, làm theo README trên thư mục mới clone. Trước M6 kiểm tra cấu hình đóng băng đã có tag và tập test chưa bị dùng.

## Báo cáo

Lệnh đã chạy và kết quả; phần trượt kèm lỗi; phần chưa chạy và lý do.
