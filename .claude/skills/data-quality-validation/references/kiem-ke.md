# Kiểm kê kho tài liệu

`Data/` là bản gốc, chỉ đọc. Mọi kết quả ghi ra ngoài thư mục đó.

Dùng script kèm theo thay vì `find`, `du` hoặc tự viết `os.walk`: một số tệp có đường dẫn từ 260 ký tự, các công cụ đó bỏ sót hoặc cắt cụt tên mà không báo lỗi rõ ràng.

## Chạy

Từ thư mục gốc của repo:

```powershell
$env:PYTHONUTF8 = '1'
& 'C:/Users/daohu/anaconda3/envs/llm/python.exe' .claude/skills/data-quality-validation/scripts/inventory.py --root Data --out artifacts/inventory --expect <số tệp kỳ vọng>
```

- Script chỉ dùng thư viện chuẩn của Python.
- `--no-hash`: chỉ đếm và kiểm tra định dạng, xong trong vài giây. Đủ cho câu hỏi "có bao nhiêu file".
- Lần chạy sau dùng lại hash của tệp có cùng kích thước và thời gian sửa. Thêm `--rehash` để tính lại từ đầu.
- `--expect` lấy từ `doc/project.md` mục 5. Khi lệch, so số theo từng thư mục để biết phần nào thêm hoặc mất, rồi hỏi người dùng đó có phải chủ đích không. Nếu có, đề nghị cập nhật tài liệu; nếu không, xem Thùng rác Windows và lịch sử OneDrive. Không tự khôi phục.
- Kho nằm trong OneDrive. Tệp chỉ có trên đám mây được ghi `cloud_only` và không đọc, vì đọc sẽ kích hoạt tải về. Báo người dùng trước khi thêm `--hydrate`.

Mã thoát: 0 là khớp, 1 là có sai lệch hoặc tệp lỗi, 2 là sai tham số.

## Kết quả

| Tệp | Nội dung |
|---|---|
| `inventory.csv` | Mỗi tệp một dòng: đường dẫn, thư mục, định dạng, kích thước, `file_hash` (SHA-256), độ dài đường dẫn, `status`, `duplicate_of`, `family_hint` |
| `summary.json` | Tổng số, số theo thư mục và định dạng, tệp lỗi, nhóm trùng |

- `duplicate_of`: nội dung giống hệt từng byte. Đây là kết luận chắc chắn.
- `family_hint`: tên bài giống nhau sau khi bỏ dấu, nguồn và năm, nhưng nội dung khác. Đây chỉ là **gợi ý** cho `source_family_id` (preprint và bản đăng, bản dịch); phải mở tệp để xác nhận. Bản dịch có tên khác hẳn sẽ không được phát hiện.
- `status`: `ok`, `empty`, `bad_header` (đuôi tệp không khớp nội dung), `unreadable`, `cloud_only`. `ok` chỉ nói phần đầu tệp hợp lệ, không bảo đảm trích xuất được chữ.

## Diễn giải

Báo cáo: tổng số so với kỳ vọng, chênh lệch theo thư mục, số nhóm trùng, danh sách tệp lỗi. Không xóa hay đổi tên tệp trùng; đánh dấu trong danh mục là đủ.

Không suy ra tác giả, năm, hiệu lực hay thẩm quyền từ tên tệp (BR-05, BR-06). Phần đó phải lấy từ nội dung và được người duyệt.

## Chọn ứng viên MVP

Hạn mức tối đa cho từng nhóm nằm ở `doc/project.md` mục 5. Đối chiếu với `by_folder` trước: nếu một nhóm có hạn mức nhưng thư mục không còn hoặc không đủ tệp, hỏi người dùng cách bù thay vì tự chuyển hạn mức sang nhóm khác.

1. Loại tệp có `status` khác `ok` và tệp có `duplicate_of`.
2. Trong mỗi nhóm gần trùng, xem tệp rồi giữ một bản chính.
3. Trong phần còn lại, thống nhất tiêu chí với người dùng (ngôn ngữ, năm, chủ đề, có lớp chữ hay phải OCR). Nêu tiêu chí đề xuất, đừng lấy ngẫu nhiên hoặc theo thứ tự tên rồi im lặng.
4. Ghi danh sách riêng kèm lý do chọn hoặc loại.

Có trong danh sách ứng viên không có nghĩa là được phép lập chỉ mục. Quyền sử dụng phải được xác nhận riêng cho `access_policy`.
