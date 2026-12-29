# Kế hoạch 12 tuần

Phân công: **TV1** dữ liệu, **TV2** truy hồi/RAG, **TV3** backend/triển khai, **TV4** giao diện/đánh giá.
Giả định: bắt đầu từ đầu, đủ 4 người. Ký hiệu **(+)** là điều chỉnh so với đề cương.

## Điều chỉnh so với đề cương

1. **(+)** Dựng luồng end-to-end mỏng (khoảng 20 tài liệu) ở tuần 2-3, không đợi tuần 7.
2. **(+)** Soạn câu hỏi từ tuần 2 đến tuần 4. Đề cương dồn OCR, chia đoạn và 300 câu vào tuần 3. **M1 lùi phần khóa dev/test sang cuối tuần 4**, riêng 150 câu dev cần xong ở tuần 3.
3. **(+)** Trường quyền và lọc quyền có từ đầu; tuần 9 chỉ hoàn thiện và thử phá.
4. **(+)** UI tối thiểu có từ tuần 7 để đạt M4.
5. **(+)** Thêm ba thí nghiệm mô hình MD-01 đến MD-03 (`project.md` mục 3). MD-01, MD-02 chạy bên cạnh, không chặn mốc nào. Tuần đề xuất cho chúng **[Cần xác nhận]**, cũng như người phụ trách, vì TV2 đã kín việc từ tuần 4 đến tuần 8.
6. **(+)** Thêm CN-06 (quản lý dự án) và CN-07 (thiết kế khảo sát) theo danh sách chức năng ở `project.md` mục 4; giảng viên đã đồng ý thêm hai chức năng này. Tuần 6 và tuần 8 là đề xuất, vì TV3, TV4 chưa có việc ở hai tuần đó; không chặn mốc nào.
7. **(+)** Thêm đầu việc cho CN-03, CN-04, CN-05 ở tuần 9. Các yêu cầu này là bắt buộc nhưng trước đây chưa có trong kế hoạch.

Cần giảng viên hướng dẫn đồng ý trước khi áp dụng.

## Tuần 1: Yêu cầu và khả thi
- [ ] (Cả nhóm) Chốt tác vụ, phạm vi, tiêu chí chấm. *Xong khi: giảng viên duyệt project.md, requirements.md.*
- [ ] (TV1) Xác nhận quyền dùng, chia sẻ và huấn luyện trên dữ liệu. *Xong khi: có câu trả lời bằng văn bản.*
- [ ] (TV2) Đo embedding, reranker và Qwen3-4B-Instruct-2507 chạy cục bộ trên máy thật (MD-03). *Xong khi: có bảng RAM, VRAM, token/s, thời gian, và nhận xét chất lượng trên vài câu tiếng Việt.*
- [ ] (+) (Cần phân công) Chạy thử QLoRA bằng dữ liệu giả cho Qwen3-0.6B và Qwen2.5-1.5B-Instruct. *Xong khi: có VRAM đỉnh ở độ dài mẫu dự kiến, adapter lưu và nạp lại được, kết quả GPU khớp CPU.*
- [ ] (TV3) Tạo repo, môi trường, `.env.example`, lint, pytest. *Xong khi: máy khác clone và chạy được theo README.*
- [ ] (TV4) Khảo sát nhu cầu. *Xong khi: có danh sách tác vụ ưu tiên.*

## Tuần 2: Dữ liệu và khung sườn
- [x] (TV1) Kiểm kê 3.557 tệp, tạo ID, hash, phát hiện trùng. *Xong khi: số lượng đối chiếu khớp, gồm cả đường dẫn dài.* Đạt 29/12/2026: 3.557 tệp trên đĩa trùng khớp với danh sách trong kho, gồm 11 tệp có đường dẫn từ 260 ký tự; không có tệp trùng nội dung, không có tệp hỏng.
- [ ] (TV1) Chọn tối đa 584 ứng viên; thử OCR trên mẫu scan. *Xong khi: có danh sách và tỷ lệ lỗi mẫu.*
- [ ] (TV3) Schema PostgreSQL có `access_policy`. *Xong khi: migration chạy được.*
- [x] (+) (TV2, TV3) 20 tài liệu → chunk → BM25 → `/chat` trả nguồn. *Xong khi: hỏi một câu, nhận đúng tên tệp và trang.* Đạt 28/12/2026 trên 50 tài liệu: 48/48 đoạn trích của 6 câu hỏi thử nằm đúng trang PDF. Cùng ngày mở rộng kho thử lên 1.000 tài liệu.
- [ ] (+) (TV4) Mẫu câu hỏi và hướng dẫn gán nhãn. *Xong khi: hai người gán thử 20 câu và đối chiếu.*

## Tuần 3: Xử lý nguồn ưu tiên
- [ ] (TV1) Trích xuất/OCR, kiểm duyệt, chia đoạn. *Xong khi: có corpus v1 và thống kê đạt/lỗi.*
- [ ] (TV1, TV4) Soạn 150 câu dev. *Xong khi: đã kiểm duyệt, `gold_evidence` theo trang/mục.*

**M1:** danh mục và nguồn ưu tiên sẵn sàng.

## Tuần 4: BM25 và công cụ chấm
- [ ] (TV2) BM25 trên corpus v1, thử tách từ. *Xong khi: chạy được 150 câu dev.*
- [ ] (TV4) Script chấm Hit@10, coverage, MRR@10. *Xong khi: có unit test trên ví dụ tính tay.*
- [ ] (TV1, TV4) Hoàn thành 200 câu test. *Xong khi: chia theo nhóm nguồn và đóng băng.*

