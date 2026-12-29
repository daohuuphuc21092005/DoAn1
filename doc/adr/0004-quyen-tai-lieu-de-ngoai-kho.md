# ADR 0004: Quyết định về quyền tài liệu để ngoài kho tìm kiếm

Ngày 28/12/2026. Trạng thái: đang dùng, tới khi có PostgreSQL.

## Bối cảnh

Mỗi tài liệu cần `access_policy` (FR-05) và phải được duyệt trước khi công bố (FR-04). Kho hiện là tệp trong `artifacts/corpus/`, `corpus_version` suy ra từ nội dung các tệp đó, và chỉ mục vector chỉ nhận đúng một `corpus_version`. Nếu ghi quyền vào kho, mỗi lần cấp hay thu hồi đều đổi phiên bản, phải dựng lại chỉ mục, và thu hồi không có hiệu lực ngay.

## Quyết định

- Kho luôn ghi quyền là `unverified`. Quyết định của người duyệt nằm ở `artifacts/reviews/access.jsonl`, đọc vào bộ nhớ khi khởi động và ghép vào tài liệu ở **mỗi yêu cầu** (`backend/app/catalog.py`), trước khi `can_view` lọc.
- Khóa là hash của tệp gốc. Thay tệp bằng bản khác thì phải xác nhận lại.
- Mỗi thay đổi là một dòng mới, có người quyết định, thời điểm, căn cứ. Dòng cũ giữ nguyên.
- Sinh viên và giảng viên chỉ thấy tài liệu khi có đủ hai điều kiện: `access_policy` là `internal`, và nội dung đã duyệt. Bản scan duyệt nội dung ở bước OCR; tài liệu có lớp chữ do người duyệt xác nhận đã xem.
- Quyền huấn luyện mô hình là trường riêng `may_train`, mặc định không (NFR-09).
- Tệp quyết định hỏng thì máy chủ trả `INDEX_NOT_READY` cho mọi người, không coi như chưa có quyết định nào.

## Hệ quả

- Cấp, thu hồi quyền và rút xác nhận chữ OCR có hiệu lực ở yêu cầu kế tiếp, không phải dựng lại chỉ mục.
- Chỉ đúng khi chạy **một** tiến trình máy chủ: tiến trình khác chỉ đọc lại quyết định khi khởi động. Khi có PostgreSQL, bảng quyền thay tệp này.
- Chưa có quyền theo nhóm hay riêng cho giảng viên. Mọi quyết định `internal` mở cho cả hai vai trò.
- Hệ thống chỉ ghi lại quyết định và căn cứ do người duyệt nhập, không tự kiểm tra căn cứ có thật hay không.
- Dấu Creative Commons (`ingestion/licenses.py`) đọc từ chữ trong tệp và chỉ để người duyệt xem trước. Nó không đi vào `can_view` và không điền sẵn căn cứ.
