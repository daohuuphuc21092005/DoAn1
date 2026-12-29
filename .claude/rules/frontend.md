---
paths:
  - "frontend/**"
  - "assets/**"
  - "**/*.{tsx,jsx,css,scss,html}"
---

# Giao diện

- Nhận diện duy nhất là logo UTT tại `assets/utt-logo.webp`. Không dùng tên, logo hay chữ "CIVIL" ở giao diện, tiêu đề trang, favicon, alt text. Ảnh `brand.webp` của bản cũ có chữ CIVIL nên không dùng lại.
- Bố cục chuẩn là `frontend/` hiện tại, dựng theo ảnh người dùng gửi ngày 28/12/2026. `docs/UX_UI_SPEC.md` chưa có trong repo; khi có thì theo file đó. Không vẽ lại logo; `assets/utt-favicon.png` cắt từ chính logo.
- Dùng được trên máy tính và điện thoại, bằng bàn phím, đủ tương phản. Giao diện tiếng Việt.
- Có đủ trạng thái đang tải, trống, lỗi, và năm trạng thái câu trả lời. LLM cục bộ chậm nên cần hiện bước đang chạy và cho hủy; không dùng phần trăm giả.
- Trích dẫn nằm cạnh nhận định, mở đúng trang.
- Không dùng dữ liệu giả để che tính năng chưa xong; phần chưa có thì ghi là chưa có.
- Màu, chữ, khoảng cách lấy từ một bộ biến chung.
