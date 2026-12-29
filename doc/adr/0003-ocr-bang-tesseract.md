# ADR 0003: OCR văn bản quy định và bài báo scan bằng Tesseract

Ngày 28/12/2026. Trạng thái: đang dùng, kết quả OCR chờ người duyệt. Tesseract do người dùng chọn; chưa so với PaddleOCR.

## Bối cảnh

5 trong 12 PDF của `Quy định & Biểu mẫu` là bản scan, gồm Quy định KHCN 2021 và quyết định sửa đổi Điều 28. Không có OCR thì nhóm câu hỏi về quy trình không có nguồn.

## Số đo

Chọn cấu hình trên 3 trang gõ tay, rồi chấm trên 2 trang khác chưa dùng để chỉnh. Chữ chuẩn do AI gõ theo ảnh trang, chưa có người kiểm tra lại.

| Trang | Sai từ (WER) | Sai ký tự (CER) | Sai từ khi bỏ dấu |
|---|---|---|---|
| **08-vbhn-vpqh, trang 20 (không dùng để chỉnh)** | **4,2%** | **0,9%** | **0,0%** |
| **26.signed_01, trang 4 (không dùng để chỉnh)** | **3,3%** | **0,8%** | **1,0%** |
| 700613, trang 3 | 4,5% | 1,1% | 0,8% |
| Quy dinh KHCN 2021(2), trang 12 | 1,1% | 0,3% | 0,7% |
| QĐ sửa đổi Điều 28, trang 1 (có dấu mộc, chữ viết tay, bảng) | 9,0% | 4,2% | 5,6% |

| Cấu hình thử trên 3 trang chỉnh | WER trung bình |
|---|---|
| 300 dpi, ảnh xám | 7,1% |
| 300 dpi, kênh đỏ | 5,3% |
| **300 dpi, kênh đỏ, psm 4** | **4,8%** |
| 200 dpi, kênh đỏ | 4,7% |
| 400 dpi, kênh đỏ | 5,8% |
| 300 dpi, kênh đỏ, psm 6 | 9,6% |

Ba cấu hình đứng đầu chênh nhau rất ít so với cỡ mẫu 3 trang. Chọn psm 4 vì sai ký tự ít nhất (1,9% so với 2,4%).

Con số trong bảng giờ chuẩn của Quy định KHCN 2021 (trang 18 đến 22), đối chiếu từng ô với ảnh trang: **77/80 đúng**. Ba lỗi: mục 4.4 "75" thành "5", mục 7.2 "50" thành "s0", mục 2.3 mất số "15". Số thứ tự mục cũng hay mất dấu chấm ("1.4.2" thành "142").

Toàn bộ 141 trang mất 2 phút 46 giây với 7 luồng. Số hiệu "Điều" liền mạch ở cả 5 văn bản, không thiếu điều nào.

Hỏi 10 câu về quy định bằng tìm từ khóa trên kho 1.005 tài liệu, trang đúng ghi trước khi hỏi: 7 câu đúng trang ở vị trí đầu, 10 câu trong 3 vị trí đầu. Câu hỏi do AI viết từ các trang đã đọc nên dễ hơn câu hỏi thật.

## Quyết định

- Tesseract 5.5.6 với dữ liệu `vie` của tessdata_best, ghim commit `9ddc24e` (sha256 `b6b49293...`). Chạy trên máy, không gửi tài liệu ra ngoài.
- Dựng trang ở 300 dpi, chỉ lấy kênh đỏ để dấu mộc và hình chìm màu đỏ biến mất.
- Trang có trên 30% từ kém tin cậy được đọc lại ở ba hướng xoay khác, vẫn kém thì bỏ chữ. Bốn trang phụ lục (24 đến 27) của Quy định KHCN 2021 bị quét xoay ngang: từ kém tin cậy giảm từ 1.387 xuống 84.
- OCR là lệnh riêng (`ingestion.ocr`). `ingestion.build` chỉ điền chữ OCR vào trang không có lớp chữ, không bao giờ thay lớp chữ thật.
- API trả `extraction_method`; giao diện nhắc xem trang gốc với nguồn OCR.
- Tài liệu OCR vẫn ở trạng thái chờ duyệt, chỉ quản trị viên thấy.
- Kết quả OCR giữ lại góc xoay của trang, vị trí và khung ảnh của từng từ kém tin cậy, để màn hình duyệt chỉ đúng chỗ.
- Người duyệt sửa theo trang; bản sửa lưu riêng theo hash của tệp gốc và thay chữ OCR khi dựng hoặc cập nhật kho. Quy tắc ở `doc/architecture.md` mục 7.

## Bài báo scan

Bổ sung 28/12/2026. Ngoài 5 văn bản quy định, trong 3.535 PDF của kho còn 20 bài báo không có lớp chữ ở trang nào (144 trang). Lệnh `python -m ingestion.ocr --papers` đọc riêng nhóm này, với cấu hình khác văn bản quy định vì bài báo thường chia hai cột và xen hai thứ tiếng.

Đo trên trang bài báo **đã có** lớp chữ: dựng thành ảnh, OCR lại, rồi so với lớp chữ.

| Cách chia trang (7 trang) | Từ đúng thứ tự đọc, trung bình | Riêng một trang hai cột |
|---|---|---|
| **psm 3** | **90,4%** | **98,3%** |
| psm 4 | 83,3% | 51,8% |

| Ngôn ngữ, cùng psm 3 (6 trang) | Từ tìm thấy | Đúng cả dấu | Đúng thứ tự |
|---|---|---|---|
| **vie+eng** | **91,9%** | **80,6%** | **88,7%** |
| vie | 86,1% | 76,4% | 82,5% |
| eng | 72,6% | 62,2% | 69,4% |

So với `vie`, `vie+eng` tìm thấy thêm 3,7 đến 14,3 điểm phần trăm số từ ở cả bốn trang tiếng Anh, và mất 2,9 và 0,4 điểm ở hai trang tiếng Việt. Mẫu nhỏ, nên đây là căn cứ chọn cấu hình chứ không phải độ chính xác của kho.

Kết quả: 144 trang mất 6 phút 31 giây với 5 luồng, 2.516/92.147 từ (2,7%) kém tin cậy. Bỏ chữ của 1 trang gồm toàn ảnh chụp màn hình (`stce__355.pdf`, trang 5), nên một đoạn văn ở trang đó không tìm được. Với hai tệp có tỷ lệ từ kém tin cậy cao nhất, đã so trang kém nhất còn giữ chữ với ảnh trang: phần văn xuôi đọc được, công thức thì không.

Tệp có ít nhất một trang chữ thì không OCR. 184 trang thiếu chữ còn lại nằm rải ở 83 tệp, gần như toàn trang hình; `report.json` liệt kê từng trang.

## Đã thử và không dùng

- Xóa đường kẻ bảng trước khi OCR: không sửa được lỗi số nào, WER của trang quyết định Điều 28 tăng từ 9% lên 15%.
- Lọc từ theo độ tin cậy: vô ích với lỗi dấu, vì "tô" đọc nhầm từ "tổ" vẫn có độ tin cậy trên 90.

## Hệ quả

- Không dùng thẳng số tiền, giờ chuẩn, số hiệu văn bản từ chữ OCR để trả lời khi chưa có người duyệt. Số viết tay sai hẳn: số quyết định "202" thành "222".
- Tìm từ khóa bỏ sót từ bị sai dấu. Có thể thử thêm chỉ mục không dấu, đo trên bộ dev.
- Tên tài liệu lấy từ tên tệp nên khó hiểu ("700613", "26.signed_01"); cần người nhập tên và số hiệu thật.
