---
name: data-quality-validation
description: Kiểm kê Data/, tìm tệp trùng hoặc hỏng, duyệt chất lượng trích xuất/OCR và metadata trước khi lập chỉ mục. Dùng khi nói "kiểm kê", "đếm tài liệu", "tìm file trùng", "chọn ứng viên MVP", "duyệt OCR", "số tệp không khớp".
---

# Chất lượng dữ liệu

`Data/` là bản gốc, chỉ đọc. Kết quả ghi ra ngoài thư mục đó.

## Chọn việc

- **Kiểm kê, đếm, tìm trùng, chọn ứng viên MVP:** đọc `references/kiem-ke.md` và dùng `scripts/inventory.py`. Đừng dùng `find` hay `du`: chúng cắt cụt tên các đường dẫn dài.
- **Duyệt văn bản đã trích xuất:** phần dưới.

## Cổng duyệt trước khi lập chỉ mục

Một phiên bản tài liệu chỉ được lập chỉ mục khi qua cả ba cổng. Các cổng độc lập: chữ đọc tốt không có nghĩa là được phép dùng.

| Cổng | Câu hỏi | Ai quyết |
|---|---|---|
| Kỹ thuật | Trích đủ trang, chữ đúng, vị trí đúng? | Script và người xem mẫu |
| Quyền | Được lập chỉ mục, hiện đoạn trích, mở tệp cho nhóm nào? | Người có thẩm quyền |
| Nội dung | Metadata đúng, văn bản quy định còn hiệu lực? | Người phụ trách |

Chưa rõ thì để trạng thái chờ, không mặc định là được. Không suy ra tác giả, năm, hiệu lực từ tên tệp (BR-05, BR-06).

## Kiểm tra tự động

Trên toàn bộ dữ liệu trích xuất:

- Số trang trích ra bằng số trang của PDF; trang trống được liệt kê, không bỏ qua.
- Tỷ lệ ký tự lạ hoặc ký tự thay thế; tỷ lệ chữ có dấu trong tài liệu tiếng Việt thấp bất thường.
- Mỗi đoạn có phiên bản, trang trong khoảng hợp lệ, độ dài trong giới hạn; văn bản đoạn tìm lại được trên trang đã ghi.
- Đoạn trùng giữa các tài liệu: thường là header, trang bìa, danh mục tham khảo.
- Tổng đầu vào bằng đạt + lỗi + chờ duyệt. Lệch dù một tệp cũng phải giải thích.

## Kiểm tra bằng mắt

Chọn mẫu theo tầng: mỗi lĩnh vực, mỗi cách trích xuất, và các trang điểm thấp nhất, không chỉ mẫu ngẫu nhiên. So với trang gốc: thứ tự đọc, bảng, công thức, đơn vị. Trang OCR của văn bản quy định thì soát toàn bộ số, ngày, số điều khoản, vì sai một chữ số là trả lời sai quy định.

## Báo cáo

Số tài liệu ở mỗi trạng thái theo lĩnh vực, lý do loại nhiều nhất, cỡ mẫu và số lỗi tìm thấy, độ bao phủ còn lại. Nêu tỷ lệ kèm số đếm.
