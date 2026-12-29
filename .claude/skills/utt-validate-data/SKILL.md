---
name: utt-validate-data
description: Kiểm tra chất lượng bộ dữ liệu và xuất báo cáo, không xóa gì.
argument-hint: "[thư mục trong Data/ hoặc file câu hỏi .jsonl]"
disable-model-invocation: true
---

# Kiểm tra dữ liệu: $ARGUMENTS

Dữ liệu nguồn chỉ đọc; không xóa, đổi tên hay sửa tệp lỗi. Dùng skill `data-quality-validation`; với file câu hỏi `.jsonl` dùng `rag-evaluation`.

| Kiểm tra | Cách làm |
|---|---|
| Hỏng, rỗng, sai định dạng, trùng | `data-quality-validation/scripts/inventory.py` |
| PDF đọc được, có lớp chữ | Mẫu trang theo skill `pdf-processing`; ghi cỡ mẫu |
| Metadata thiếu hoặc mâu thuẫn | Đối chiếu bảng trong `doc/architecture.md` mục 6 |
| Ngôn ngữ | Mẫu văn bản, không suy ra từ tên tệp |
| Nguồn và quyền sử dụng | Chưa có xác nhận thì ghi "chưa rõ", không tự kết luận |
| Dữ liệu nhạy cảm | Báo loại và vị trí, không chép giá trị |

Báo cáo ghi ngoài `Data/`. Nêu số đã kiểm tra, số lỗi, danh sách cần người xem, và phần chưa kiểm tra.
