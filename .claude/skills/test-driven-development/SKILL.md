---
name: test-driven-development
description: Viết test trước cho logic của chatbot UTT như chia đoạn, RRF, metric, lọc quyền, kiểm tra trích dẫn, API. Dùng khi thêm hoặc sửa logic, sửa lỗi, hoặc khi nói "viết test", "TDD", "test phân quyền".
---

# Phát triển theo test

Vòng lặp: viết test nêu hành vi mong muốn, chạy để thấy nó **trượt đúng lý do**, viết code vừa đủ, chạy lại, dọn code. Khi sửa lỗi, test đầu tiên phải tái hiện lỗi.

## Nơi bắt buộc có unit test

| Phần | Trường hợp cần có |
|---|---|
| Chia đoạn | Vị trí trang đúng, overlap, trang rỗng, đoạn dài hơn giới hạn encoder, dấu tiếng Việt giữ nguyên |
| RRF | Thứ hạng tính tay, tài liệu chỉ có ở một nhánh, trùng lặp, đồng điểm cho kết quả ổn định |
| Metric | Hit@10, coverage, MRR@10 trên ví dụ tính tay; câu không có gold evidence; danh sách rỗng |
| Kiểm tra trích dẫn | `chunk_id` bịa, có thật nhưng ngoài quyền, có thật nhưng không nằm trong ngữ cảnh đã cấp |
| Lọc quyền | Người không có quyền không thấy gì, ở cả BM25, dense, cache, endpoint mở bằng chứng |

Với metric, tính tay kết quả rồi ghi vào test. Lấy số từ chính hàm đang kiểm tra thì test không chứng minh được gì.

## Lọc quyền

Dùng kho nhỏ, trong đó tài liệu bị cấm là kết quả **khớp nhất** với câu hỏi. Nếu nó chỉ khớp vừa phải, test vẫn qua khi bộ lọc hỏng. Kiểm tra cả nội dung, tên nguồn và thông báo lỗi. Thêm ca thu hồi quyền rồi hỏi lại, để bắt lỗi cache.

## Tách mô hình khỏi unit test

- LLM, encoder, reranker nằm sau interface; unit test dùng bản giả trả kết quả cố định.
- Test cần mô hình, PostgreSQL hoặc `Data/` thật gắn marker riêng, không chạy mặc định.
- Dữ liệu mẫu là file nhỏ tự tạo. Không chép PDF từ `Data/` vào thư mục test.
- Không so sánh nguyên văn câu trả lời của LLM; kiểm tra trạng thái, trích dẫn, cấu trúc. Chất lượng câu trả lời đo bằng `rag-evaluation`.

Test trượt thì sửa nguyên nhân. Không nới assertion hay bỏ qua test để qua bước.
