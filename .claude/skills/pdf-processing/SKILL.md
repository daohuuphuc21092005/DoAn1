---
name: pdf-processing
description: Trích xuất văn bản PDF theo trang, OCR bản scan tiếng Việt, chuyển DOC/DOCX và chia đoạn giữ đúng vị trí trang. Dùng khi làm ingestion, OCR, chunking, hoặc khi "PDF không ra chữ", "lỗi dấu tiếng Việt", "sai số trang".
---

# Xử lý PDF

Mục tiêu là mỗi đoạn truy ngược được về đúng trang của đúng phiên bản tài liệu (FR-02). Mất vị trí thì đoạn đó không trích dẫn được.

## Những gì đã đo trên kho (28/12/2026)

- Mẫu ngẫu nhiên 120 PDF chuyên ngành: đọc được cả, 3 trang đầu đều có lớp chữ.
- `Quy định & Biểu mẫu`: 5 trong 12 PDF không có chữ ở 3 trang đầu, gồm `Quy dinh KHCN 2021(2).pdf` và quyết định sửa đổi Điều 28, tức các văn bản quan trọng nhất cho nhóm câu hỏi quy trình. OCR nên ưu tiên ở đây.

## Mở tệp

Hơn 10 tệp có đường dẫn từ 260 ký tự. Mở bằng `'\\\\?\\' + os.path.abspath(p)`. Công cụ ngoài (Tesseract, pdftotext, LibreOffice) có thể không nhận tiền tố này; chép sang tệp tạm tên ngắn rồi xử lý.

## Trích xuất

1. Trích **từng trang**, lưu số trang vật lý tính từ 1. Số in trên trang (`printed_page_label`) là trường riêng, thường lệch.
2. Quyết định theo trang, không theo tệp: có tệp vừa có trang chữ vừa có trang scan. Trang rất ít chữ thì đưa sang OCR.
3. Có chữ chưa chắc đúng. Kiểm tra lỗi font cũ (TCVN3/VNI ra ký tự lạ), chữ dính, hai cột bị trộn thứ tự.
4. Chuẩn hóa Unicode NFC, nối từ ngắt dòng, bỏ header/footer lặp lại. Giữ bản gốc trích ra để đối chiếu.
5. Ghi `extraction_method`, `quality_status`, phiên bản công cụ. Lỗi thì ghi mã (`EXTRACTION_FAILED`, `OCR_REVIEW_REQUIRED`), không bỏ qua im lặng.

Đang dùng `pypdfium2` (`ingestion/extract.py`); số đo và lý do ở `doc/adr/0001-doc-pdf-bang-pypdfium2.md`. Không quay lại `pypdf`: nó tách rời từ tiếng Việt ("c ầu"). Đổi công cụ hoặc cách làm sạch thì tăng `EXTRACTION_VERSION` và đo lại trên tệp thật. Bảng chưa được kiểm tra riêng; công thức dùng phông Symbol ra ký tự không đọc được.

## OCR và DOC

OCR bằng Tesseract: `python -m ingestion.ocr`, rồi dựng lại kho. Cách cài và biến môi trường ở `CLAUDE.md`, cấu hình và số đo ở `doc/adr/0003-ocr-bang-tesseract.md`. Các bẫy đã gặp:

- Lỗi còn lại chủ yếu là dấu ("tổ" thành "tô"), độ tin cậy vẫn trên 90 nên không lọc được bằng điểm. Số viết tay sai hẳn. Mọi trang OCR phải có người duyệt trước khi công bố.
- Trang bảng phụ lục bị quét xoay ngang mà PDF không ghi góc xoay. Trang có trên 30% từ kém tin cậy được thử lại ở ba hướng khác, vẫn kém thì bị bỏ.
- Văn bản hành chính một cột dùng `--psm 4` với `vie`; bài báo dùng `--papers`, tức `--psm 3` với `vie+eng`. Dùng `--psm 4` cho trang hai cột thì hai cột bị trộn.
- Trang thiếu chữ trong một bài báo có lớp chữ gần như luôn là trang hình, nên `--papers` chỉ đọc tệp scan toàn bộ.
- Bản sửa của người duyệt ở `artifacts/reviews/` (`ingestion/review.py`), thay chữ OCR trong `ingestion.build` và `ingestion.publish`. Không ghi đè, không xóa thư mục này.
- Đổi cách dựng ảnh hay đọc kết quả thì tăng `READING` trong `ingestion/ocr.py` và chấm lại trên trang gõ tay chưa dùng để chỉnh.

DOC/DOCX không có trang cố định: `python -m ingestion.convert` chuyển sang PDF một lần, lưu theo hash của tệp gốc, trích dẫn theo bản đó. Dùng ONLYOFFICE có sẵn trên máy; lý do và giới hạn ở `doc/adr/0007-chuyen-tep-word-bang-onlyoffice.md`.

## Chia đoạn

Điểm bắt đầu theo `doc/architecture.md`: 300–600 token, overlap 50–100, chọn trên dev. Đếm bằng tokenizer của chính encoder; đoạn vượt `max_seq_length` bị cắt mà không báo lỗi. Tiếng Việt tốn nhiều token hơn số từ. Văn bản quy định nên cắt theo Điều/Khoản. Lưu `physical_page_start` và `physical_page_end` nếu đoạn qua hai trang.

Xong một mẻ, chuyển sang `data-quality-validation`.
