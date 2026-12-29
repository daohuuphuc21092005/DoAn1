---
paths:
  - "ingestion/**"
  - "Data/**"
  - "**/*manifest*"
---

# Dữ liệu

- `Data/` là bản gốc bất biến: không sửa, đổi tên, xóa. Dữ liệu trung gian và đã xử lý ghi thư mục riêng, không vào Git.
- Mỗi tệp có nguồn gốc, hash, quyền sử dụng, phiên bản. Quyền chưa rõ thì ghi chưa rõ và không công bố.
- Pipeline chạy lại được, bỏ qua phần đã xong, cho cùng kết quả với cùng đầu vào và cấu hình.
- Tệp hỏng hoặc trùng: ghi trạng thái và lý do để người xem, không tự xóa.
- Không tự tải tài liệu; không vượt tường phí hay điều khoản nguồn.
- Đường dẫn trên Windows có thể dài hơn 260 ký tự.
- Chi tiết: skill `pdf-processing`, `data-quality-validation`.
