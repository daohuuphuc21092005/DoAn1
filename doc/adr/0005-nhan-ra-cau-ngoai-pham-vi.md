# ADR 0005: Nhận ra câu ngoài phạm vi bằng ngưỡng gần nghĩa

Ngày 28/12/2026, đo lại trên kho đầy đủ ngày 30/12/2026. Trạng thái: đang dùng, tạm thời cho tới khi có reranker và bộ dev đã duyệt.

## Bối cảnh

Tìm theo nghĩa luôn trả về đoạn gần nhất, nên hỏi "Cách nấu phở bò" vẫn ra 8 đoạn không liên quan. `doc/requirements.md` mục 3 yêu cầu báo `INSUFFICIENT` khi kho không đủ căn cứ.

## Quyết định

- Sau khi gộp thứ hạng, bỏ đoạn có cosine với câu hỏi dưới 0,54 (`MIN_SIMILARITY` trong `retrieval/encoder.py`). Không còn đoạn nào thì trả `INSUFFICIENT` và danh sách nguồn trống.
- Giữ đoạn dưới ngưỡng nếu nó chứa nguyên văn câu hỏi, hoặc chứa đủ các phần của một mã trong câu hỏi như "TCVN 4054" (`retrieval/relevance.py`). Encoder chấm thấp các câu chỉ có mã hoặc từ viết tắt: "CBR" cao nhất 0,53, "TCVN 4054" 0,51, "HDM-4" 0,48, dù kho có đúng các từ đó.
- Giữ cả **bảng đứng đầu nhánh từ khóa**, miễn là câu hỏi đã có đoạn khác đạt ngưỡng (thêm ngày 30/12/2026). Chữ trích từ bảng là các dòng rời nhau nên encoder chấm thấp: bảng có dòng "Biên soạn sách chuyên khảo" chỉ được 0,534 khi hỏi đúng việc đó, và bị bỏ dù từ khóa xếp nó hạng nhất. Bảng ở đây là đoạn có từ 3 dòng kết thúc bằng con số.
- Lọc từng đoạn, trước khi cắt còn 8, nên đoạn liên quan xếp sau được đưa lên thay.
- Chỉ xét trong phần kho người hỏi được xem. Câu chỉ khớp tài liệu bị ẩn nhận đúng thông báo của câu ngoài phạm vi.

## Số đo

`python -m evaluation.scope` trên kho 1.005 tài liệu (`corpus-38aa386c93fe`, 28/12) và kho đầy đủ 3.557 tài liệu (`corpus-55cb61007d39`, 30/12). Câu hỏi do AI soạn, chưa có người duyệt. Bộ `tune` dùng để chọn ngưỡng cùng với 48 câu của ADR 0002; bộ `check` soạn sau khi chọn và không dùng để chỉnh.

| Loại câu | Kết quả đúng | tune, 1.005 | check, 1.005 | tune, 3.557 | check, 3.557 |
|---|---|---|---|---|---|
| Chuyện đời thường | báo không có | 27/30 | 21/24 | 21/30 | 18/24 |
| Kho có tài liệu | vẫn ra nguồn | 25/26 | 22/23 | 25/26 | 23/23 |
| Gần lĩnh vực, kho có lẽ không có câu trả lời | báo không có | 3/10 | 3/8 | 2/10 | 1/8 |

Trong 23 câu `check` có tài liệu đích, 19 câu ra đúng tài liệu trong 8 đoạn đầu ở cả hai kho.

**Kho càng lớn, ngưỡng càng dễ lọt**, vì có nhiều đoạn hơn để một câu bất kỳ tình cờ gần nghĩa. Ngày 30/12 đã thử nâng ngưỡng trên kho đầy đủ, chỉ dùng các câu `tune`, 48 câu của ADR 0002 và 10 câu quy định:

| Ngưỡng | Chuyện đời thường bị chặn | Gần lĩnh vực bị chặn | Đúng nguồn tiếng Anh | Đúng nguồn tiếng Việt |
|---|---|---|---|---|
| **0,54 (giữ)** | 21/30 | 2/10 | 28/32 | 15/16 |
| 0,56 | 25/30 | 3/10 | 25/32 | 15/16 |
| 0,58 | 26/30 | 6/10 | 25/32 | 15/16 |
| 0,60 | 27/30 | 7/10 | 22/32 | 15/16 |

Giữ 0,54: câu lạc đề lọt qua thì mô hình còn có thể báo thiếu căn cứ, còn nguồn đúng đã bị bỏ thì không lấy lại được.

**Giữ bảng đứng đầu nhánh từ khóa.** Chọn trên các câu `tune` của kho đầy đủ; mỗi ô là số câu có đúng dòng hoặc đúng tài liệu trong 4 / 8 đoạn đầu:

| Cách | 16 câu về bảng | 32 câu nguồn tiếng Anh | 16 câu nguồn tiếng Việt | Câu ngoài bảng bị thêm đoạn |
|---|---|---|---|---|
| Không giữ | 12 / 12 | 24 / 28 | 14 / 15 | 0 |
| Giữ mọi đoạn đứng đầu nhánh từ khóa | 14 / 15 | 23 / 27 | 14 / 15 | 22 |
| **Chỉ giữ khi là bảng (đang dùng)** | **14 / 15** | **24 / 28** | **14 / 15** | **2** |

Trên 10 câu `check` về bảng: 6 / 8 thành 6 / 9. Tỷ lệ chặn câu lạc đề không đổi, vì câu không có đoạn nào đạt ngưỡng vẫn bị báo là không có.

**Trên bộ dev** (ADR 0002, chưa có người duyệt), quy tắc giữ bảng không làm đổi con số nào. Nâng ngưỡng lên 0,56 thì đúng trang trong 8 đoạn đầu tăng từ 80 lên 82 trong 120 câu, nhưng số câu mất hết nguồn tăng từ 1 lên 2. Khác biệt quá nhỏ để đổi ngưỡng.

## Hệ quả

- Ngưỡng chỉ nhận ra câu **khác chủ đề**. Câu gần chủ đề mà kho không có đáp án, như "Học phí của trường năm học 2026-2027 là bao nhiêu?", phần lớn vẫn ra đoạn liên quan. Phần này do mô hình viết câu trả lời xử lý (ADR 0006): trong các câu gần lĩnh vực ở trên, nó nâng số câu báo thiếu căn cứ lên 10/10 câu `tune` và 7/8 câu `check` trên kho 1.005 tài liệu, nhưng chỉ còn 5/8 câu `check` trên kho đầy đủ (câu `tune` chưa hỏi lại). Chạy không có mô hình thì `status` của các câu đó là `null`, không phải `SUFFICIENT`.
- Câu hỏi tiếng Việt gõ không dấu dễ bị báo không có. Thông báo nhắc người dùng gõ đủ dấu.
- Chế độ `bm25` không có điểm gần nghĩa nên không có bước này.
- Đổi encoder hoặc khi bộ dev được duyệt thì phải chọn lại ngưỡng.
