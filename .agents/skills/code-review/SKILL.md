---
name: code-review
description: Rà thay đổi code của chatbot UTT, tập trung lộ dữ liệu ngoài quyền, trích dẫn sai, rò rỉ tập test và lỗi im lặng trong RAG. Dùng khi nói "review code", "xem lại thay đổi", hoặc trước khi merge.
argument-hint: "[đường dẫn hoặc branch]"
---

# Rà soát code

## Lấy phạm vi

```bash
git status --porcelain | grep -v '^ D'
git diff HEAD -- <đường dẫn>
```

Tệp mới chưa add không hiện trong `git diff`; đọc trực tiếp. Bỏ qua các tệp phiên bản cũ đang ở trạng thái đã xóa. Đọc cả hàm gọi và hàm được gọi, không chỉ phần thay đổi.

## Kiểm tra theo thứ tự hậu quả

1. **Quyền.** Mọi đường tới nội dung đều qua bộ lọc: BM25, FAISS, cache, mở PDF, lịch sử, tóm tắt theo `document_ids`, thông báo lỗi, log. Lọc xảy ra trước khi vào LLM. Khóa cache có phạm vi quyền và `corpus_version`.
2. **Trích dẫn.** ID được đối chiếu với tập đã cấp cho LLM. Số trang tính từ 1 và nhất quán từ trích xuất đến giao diện (lệch 1 trang rất hay gặp).
3. **Đánh giá.** Không có đường nào để câu test ảnh hưởng tới prompt, ngưỡng, ví dụ mẫu. Metric tính đúng khi câu không có gold evidence.
4. **Lỗi im lặng.** Đoạn bị encoder cắt; thiếu tiền tố hoặc chuẩn hóa; ID `-1` từ FAISS; hai chỉ mục khác phiên bản; `except` nuốt lỗi khi nạp tài liệu.
5. **Dữ liệu người dùng và khóa.** Khóa trong code hay frontend, nội dung nhạy cảm trong log, SQL ghép chuỗi, đường dẫn tệp từ đầu vào.
6. **Windows và tiếng Việt.** Mở tệp thiếu `encoding="utf-8"`, so sánh chuỗi chưa chuẩn hóa NFC, đường dẫn dài.
7. **Khớp yêu cầu.** Đúng tiêu chí FR, đúng tên trong `doc/architecture.md`, có test cho hành vi mới, không vượt phạm vi.

## Xác minh rồi mới báo

Với mỗi nghi vấn, dựng được tình huống cụ thể gây lỗi; chạy thử nếu được. Không chắc thì ghi rõ là nghi vấn. Bỏ qua sở thích về phong cách mà linter đã lo.

## Kết quả

```
[Nghiêm trọng | Nên sửa | Nhỏ] file:dòng: <lỗi>
Tình huống: <đầu vào → kết quả sai>
Sửa: <gợi ý ngắn>
```

Xếp nghiêm trọng trước. Không có lỗi thì nói thẳng, kèm những gì đã và chưa kiểm tra. Không tự sửa code khi chỉ được yêu cầu rà soát.
