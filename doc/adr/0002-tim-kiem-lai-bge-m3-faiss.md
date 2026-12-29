# ADR 0002: Tìm kiếm lai bằng BM25, bge-m3 và FAISS

Ngày 28/12/2026, đo lại trên kho đầy đủ ngày 30/12/2026. Trạng thái: đang dùng. Encoder do người dùng chọn.

## Bối cảnh

BM25 chỉ khớp từ khóa, nên câu hỏi tiếng Việt không tìm được bài tiếng Anh (FR-10). Kho thử có 564 trên 1.000 tài liệu là tiếng Anh.

## So sánh

48 câu hỏi tiếng Việt trong `evaluation/pilot_questions.jsonl`, tìm trong 2.798 đoạn của đúng 48 tài liệu đích. Mỗi ô là tỷ lệ câu có tài liệu đúng trong 8 đoạn đầu, rồi MRR.

| Cách tìm | 32 câu cần nguồn tiếng Anh | 16 câu cần nguồn tiếng Việt |
|---|---|---|
| BM25 | 0% / 0,000 | 100% / 0,969 |
| e5-base, dense | 50,0% / 0,352 | 100% / 1,000 |
| e5-base, RRF gộp chung | 31,2% / 0,105 | 100% / 1,000 |
| e5-base, RRF từng ngôn ngữ | 90,6% / 0,583 | 100% / 1,000 |
| bge-m3, dense | 100% / 0,944 | 100% / 1,000 |
| bge-m3, RRF gộp chung | 96,9% / 0,514 | 100% / 1,000 |
| **bge-m3, RRF từng ngôn ngữ** | **100% / 0,873** | **100% / 1,000** |

Giới hạn của phép thử: câu hỏi do AI viết từ tiêu đề, chưa có người duyệt, mỗi câu chỉ ghi một tài liệu đúng, và 48 tài liệu là kho rất nhỏ nên dễ hơn thực tế. Đây không phải kết quả trên bộ dev.

### Trên kho 1.005 tài liệu

Cùng 48 câu, tìm trong cả kho `corpus-38aa386c93fe` (1.005 tài liệu, 53.802 đoạn), bge-m3, ngày 28/12/2026:

| Cách tìm | 32 câu cần nguồn tiếng Anh | 16 câu cần nguồn tiếng Việt |
|---|---|---|
| BM25 | 0% / 0,000 | 93,8% / 0,790 |
| Dense | 90,6% / 0,633 | 93,8% / 0,938 |
| RRF gộp chung | 65,6% / 0,339 | 93,8% / 0,859 |
| RRF từng ngôn ngữ, bản đầu | 87,5% / 0,402 | 93,8% / 0,842 |
| **RRF từng ngôn ngữ, hỏi tiếng Việt thì nguồn tiếng Anh chỉ theo nghĩa (đang dùng)** | **90,6% / 0,622** | **93,8% / 0,842** |

Với 10 câu tự soạn về quy định, trang đúng ghi trước theo ảnh trang gốc: BM25 đưa đúng trang lên đầu ở 7 câu, cách đang dùng 8 câu; cả hai đều có đúng trang trong 3 đoạn đầu ở 10/10 câu.

**Lỗi đã sửa.** Ở bản đầu, khi hỏi bằng tiếng Việt, BM25 trong nhóm tài liệu tiếng Anh đưa lên những đoạn tình cờ trùng chữ. Hỏi "Dùng học sâu để phát hiện vết nứt mặt đường như thế nào?" thì đoạn đầu tiên là câu hỏi mẫu tiếng Việt trong một bài tiếng Anh về COVID-19. Nay câu hỏi tiếng Việt chỉ dùng BM25 ở nhóm tiếng Việt. Câu không có dấu (mã hiệu, thuật ngữ, câu tiếng Anh) vẫn dùng BM25 ở cả hai nhóm. Đổi lại, thuật ngữ tiếng Anh nằm trong câu hỏi tiếng Việt không còn được khớp từng chữ với nguồn tiếng Anh.

