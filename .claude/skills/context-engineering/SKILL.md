---
name: context-engineering
description: Chọn đúng thứ cần đọc, bàn giao giữa các phiên và cập nhật CLAUDE.md, AGENTS.md, skills. Dùng khi việc trải nhiều phiên hoặc nhiều agent, khi nói "tóm tắt để làm tiếp", "bàn giao", "cập nhật CLAUDE.md".
---

# Quản lý ngữ cảnh

## Đọc gì

Bốn file `doc/*.md` ngắn, đọc theo mục liên quan. Phần dễ làm tràn ngữ cảnh:

- `Data/`: hàng nghìn PDF. Không liệt kê hay đọc hàng loạt. Dùng `inventory.csv` để lọc, rồi mở đúng trang cần.
- Commit `dc3af80`: tìm bằng `git grep -n <từ khóa> dc3af80 -- src`, rồi `git show dc3af80:<file> | sed -n 'a,bp'`.
- Log, chỉ mục, kết quả đánh giá: in phần tổng hợp hoặc vài dòng lỗi, lưu bản đầy đủ ra file.
- `git status`: hàng trăm dòng "đã xóa" từ phiên bản cũ. Lọc bằng `git status --porcelain | grep -v '^ D'`.

Khi đang tinh chỉnh hệ thống, không đưa câu hỏi test vào ngữ cảnh, kể cả qua `grep` hay log.

## Giao việc cho agent

Agent không thấy hội thoại. Lời giao cần: mục tiêu, file được sửa, mục tài liệu cần đọc, điều kiện xong, điều không được làm. Hai agent chạy song song không được sửa chung file.

## Bàn giao phiên

```
Việc: <đầu việc trong doc/plan.md>
Đã xong và đã kiểm chứng: <kèm lệnh>
Đang dở: <file, tình trạng>
Đã thử nhưng không được: <để không lặp lại>
Quyết định đã chốt: <ai chốt>
Bước tiếp theo:
```

## Cập nhật file hướng dẫn

- Chỉ thêm điều không nhìn ra được từ code và đã kiểm chứng. Mỗi dòng trong `CLAUDE.md` tốn chỗ ở mọi phiên.
- Quy tắc chung nằm ở cả `AGENTS.md` và `CLAUDE.md`; sửa cả hai.
- Quy trình dài hoặc chỉ dùng cho một loại việc thì đặt trong skill.
- Không ghi số liệu hay thay đổi (số tệp, tiến độ); chỉ đường tới nơi xem.
- Bẫy đã hết thì xóa. Ví dụ, phần cảnh báo `git add` không còn cần khi `.gitignore` đã có và các tệp cũ đã được xử lý.
