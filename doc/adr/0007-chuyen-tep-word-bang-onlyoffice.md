# ADR 0007: Chuyển tệp Word sang PDF bằng ONLYOFFICE

Ngày 28/12/2026. Trạng thái: đang dùng. `doc/architecture.md` từng đề xuất LibreOffice; ONLYOFFICE có sẵn trên máy phát triển nên không phải tải gì. Chưa so chất lượng hai công cụ.

## Bối cảnh

22 trong 34 tệp của `Quy định & Biểu mẫu` là Word (21 DOC, 1 DOCX), gồm Nghị định 262/2025/NĐ-CP và phụ lục Quyết định 52. Tệp Word không có trang cố định: cùng một tệp mở ở hai máy có thể ngắt trang khác nhau, nên không trích dẫn đến trang được (FR-02).

## Quyết định

- `python -m ingestion.convert` chuyển mỗi tệp Word sang PDF **một lần** bằng `x2t` của ONLYOFFICE Desktop Editors 10.0.0. Chạy trên máy, không gửi tài liệu ra ngoài. ONLYOFFICE (AGPL-3.0) được gọi như một chương trình ngoài, không đi kèm mã nguồn của dự án.
- Bản PDF lưu ở `artifacts/<kho>/pages/rendered/<hash tệp gốc>.pdf` và không bị ghi đè. Số trang trong trích dẫn là số trang của đúng bản này; `rendered_hash` của tài liệu giữ mã SHA-256 của nó.
- Sau bước chuyển, tệp Word đi cùng đường với PDF: trích chữ theo trang, chia đoạn, tìm kiếm. Bấm vào nguồn thì mở bản PDF. Máy chủ đối chiếu cả hash của tệp gốc lẫn của bản PDF trước khi mở; lệch thì báo tệp đã đổi.
- Tệp Word chưa chuyển hoặc chuyển lỗi có trạng thái `FILE_UNSUPPORTED` trong `report.json`, không bị bỏ qua im lặng.

## Số đo

Ngày 28/12/2026: 22/22 tệp chuyển được, mỗi tệp 1 đến 9 giây, tổng 138 trang. Đã xem ảnh trang đầu của cả 22 tệp, thêm trang giữa và trang cuối của hai tệp dài nhất là Nghị định 262 (52 trang) và phụ lục Quyết định 52 (47 trang): bố cục và bảng giữ nguyên. Chưa soát từng trang.

Không tệp nào trỏ tới ảnh hay nội dung ở ngoài, nên bước chuyển không có lý do gì để mở mạng.

## Hệ quả

- Số trang có thể khác số trang khi mở bằng Microsoft Word. Người dùng mở nguồn từ chatbot thì luôn thấy đúng trang.
- Vài tiêu đề bảng gõ bằng phông TCVN3 cũ ra chữ sai ("C¸c néi dung ®¸nh gi¸" ở Mẫu 07), và ô đánh dấu dùng phông ký hiệu ra chữ "ñ". Chưa sửa.
- Xóa thư mục `rendered` rồi chuyển lại bằng phiên bản ONLYOFFICE khác có thể làm trang xê dịch. Khi đó phải dựng lại kho.
- `x2t` cần danh sách phông do ONLYOFFICE tạo ở lần mở đầu tiên. Máy mới cài phải mở ONLYOFFICE một lần.
