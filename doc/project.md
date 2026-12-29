# Chatbot hỗ trợ nghiên cứu khoa học UTT

> Nguồn: đề cương dự án. Mục gắn **[Đề xuất thêm]** hoặc **[Cần xác nhận]** không có trong đề cương.

## 1. Thông tin chung

| Mục | Nội dung |
|---|---|
| Đề tài | Nghiên cứu, xây dựng chatbot hỗ trợ tra cứu và khai thác tài liệu NCKH bằng Retrieval-Augmented Generation (RAG) |
| Đơn vị | Trường Đại học Công nghệ Giao thông vận tải (UTT) |
| Thời gian | 12 tuần |
| Nhân lực | 4 sinh viên + giảng viên hướng dẫn |
| Sản phẩm | Prototype web trên kho tài liệu người dùng cung cấp |

## 2. Bài toán

Sinh viên và giảng viên cần tìm tài liệu, hiểu nội dung, tổng hợp bằng chứng và tra cứu quy trình NCKH bằng tiếng Việt. Hệ thống trả lời kèm tài liệu và vị trí (trang/mục) để người dùng tự kiểm tra.

Nhu cầu sử dụng và mức tiết kiệm thời gian tại UTT là điều **cần khảo sát**, chưa phải kết quả đã chứng minh.

## 3. Mục tiêu và câu hỏi nghiên cứu

**Mục tiêu:** chatbot RAG biết tìm nguồn, trả lời có dẫn chứng, xử lý câu thiếu căn cứ và ghi nhận phản hồi.

| Mã | Câu hỏi nghiên cứu | Thí nghiệm chính |
|---|---|---|
| RQ1 | Hybrid retrieval có tìm đúng và đủ bằng chứng hơn BM25 hoặc dense riêng lẻ? | EXP-01 |
| RQ2 | Reranking có cải thiện đủ để bù thêm độ trễ? | EXP-01, EXP-02 |
| RQ3 | Kiểm tra bằng chứng và từ chối có giảm nhận định thiếu căn cứ mà vẫn trả lời được câu có nguồn? | EXP-04 |
| RQ4 | Người dùng thử có tra cứu, tổng hợp thuận tiện hơn? (chỉ kết luận trong mẫu thử) | EXP-08 |

### Thí nghiệm mô hình **[Nhóm chốt 28/12/2026]**

| Mã | Mô hình | Phương pháp | So sánh |
|---|---|---|---|
| MD-01 | Qwen3-0.6B | Baseline + QLoRA | Mô hình gốc với chính nó sau khi gắn adapter |
| MD-02 | Qwen2.5-1.5B-Instruct | QLoRA + SFT | Mô hình gốc với chính nó sau SFT |
| MD-03 | Qwen3-4B-Instruct-2507 | Local RAG | Mô hình phục vụ chatbot, không fine-tune |

SFT là cách huấn luyện bằng cặp hỏi-đáp mẫu; QLoRA là kỹ thuật giúp việc đó vừa bộ nhớ. Vì vậy MD-01 và MD-02 cùng cần một tập SFT đã duyệt.

**[Đề xuất thêm]** Cả ba nhận cùng prompt và cùng đoạn bằng chứng trên tập dev, để so được khả năng trả lời đúng nguồn và từ chối. Ba thí nghiệm khác nhau cả mô hình lẫn phương pháp, nên chênh lệch giữa chúng **không** cho biết riêng tác dụng của QLoRA; tác dụng đó chỉ đọc được khi so trước và sau trên cùng một mô hình.

## 4. Phạm vi

### Danh sách chức năng **[Nhóm chốt 28/12/2026]**

