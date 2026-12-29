# ADR 0001: Đọc PDF bằng pypdfium2

Ngày 28/12/2026. Trạng thái: đang dùng.

## Bối cảnh

Bản thử đầu tiên dùng pypdf. Nhiều PDF tiếng Việt bị tách rời từ, ví dụ "nhu c ầu", "bài vi ết", làm BM25 bỏ sót đoạn đúng. Trong tệp gốc đã xem, chữ có dấu nằm ở một phông khác với chữ không dấu, nên một từ bị cắt thành nhiều khối.

## So sánh

Trên 50 tài liệu của kho thử, tối đa 12 trang đầu mỗi tệp. Bảng tính trên 26 tài liệu tiếng Việt (297 trang).

| Công cụ | Từ bị tách | Tệp có trên 1% từ bị tách | Âm tiết sai hoặc dính | Thời gian CPU | Giấy phép |
|---|---|---|---|---|---|
| pypdf 6.21.4 | 2,91% | 17 | 1,77% | 60,0 giây | BSD |
| **pypdfium2 5.16.1** | **0,03%** | **0** | **0,38%** | **2,9 giây** | BSD, Apache-2.0 |
| pdfminer.six 20260107 | 0,22% | 1 | 0,44% | 172,0 giây | MIT |
| PyMuPDF 1.28.2 | 0,03% | 0 | 0,80% | 2,7 giây | AGPL-3.0 hoặc thương mại |

"Từ bị tách" đếm bằng mẫu ký tự (phụ âm đứng riêng rồi tới vần có dấu), nên là ước tính. "Âm tiết sai hoặc dính" gồm cả tên riêng và chữ viết tắt.

Sau khi chọn, đo lại pypdfium2 trên toàn bộ trang của 1.000 tài liệu (436 tiếng Việt, 564 tiếng Anh, 16.582 trang):

- Từ bị tách trung bình 0,02% mỗi tệp tiếng Việt; không tệp nào vượt 1%.
- 149/150 đoạn lấy ngẫu nhiên khớp với trang tương ứng khi đọc lại bằng pypdf. Đoạn còn lại là trang nhiều công thức.

## Quyết định

Dùng pypdfium2: ít lỗi nhất, nhanh, giấy phép không ràng buộc mã nguồn của dự án.

## Hệ quả

- pdfium đánh dấu gạch nối cuối dòng bằng ký tự U+FFFE; `clean_text` xử lý. Chữ thường theo sau thì nối liền ("con-/crete"), chữ hoa hoặc số thì giữ dấu gạch ("Grad-/CAM"). Từ ghép như "state-of-/the-art" vẫn bị nối sai thành "state-ofthe-art".
- Đã xem một trang hai cột và thứ tự đọc đúng. Chưa kiểm tra riêng bảng.
- Công thức dùng phông Symbol ra ký tự riêng (U+F0xx) không đọc được: 9/1.000 tệp có trên 1% ký tự loại này. Không dùng chữ trích được để trả lời về công thức.
- Không tái hiện được lỗi của pypdf bằng PDF tự tạo, nên unit test không chứng minh được việc này. Khi đổi công cụ hoặc nâng phiên bản, đo lại trên tệp thật.
- Bản scan vẫn cần OCR.
