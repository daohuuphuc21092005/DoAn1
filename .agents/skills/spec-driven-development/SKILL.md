---
name: spec-driven-development
description: Viết đặc tả ngắn trước khi code cho tính năng mới hoặc yêu cầu còn mơ hồ, và cập nhật doc/ khi yêu cầu, schema hay API thay đổi. Dùng khi nói "viết spec", "làm rõ FR-xx", "đổi yêu cầu", "thêm tính năng".
---

# Đặc tả trước, code sau

`doc/` là nguồn sự thật. Đặc tả ở đây chỉ lấp khoảng trống giữa một yêu cầu FR và code, không chép lại tài liệu.

## Khi nào cần

- Cần: tính năng chạm từ hai module, thay đổi API hoặc schema, FR có nhiều cách hiểu.
- Không cần: sửa lỗi, đổi tên, việc đã đủ rõ trong `doc/requirements.md`.

## Mẫu

Trình bày trong hội thoại để duyệt. Chỉ lưu thành `doc/specs/<mã>-<tên>.md` khi nhiều người cùng dựa vào nó.

```
# FR-xx: <tên>
Mục đích: <ai cần gì>
Đầu vào / đầu ra: <kiểu dữ liệu, ví dụ cụ thể>
Hành vi: <các trường hợp chính, trạng thái trả lời nếu có>
Trường hợp lỗi: <mã lỗi trong doc/architecture.md mục 8>
Quyền: <ai được làm, người không có quyền thấy gì>
Nghiệm thu: <mỗi dòng một điều kiện kiểm tra được bằng test>
Ngoài phạm vi: <cố ý chưa làm>
Cần quyết: <câu hỏi, người có thể trả lời>
```

"Nghiệm thu" phải bao trùm tiêu chí của FR trong `doc/requirements.md`. Nếu một điều kiện không viết được thành test, nó còn mơ hồ.

## Khi tài liệu và thực tế lệch nhau

- Phân biệt nội dung từ đề cương với phần gắn **[Đề xuất thêm]**. Đổi nội dung đề cương cần giảng viên hướng dẫn đồng ý; chỉ ghi đề xuất.
- Sửa yêu cầu ở một nơi rồi tìm các nơi nhắc tới nó: `grep -rn "FR-xx" doc/`. Tên bảng, trường, mã lỗi phải giống nhau giữa bốn tài liệu.
- Ngưỡng nghiệm thu (mục 6) và chỉ tiêu câu hỏi (mục 7) phải ghi lại lý do trước khi khóa tập test. Sửa ngưỡng sau khi đã thấy kết quả test làm đánh giá mất giá trị.
- Không tự gỡ nhãn **[Cần xác nhận]**.