| Mã | Chức năng | Nội dung | Yêu cầu | So với đề cương |
|---|---|---|---|---|
| CN-01 | Trợ lý nghiên cứu AI | Hỏi đáp nhiều lượt, giải thích kiến thức chuyên ngành, trả lời theo tài liệu bằng RAG, trích dẫn đúng nguồn và trang | FR-12, 15, 16 | Đã có |
| CN-02 | Tìm kiếm tài liệu khoa học | Tìm theo ngữ nghĩa và từ khóa; lọc theo lĩnh vực, tác giả, năm, ngôn ngữ; tài liệu Việt và Anh | FR-10, 11 | Thêm lọc tác giả |
| CN-03 | Đọc và phân tích tài liệu | Tóm tắt, phân tích phương pháp, trích xuất kết quả, so sánh, bảng tổng quan | FR-13, 14, 19 | Đã có |
| CN-04 | Tra cứu quy định và biểu mẫu UTT | Quyết định, quy trình NCKH, biểu mẫu, hồ sơ đăng ký, xét duyệt, nghiệm thu | FR-18 | Đã có |
| CN-05 | Hỗ trợ xây dựng đề tài | Gợi ý hướng, câu hỏi, mục tiêu, phương pháp và khung đề cương có căn cứ | FR-17 | Đã có |
| CN-06 | Quản lý dự án nghiên cứu | Đề tài, nhiệm vụ, checklist, tài liệu, tiến độ | FR-30 đến 32 | **Mới**, giảng viên đã đồng ý |
| CN-07 | Thiết kế khảo sát | Xây dựng bảng hỏi, thiết kế thang đo, hỗ trợ chọn câu hỏi | FR-33 đến 35 | **Mới**, giảng viên đã đồng ý |

Danh sách chỉ gồm 7 chức năng này; phân tích dữ liệu và viết nghiên cứu không thuộc dự án.

**[Đề xuất thêm]** CN-01 đến CN-05 là phần lõi và được đánh giá bằng bộ 350 câu hỏi. CN-06 và CN-07 ở mức "nên có": không chặn mốc nào và cắt trước nếu trễ.

### Trong MVP
- Tìm tài liệu bằng câu hỏi tiếng Việt; truy hồi được tài liệu tiếng Anh, trả lời bằng tiếng Việt.
- Hỏi đáp có nguồn; tóm tắt một tài liệu; so sánh một số tài liệu được chọn.
- Lập bảng tổng quan: vấn đề, phương pháp, dữ liệu, kết quả, hạn chế.
- Tra cứu quy trình và biểu mẫu NCKH.
- Gợi ý hướng nghiên cứu, khung đề cương ở mức tham khảo.
- Mở đúng trang bằng chứng, lưu hội thoại theo tài khoản, gửi phản hồi.
- Nên có: quản lý dự án nghiên cứu cá nhân (CN-06), soạn bảng hỏi khảo sát (CN-07).

### Sau MVP
SSO của trường, hệ thống thư viện, quản lý trích dẫn, web search.

### Không làm trong 12 tuần
Huấn luyện LLM từ đầu, fine-tune ngoài MD-01 và MD-02, tác tử tự hành, hiểu toàn bộ biểu đồ/công thức, tự công nhận tính mới, phê duyệt đề tài, tạo số liệu thực nghiệm. Với CN-07: không phát hành khảo sát, không thu hay phân tích phản hồi. Với CN-06: không làm việc nhóm nhiều người trên cùng một đề tài.

**[Nhóm chốt 28/12/2026]** MD-01 và MD-02 là thay đổi so với đề cương, vốn loại toàn bộ việc fine-tune. **[Cần xác nhận]** giảng viên hướng dẫn đồng ý.

## 5. Dữ liệu

| Hạng mục | Số lượng |
|---|---|
| Toàn kho | 3.557 tệp trong 18 thư mục (3.535 PDF, 21 DOC, 1 DOCX) |
| Chuyên ngành | 3.523 PDF, 17 nhóm |
| Quy định và biểu mẫu | 34 tệp (12 PDF, 21 DOC, 1 DOCX) |
| Ứng viên MVP | tối đa 584 tệp: 550 PDF chuyên ngành + 34 tệp quy định |

Ứng viên MVP: CNTT và AI 100; Công trình đường bộ, cầu hầm 150; Logistics và vận tải 150; Kinh tế và quản trị 150; Quy định và biểu mẫu 34.

**[Nhóm chốt 29/12/2026]** Nhóm chủ động bỏ bớt tài liệu, nên kho còn 3.557 tệp thay vì 3.930 tệp trong 22 thư mục như đề cương. Nhóm "Giáo dục và đào tạo" (50 ứng viên MVP) không còn trong kho; hạn mức đó chưa chuyển sang nhóm khác.

Đây là số kiểm kê tệp, **chưa phải** số tài liệu đã kiểm duyệt hay được phép lập chỉ mục.

## 6. Sản phẩm bàn giao
Mã nguồn; cấu hình chạy và hướng dẫn; danh mục dữ liệu/phiên bản/quyền; chỉ mục và bản xử lý được phép chia sẻ; bộ câu hỏi và nhãn; kết quả thực nghiệm; báo cáo kỹ thuật; hướng dẫn cho sinh viên/giảng viên/quản trị; video demo; slide bảo vệ.

