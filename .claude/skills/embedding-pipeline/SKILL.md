---
name: embedding-pipeline
description: Chọn encoder, tạo embedding theo lô và ghi phiên bản cho truy hồi Việt–Anh. Dùng khi làm dense retrieval, đổi mô hình embedding, so sánh bge-m3 với e5, hoặc khi embedding chậm, hết VRAM, cho kết quả lạ.
---

# Tạo embedding

Lưu trữ và tìm kiếm vector thuộc `vector-database`; skill này dừng ở mảng vector đã kiểm tra.

## Chọn encoder

Ứng viên: `BAAI/bge-m3`, `intfloat/multilingual-e5-base`. So trên cùng tập đoạn và 100 câu dev, gồm riêng nhóm câu hỏi tiếng Việt cần nguồn tiếng Anh. Đọc model card trước khi dùng:

- Tiền tố: dòng e5 cần `query: ` và `passage: `. Quên tiền tố làm giảm chất lượng mà không báo lỗi.
- `max_seq_length`: e5 giới hạn 512 token. Đếm số đoạn bị cắt và báo cáo.
- Chuẩn hóa L2 cho cả đoạn và câu hỏi khi dùng tích vô hướng.

Ghim revision của mô hình.

## GPU

GTX 1650 Max-Q trên máy này từng tính sai thất thường ở `float32` qua CUDA, nguyên nhân chưa rõ. Lỗi không làm chương trình dừng, nên nếu dùng GPU:

1. Tính lại một mẫu ngẫu nhiên trên CPU, so cosine từng cặp, xem cả giá trị thấp nhất chứ không chỉ trung bình.
2. Nếu mẫu lệch thì bỏ cả mẻ đó.
3. Mã hóa câu hỏi khi phục vụ nên chạy CPU: mỗi lần một câu ngắn, và không có bước đối chiếu.

VRAM 4 GB: lô nhỏ, sắp đoạn theo độ dài, không nạp cùng lúc với reranker hay LLM. Đưa dữ liệu lên Colab/Kaggle cần xác nhận quyền trước.

## Chạy mẻ lớn

- Đo tốc độ trên vài trăm đoạn rồi ước lượng tổng thời gian trước khi chạy hết.
- Ghi kết quả theo lô để chạy tiếp được; khóa theo hash nội dung đoạn cộng phiên bản encoder, để đoạn không đổi thì không tính lại.
- Chỉ xử lý đoạn đã duyệt và được phép lập chỉ mục.

## Kiểm tra đầu ra

Số vector bằng số đoạn; đúng số chiều; không NaN/Inf; độ dài xấp xỉ 1 sau chuẩn hóa; không có nhiều đoạn khác nhau trùng vector. Thử vài câu biết trước đáp án.

Ghi manifest: `encoder_id`, revision, tiền tố, `max_seq_length`, số chiều, kiểu số, thiết bị, `corpus_version`, phiên bản chia đoạn, phiên bản thư viện. Đổi bất kỳ mục nào ảnh hưởng đến vector thì lập bộ mới, không trộn với bộ cũ.