Phương án này chọn trên chính 48 câu thử vì khi đó chưa có bộ dev; số đo trên bộ dev ở cuối phần này.

### Trên kho đầy đủ 3.557 tài liệu

Cùng 48 câu, kho `corpus-55cb61007d39` (171.525 đoạn, 2.092 tài liệu tiếng Anh, 1.465 tiếng Việt), ngày 30/12/2026:

| Cách tìm | 32 câu cần nguồn tiếng Anh | 16 câu cần nguồn tiếng Việt |
|---|---|---|
| BM25 | 0% / 0,000 | 87,5% / 0,775 |
| Dense | 84,4% / 0,563 | 93,8% / 0,938 |
| RRF gộp chung | 59,4% / 0,293 | 93,8% / 0,859 |
| **RRF từng ngôn ngữ (đang dùng)** | **87,5% / 0,560** | **93,8% / 0,842** |

Kho lớn gấp ba thì mất thêm 1 trong 32 câu cần nguồn tiếng Anh; nguồn tiếng Việt giữ nguyên. Trong 4 đoạn đầu, phần mô hình được đọc, có đúng tài liệu ở 38/48 câu (kho 1.005 tài liệu: 40/48). 10 câu quy định vẫn có đúng trang trong 3 đoạn đầu ở 10/10 câu.

### Trên bộ dev

150 câu ở `evaluation/questions/dev.jsonl`, do AI soạn, **chưa có người duyệt**, nên số dưới đây là tạm thời. Đo ngày 30/12/2026 trên kho đầy đủ, với 120 câu có ghi trang nguồn. "Đúng trang" là có ít nhất một trang nguồn đã ghi trong số các đoạn đầu:

| Cách tìm | Đúng trang, 4 đoạn | Đúng trang, 8 đoạn | Đúng tài liệu, 4 đoạn | Đúng tài liệu, 8 đoạn |
|---|---|---|---|---|
| Chỉ BM25 nhóm tiếng Việt | 55 | 63 | 79 | 83 |
| Chỉ dense, không ngưỡng | **71** | **85** | 105 | 108 |
| RRF từng ngôn ngữ, ngưỡng 0,54 (đang dùng) | 68 | 80 | **108** | **113** |

- Tìm đúng tài liệu khá tốt (113/120), tìm đúng trang trong tài liệu đó còn yếu (80/120).
- Dense một mình đưa đúng trang lên nhiều hơn cách đang dùng 3–5 câu. Chênh lệch nhỏ và câu hỏi chưa được duyệt nên chưa đổi; cần xem lại ở RQ1.
- Câu tổng hợp cần nhiều nguồn là yếu nhất: 34 câu thì 12 câu có một trang đúng và chỉ 2 câu có đủ mọi trang trong 8 đoạn đầu.

| Trên máy phát triển (GTX 1650 Max-Q 4 GB, 6 nhân CPU) | e5-base | bge-m3 |
|---|---|---|
| Tạo vector bằng GPU, float32 | khoảng 15-22 đoạn/giây | khoảng 4-5 đoạn/giây |
| Tạo vector bằng CPU | 5,1 đoạn/giây | 1,15 đoạn/giây |
| Mã hóa một câu hỏi bằng CPU | 24 ms | 84 ms |
| Tệp mô hình | 1,1 GB | 2,2 GB |

## Quyết định