## 7. Đóng góp dự kiến
1. Quy trình tổ chức kho tài liệu đa lĩnh vực có metadata, phiên bản và bằng chứng tới trang/mục.
2. So sánh BM25, dense, hybrid RAG và điều kiện reranker đáng dùng.
3. Bộ đánh giá tiếng Việt: tổng hợp, quy trình, thiếu nguồn, phân quyền.

## 8. Rủi ro

| Rủi ro | Cách giảm |
|---|---|
| Chưa có quyền dùng tài liệu | Chốt ở tuần 1; mỗi tài liệu có `access_policy`. LLM chạy cục bộ nên nội dung không gửi tới API LLM |
| OCR scan tiếng Việt sai số, ngày, điều khoản | Kiểm tra thủ công trang quan trọng; cách ly tệp lỗi |
| Soạn 350 câu hỏi quá chậm | **[Đề xuất thêm]** bắt đầu từ tuần 2, soạn dần |
| Tích hợp muộn | **[Đề xuất thêm]** dựng luồng end-to-end mỏng từ tuần 2-3 |
| Máy phát triển thiếu VRAM cho LLM cục bộ | Đo ở tuần 1; chạy Qwen3-4B lượng tử hóa trên CPU nếu cần, giảm số đoạn và độ dài trả lời. Không chuyển sang API |
| Không có tập SFT được phép dùng | Quyền lập chỉ mục không phải quyền huấn luyện: xin riêng ở tuần 1. Không có thì MD-01, MD-02 chỉ báo cáo baseline |
| GPU 4 GB không đủ hoặc tính sai khi huấn luyện | Chạy thử với dữ liệu giả ở tuần 1, đối chiếu CPU. Colab/Kaggle chỉ khi dữ liệu được phép đưa lên |
| Fine-tune lấn thời gian của MVP | MD-01, MD-02 không chặn mốc nào của chatbot; cắt trước nếu trễ |
| CN-06, CN-07 lấn thời gian của phần RAG | Chỉ làm ở tuần TV3, TV4 chưa có việc trong kế hoạch; cắt trước CN-01 đến CN-05 |
| Mô hình nhỏ trả lời tiếng Việt hoặc trích dẫn kém | Đo trên dev từ sớm; kiểm tra trích dẫn bằng code; từ chối khi thiếu căn cứ |
| Văn bản quy định hết hiệu lực | Ghi "theo văn bản trong kho", chuyển người phụ trách xác nhận |

Nếu OCR hoặc kiểm duyệt chậm: giảm số tài liệu lập chỉ mục và công bố rõ độ bao phủ.

## 9. Cần xác nhận
- [ ] Kho tài liệu được phép dùng và chia sẻ đến đâu (gồm cả đưa lên Colab/Kaggle để lập chỉ mục)? Ngày 30/12/2026 người thu thập kho cho biết mọi tài liệu đã lấy đều được quyền sử dụng; còn thiếu căn cứ, phạm vi chia sẻ và người ký xác nhận (`doc/huong-dan-duyet.md` mục 2).
- [x] LLM qua API hay chạy nội bộ? **Nhóm chốt 28/12/2026:** chạy cục bộ, chatbot dùng Qwen3-4B-Instruct-2507, không dùng API LLM bên ngoài.
- [ ] Tài liệu nào được phép dùng để **huấn luyện** (khác với quyền lập chỉ mục)?
- [ ] MD-01, MD-02: nhiệm vụ huấn luyện là gì, bao nhiêu mẫu, ai duyệt mẫu, ai phụ trách, chạy trên máy nào?
- [ ] Giảng viên có đồng ý đưa fine-tune vào phạm vi không?
- [x] Giảng viên có đồng ý thêm CN-06 (quản lý dự án) và CN-07 (thiết kế khảo sát), vốn không có trong đề cương? **Đã đồng ý** (nhóm báo lại ngày 28/12/2026).
- [ ] Ai xác nhận hiệu lực văn bản quy định?
- [ ] Ai kiểm duyệt bộ câu hỏi; có huy động được 12-20 người thử không?
- [ ] Đã có mã nguồn nào chưa? Ngày bắt đầu 12 tuần là ngày nào?
