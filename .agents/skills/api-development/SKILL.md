---
name: api-development
description: Xây endpoint FastAPI /api/v1 cho chatbot UTT, gồm đăng nhập, phân quyền, mã lỗi, job nạp tài liệu và dạng evidence. Dùng khi thêm hoặc sửa route, schema Pydantic, lỗi API, hội thoại, phản hồi, quản trị kho.
---

# API

Danh sách endpoint ở `doc/architecture.md` mục 7, mã lỗi ở mục 8. Thêm hoặc đổi endpoint thì cập nhật tài liệu trong cùng thay đổi, vì frontend dựa vào đó.

## Cấu trúc

Route chỉ xác thực đầu vào, lấy người dùng hiện tại, gọi service và chuyển lỗi thành mã. Logic truy hồi, quyền, nạp dữ liệu nằm ở module riêng để test được mà không cần HTTP.

## Phân quyền

- Danh tính lấy từ phiên đăng nhập, không bao giờ từ body hay query (`user_id`, `role` do client gửi là không tin được).
- Mặc định từ chối. Mỗi route nêu rõ vai trò được phép; giảng viên không mặc nhiên là quản trị (`doc/requirements.md` mục 1).
- Kiểm tra trên từng đối tượng: hội thoại thuộc chủ sở hữu, tài liệu trong phạm vi được cấp, `document_ids` gửi vào `/chat`, job, phản hồi.
- Với thứ người dùng không được biết là tồn tại, trả cùng phản hồi như khi không có. Không để tên tài liệu lọt vào thông báo lỗi.

## Dữ liệu trả về

`/chat` trả `answer_id`, nội dung, trạng thái, `evidence[]`, phần còn thiếu. Mỗi evidence có `document_id`, `version_id`, `chunk_id`, tên nguồn, trang/mục, đoạn trích, link mở. Link trỏ tới endpoint kiểm tra quyền lại khi mở. Không trả `storage_key`, đường dẫn trên ổ đĩa, hay trường `confidence`.

Dùng model Pydantic riêng cho phản hồi, không trả thẳng bản ghi database.

## Lỗi

Một dạng chung: mã lỗi, thông báo tiếng Việt cho người dùng, `request_id`. Chi tiết kỹ thuật chỉ vào log. Phân biệt "không đủ bằng chứng" (kết quả hợp lệ của `/chat`) với lỗi hệ thống.

## Việc chạy lâu

- Nạp tài liệu: lưu tệp, tạo bản ghi `ingestion_jobs`, trả `job_id`; worker xử lý. Kiểm tra loại tệp theo nội dung, giới hạn kích thước, tự đặt tên lưu trữ.
- Mã hóa câu hỏi, FAISS, đọc PDF là việc nặng CPU: không gọi trực tiếp trong route `async def`, vì sẽ chặn mọi yêu cầu khác.
- Gọi LLM có timeout và dừng khi client ngắt kết nối.

## Log và test

Log `request_id`, phiên bản, thời gian từng bước, mã lỗi; không log nguyên văn câu hỏi hay tài liệu (NFR-03). Mỗi endpoint có test cho: thành công, chưa đăng nhập, sai vai trò, đối tượng của người khác, đầu vào sai.
