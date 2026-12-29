# Hướng dẫn duyệt câu hỏi và quyền tài liệu

Tính đến 30/12/2026: 0/150 câu dev, 0/200 câu test có người duyệt; 0/3.557 tài liệu được xác nhận quyền. Hai việc này do người thật quyết định, chương trình chỉ giúp xem nhanh và ghi lại.

Các lệnh dưới đây chạy ở thư mục dự án, bằng `python` của môi trường đã cài theo `README.md`. Trên máy phát triển, thay `python` bằng đường dẫn ghi trong `CLAUDE.md`.

## 1. Duyệt câu hỏi

Tạo phiếu, rồi mở `artifacts/review/dev.html` bằng Chrome hoặc Edge:

```powershell
python -m evaluation.review make --split dev
```

Phiếu hiện câu hỏi, đáp án mẫu và mở sẵn đúng trang nguồn ở bên phải. Phiếu trỏ tới tệp trong `Data/` nên phải mở trên máy có thư mục này. Chấm **Đúng** khi đủ cả ba điều:

1. Câu hỏi rõ ràng, giống cách sinh viên hoặc giảng viên hỏi.
2. Trang nguồn có thật nội dung được trích.
3. Đáp án khớp với trang nguồn, không thêm và không thiếu điều kiện quan trọng.

Thiếu một điều thì chấm **Cần sửa** và ghi lý do. Câu không có trang nguồn thì đọc ghi chú, rồi thử tìm trong kho bằng vài cách hỏi khác để chắc là không có câu trả lời.

Kết quả tự lưu trong trình duyệt, nghỉ giữa chừng rồi mở lại vẫn còn. Xong một đợt thì ghi họ tên, bấm **Tải kết quả**, và ghi vào bộ câu hỏi:

```powershell
python -m evaluation.review apply "$HOME/Downloads/duyet-dev-2026-12-30.json"
```

Câu bị sửa sau khi duyệt không được ghi tên, phải duyệt lại. Lý do cần sửa nằm trong tệp kết quả, ở trường `comment`.

**Nên bắt đầu:** hai người cùng chấm riêng 20 câu đầu rồi so kết quả, để thống nhất cách chấm (`doc/plan.md`, tuần 2). Sau đó chia phần còn lại.

**Bộ test** dùng cùng lệnh với `--split test`. Người duyệt bộ test không nên là người đang chỉnh prompt, mô hình hay ngưỡng, và không gửi tệp kết quả cho công cụ AI.

## 2. Xác nhận quyền tài liệu

Mở trang **Quyền dùng tài liệu** trên web với vai trò `admin`. Chọn bộ lọc, bấm **Chọn cả …**, chọn **Được phép dùng**, ghi căn cứ rồi lưu. Đi theo thứ tự dưới đây và luôn để Trạng thái là "Chưa xác nhận quyền", để mỗi tài liệu chỉ thuộc một nhóm:

| Thứ tự | Cách lọc | Số tài liệu | Căn cứ cần ghi |
|---|---|---:|---|
| 1 | Thư mục "Quy định & Biểu mẫu" | 34 | Nơi công bố văn bản, hoặc đơn vị của Trường cung cấp |
| 2 | Giấy phép "Bài ghi giấy phép của mình" | 475 | Mã giấy phép ghi trong bài, ví dụ CC BY 4.0 |
| 3 | Tên có "JSTT" | 394 | Điều khoản hoặc sự đồng ý của tạp chí |
| 4 | Tên có "arXiv" | 1.292 | Giấy phép tác giả chọn trên trang arXiv của bài |
| 5 | Còn lại | 1.362 | Theo từng nguồn; tách nhỏ theo thư mục |

Lưu ý:

- Đọc được miễn phí không có nghĩa là được chia sẻ lại. Trong kho có 16 tài liệu ghi "All rights reserved" hoặc câu tương tự ở hai trang đầu hay trang cuối, và không ghi giấy phép mở. Số này do máy đếm, có thể sót.
- Giấy phép có chữ NC không cho dùng vào mục đích thương mại.
- Quyền dùng để **huấn luyện** mô hình là ô riêng. Chưa chắc thì để trống.
- Quyết định sai thì sửa lại được, có hiệu lực ngay; lịch sử vẫn giữ.

**Có quyền thôi chưa đủ để sinh viên thấy tài liệu.** Cần thêm một người xác nhận đã xem nội dung (ô "Tôi đã mở xem các tài liệu này và nội dung đúng"); 25 tài liệu có trang scan thì duyệt ở trang duyệt chữ OCR. Nên làm trước 34 văn bản quy định và các tài liệu được bộ dev dẫn tới. Cách duyệt cho hơn 3.000 tài liệu còn lại, ví dụ xem mẫu theo từng nguồn, là việc nhóm phải chốt.