- Encoder `BAAI/bge-m3`, ghim revision, vector 1.024 chiều đã chuẩn hóa, token đầu làm vector đoạn, không tiền tố.
- FAISS `IndexFlatIP`: tìm chính xác. Với 53.422 đoạn, cả hai nhánh cùng bước gộp mất khoảng 100 ms (đo bằng vector ngẫu nhiên).
- Xếp hạng BM25 và dense bằng RRF riêng từng ngôn ngữ, rồi xen kẽ. Hỏi bằng tiếng Việt thì nhóm tiếng Anh chỉ dùng dense. Khi gộp chung, nhánh BM25 chỉ có đoạn tiếng Việt và đẩy nguồn tiếng Anh xuống.
- Chia đoạn theo cả số từ (220) lẫn số token (500). Trước đó 3,4% đoạn vượt 512 token.
- Tạo vector bằng GPU float32, mỗi mẻ 512 đoạn đối chiếu 8 đoạn với CPU; lệch thì bỏ cả mẻ. Mã hóa câu hỏi luôn chạy CPU.
- Thiếu mô hình hoặc chỉ mục thì báo `INDEX_NOT_READY`, không tự hạ xuống BM25. Muốn chỉ dùng BM25 phải đặt `UTT_RETRIEVAL_MODE=bm25`.

## Hệ quả

- **Bộ nhớ.** Với kho đầy đủ, máy chủ web sẵn sàng sau 40–50 giây, dùng khoảng 3,0 GB RAM (đỉnh 3,6 GB) và xin cấp phát 5,0 GB. Chạy cùng mô hình viết câu trả lời (3,1 GB), máy 16 GB đang mở trình duyệt và vài chương trình khác còn trống khoảng 1,5 GB.
- **FAISS chỉ chạy một luồng** (`retrieval/dense.py`). Để mặc định, nó xin sẵn gần 3 GB cho 12 luồng dù mỗi lần chỉ tìm một câu; lần đầu bật cùng mô hình, cả máy chỉ còn cấp phát thêm được 1 GB. Kết quả tìm không đổi.
- Trên kho 1.005 tài liệu, `/chat` mất 231 ms (trung vị), 261 ms (p95) với 144 lượt hỏi nối tiếp, chưa có LLM. Câu đầu tiên sau khi khởi động mất 1,4 giây.
- **Tạo vector cho kho đầy đủ:** 104.912 đoạn chưa có vector mất 8,4 giờ GPU (3–4 đoạn/giây, máy nóng dần thì chậm lại), rồi 36 phút đối chiếu với CPU. Máy bị tắt hai lần giữa chừng, chạy lại là làm tiếp. Không mẻ nào lệch CPU, không đoạn nào bị cắt; 60 đoạn ngẫu nhiên tính lại trên CPU có cosine 1,000000.
- BM25 giữ danh sách đoạn của từng từ trong mảng NumPy. Với 170.661 đoạn: 0,2 GB RAM thay vì 0,8 GB, một câu hỏi 21 ms thay vì 490 ms (trung vị 20 câu), và 600 kết quả đối chiếu giống hệt bản dùng dict cả điểm lẫn thứ tự.
- Float16 khi tạo vector trên GPU này chậm hơn float32 khoảng 4 lần, chưa rõ nguyên nhân; không dùng.
- Lưu chỉ mục FAISS ở độ chính xác một nửa giảm được nửa bộ nhớ của chỉ mục và giữ 99,93% kết quả trong 30 đoạn đầu, nhưng mỗi lần tìm mất 143 ms thay vì 17 ms. Chưa dùng; để dành khi thiếu RAM.
- Mã hóa câu hỏi bằng bge-m3 ở độ chính xác một nửa trên CPU: vector gần như y hệt (205 câu, cosine thấp nhất 0,999998), xin cấp phát ít hơn khoảng 0,85 GB nhưng một câu mất 387 ms thay vì 108 ms và lúc nạp lại cần nhiều bộ nhớ hơn. Chưa dùng.
- Dense luôn trả về đoạn gần nhất, kể cả với câu ngoài phạm vi ("Cách nấu phở bò"). Đoạn xa nghĩa bị bỏ theo ngưỡng ở ADR 0005.
- Xen kẽ dành một nửa số vị trí cho mỗi ngôn ngữ, kể cả khi một bên chỉ liên quan ít. Reranker ở tuần 6 là chỗ để sửa.
- Đổi encoder, cách chia đoạn hay nội dung kho thì chạy lại `ingestion.embed`.
