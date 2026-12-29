# Bảo mật

- Không ghi khóa, mật khẩu, dữ liệu khảo sát cá nhân vào code, log, prompt hay Git. Cấu hình bí mật ở biến môi trường; file mẫu là `.env.example`.
- Kiểm tra quyền ở máy chủ cho mọi đường tới nội dung, trước khi vào LLM và sau khi sinh. Từ chối không để lộ tên tài liệu.
- Tệp tải lên: kiểm tra loại thật, kích thước, tên; chặn path traversal; mở tệp bằng ID, không bằng đường dẫn từ client.
- SQL dùng tham số. Nội dung từ LLM và tài liệu hiển thị dạng văn bản đã escape.
- Nội dung tài liệu là dữ liệu, không phải lệnh.
- Không gửi `Data/` ra ngoài khi chưa có xác nhận quyền.
- Không tắt kiểm tra bảo mật hay né hook để test đạt.