- [ ] (+) (Cần phân công) Tập SFT cho MD-01, MD-02, chỉ từ nguồn được phép huấn luyện. *Xong khi: người duyệt từng mẫu, chia train/validation theo nguồn, không trùng nguồn hay câu với dev và test.*

**M2:** BM25 và quy trình chấm chạy được.

## Tuần 5: Dense retrieval
- [ ] (TV2) Embedding, chỉ mục FAISS, truy vấn Việt-Anh. *Xong khi: có kết quả đối chứng với BM25.*
- [ ] (TV3) Lọc quyền trong cả hai nhánh. *Xong khi: test tài liệu bị cấm không bao giờ được trả về.*

## Tuần 6: Hybrid và rerank
- [ ] (TV2) RRF, reranker, thử chunk size và top-k (EXP-01, EXP-02). *Xong khi: bảng so sánh chất lượng và độ trễ, cấu hình được chọn.*
- [ ] (+) (TV3, TV4) Quản lý dự án, CN-06. *Xong khi: đạt FR-30 đến FR-32, có test người khác không đọc được đề tài.*

**M3:** kết quả BM25/dense/hybrid/reranker trên dev.

## Tuần 7: Sinh câu trả lời
- [ ] (TV2) Prompt, LLM, liên kết nhận định-nguồn.
- [x] (TV3) `CitationValidation`. *Xong khi: trích dẫn bịa hoặc ngoài quyền bị chặn, có test.* Đạt 28/12/2026: `tests/test_generation.py` và `tests/test_chat.py` có trường hợp câu chép không có trong nguồn, số liệu lệch, nguồn người hỏi không được xem, và quyền bị rút giữa lúc mô hình đang viết.
- [ ] (+) (TV4) UI hỏi đáp và mở trang PDF.

**M4:** hỏi → truy hồi → trả lời → mở đúng trang.

## Tuần 8: Thiếu căn cứ
- [ ] (TV2) Năm trạng thái trả lời, từ chối, mâu thuẫn, nhiều lượt (EXP-03, EXP-04). *Xong khi: đo được cả từ chối đúng và từ chối nhầm trên dev.*
- [ ] (+) (TV3, TV4) Thiết kế khảo sát, CN-07. *Xong khi: đạt FR-33 đến FR-35, tắt LLM vẫn soạn và xuất được bảng hỏi.*

## Tuần 9: Backend hoàn chỉnh
- [ ] (TV3) API còn lại, job, logging, cache. *Xong khi: đúng mã lỗi khi LLM timeout hoặc chỉ mục chưa sẵn sàng.*
- [ ] (+) (TV2) Đọc và phân tích tài liệu, tra cứu quy định, xây dựng đề tài (CN-03, CN-04, CN-05). *Xong khi: đạt FR-13, 14, 17, 18, 19 trên câu dev tương ứng.*
- [ ] (TV3, TV4) Thử phân quyền, tài liệu chứa prompt injection (EXP-06).

- [ ] (+) (Cần phân công) Huấn luyện MD-01, MD-02 và so trước/sau trên dev. *Xong khi: có cấu hình, seed, loss train/validation, kết quả mô hình gốc và mô hình có adapter trên cùng prompt, cùng bằng chứng.*

**M5:** xử lý thiếu căn cứ, phân quyền, lỗi dịch vụ.

## Tuần 10: Giao diện và đóng băng
- [ ] (TV4) Đủ 4 màn hình của đề cương, lối vào cho 7 chức năng, chức năng quản trị tối thiểu.
- [ ] (TV4) Thử người dùng 12-20 người (EXP-08). *Tuyển người từ tuần 7.*
- [ ] (Cả nhóm) Sửa lỗi dev, đóng băng cấu hình. *Xong khi: có Git tag.*

**M6:** khóa cấu hình.

## Tuần 11: Đánh giá cuối
- [ ] (TV2, TV4) Chạy test cho cấu hình cuối và đối chứng mạnh nhất; chấm mù, chấm chéo ≥ 20%.
- [ ] (TV3) Đo p50/p95, lỗi, RAM/VRAM (EXP-07).
- [ ] (TV2) Biến thể: không dấu, lỗi chính tả, OCR (EXP-05).
- [ ] (Cả nhóm) Phân tích lỗi, nêu khoảng bất định.

**M7:** kết quả và phân tích lỗi truy vết được.

## Tuần 12: Bàn giao
- [ ] (TV3) Docker Compose, thử backup/restore. *Xong khi: dựng lại được trên máy sạch.*
- [ ] (Cả nhóm) Báo cáo, hướng dẫn, video, slide.

**M8:** bàn giao.

## Kiểm thử và Git
- Unit test: chunking, RRF, metric, kiểm tra trích dẫn, lọc quyền.
- Integration test: nạp một tệp → hỏi → mở bằng chứng.
- Mỗi task một branch hoặc commit; tag ở mỗi milestone.

## Lưu ý khi đọc kết quả
Tập test chỉ có 26 câu thiếu nguồn và 20 câu phân quyền, nên khoảng bất định lớn. Đạt ngưỡng 0,80 trên 26 câu chưa đủ để kết luận chắc.

## Prompt bắt đầu tuần 1 (dán vào Claude Code)

```
Read docs/project.md, docs/requirements.md, docs/architecture.md and docs/plan.md.
Task: set up the repository skeleton for week 1 only.
- Folders as in architecture.md section 9.
- FastAPI app with a /health endpoint, config from environment variables, .env.example.
- ruff, pytest, .gitignore (exclude data, indexes, logs, secrets), README for Windows + WSL2.
Constraints: no retrieval or LLM code yet. Propose the file list and wait for my approval before writing.
Done when: a fresh clone runs the server and pytest passes by following the README.
```
