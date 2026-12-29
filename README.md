# UTT Research AI

Chatbot tra cứu tài liệu nghiên cứu khoa học cho Trường Đại học Công nghệ GTVT (UTT). Phạm vi và kế hoạch nằm ở `doc/`.

## Hiện làm được gì

Hỏi một câu tiếng Việt, nhận câu trả lời ngắn do mô hình Qwen3-4B chạy ngay trên máy viết. Mỗi ý kèm trọn câu nguyên văn trong tài liệu và đường dẫn mở đúng trang PDF; nguồn gồm cả tài liệu tiếng Anh. Kho không có câu trả lời thì hệ thống báo thiếu căn cứ.

Ý nào không khớp câu trong nguồn, lệch số liệu hoặc nhầm trường hợp ("trên 03 người" với "03 người") thì bị loại. Mô hình vẫn có thể hiểu sai câu nó chép hoặc trả lời chưa trúng ý, nên hãy đọc câu trích và mở trang nguồn trước khi dùng. Chưa bật mô hình thì trang hỏi đáp chỉ đưa ra các đoạn nguồn.

Bản scan đọc được qua OCR; nguồn loại này có ghi chú vì chữ có thể sai dấu và số. Quản trị viên đối chiếu với ảnh trang và sửa ở mục **Duyệt chữ OCR**.

Chưa có: đăng nhập, PostgreSQL, rerank, hội thoại nhiều lượt; hệ thống cũng chưa tự nhận ra nguồn mâu thuẫn hay câu hỏi mơ hồ. Trên giao diện, chỉ trang hỏi đáp và hai trang quản trị (duyệt chữ OCR, quyền tài liệu) dùng dữ liệu thật; các trang tìm kiếm, quy định và phân tích tài liệu còn là minh họa.

## Cài đặt

Cần Python 3.10 trở lên. Chạy trong PowerShell, tại thư mục gốc của repo:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
$env:PYTHONUTF8 = '1'
```

Trên WSL2 hoặc Linux, thay hai dòng đầu bằng `python3 -m venv .venv` và `source .venv/bin/activate`, `Copy-Item` bằng `cp`, dòng cuối bằng `export PYTHONUTF8=1`.

## Chạy

1. Đặt kho PDF, DOC, DOCX vào `Data/`, mỗi lĩnh vực một thư mục con. Kho không nằm trong Git.
2. Tải mô hình tìm theo nghĩa `BAAI/bge-m3`, chỉ làm một lần (khoảng 2,2 GB từ huggingface.co, giấy phép MIT):

   ```powershell
   python -m retrieval.encoder
   ```

   Chỉ bước này và các bước tải ở mục 3, 4, 7 cần mạng. Bước chia đoạn cũng dùng tokenizer của mô hình này.
3. Nhận dạng chữ ở bản scan (bỏ qua được; khi đó bản scan không vào kho). Cần [Tesseract 5](https://tesseract-ocr.github.io/tessdoc/Installation.html) và hai tệp đặt chung trong một thư mục riêng, đều dùng giấy phép Apache-2.0: [`vie.traineddata`](https://github.com/tesseract-ocr/tessdata_best/blob/9ddc24e750eec0994223a9edc3fcb434a2244f3b/vie.traineddata) (12 MB) và [`eng.traineddata`](https://github.com/tesseract-ocr/tessdata_fast/blob/main/eng.traineddata) (4 MB):

   ```powershell
   $env:UTT_TESSERACT = 'C:/duong/dan/tesseract.exe'   # bỏ dòng này nếu tesseract đã có trong PATH
   $env:UTT_TESSDATA = 'C:/thu/muc/chua/hai/tep'
   python -m ingestion.ocr            # văn bản quy định
   python -m ingestion.ocr --papers   # bài báo scan toàn bộ ở các thư mục còn lại
   ```

   Chạy trên máy, không gửi tài liệu ra ngoài. Lệnh in ra các trang nên duyệt trước. Chạy lại thì chỉ làm trang còn thiếu.
4. Chuyển tệp Word sang PDF (bỏ qua được; khi đó tệp Word không vào kho). Cần [ONLYOFFICE Desktop Editors](https://www.onlyoffice.com/download-desktop.aspx) đã mở ít nhất một lần:

   ```powershell
   $env:UTT_X2T = 'C:/Program Files/ONLYOFFICE/DesktopEditors/converter/x2t.exe'
   python -m ingestion.convert
   ```

5. Dựng kho:

   ```powershell
   python -m ingestion.build --all --workers 5
   ```

   Lệnh chỉ đọc `Data/`, ghi kết quả vào `artifacts/corpus/`. `report.json` ở đó cho biết từng tệp được lập chỉ mục, bị trùng, bị lỗi hay cần OCR. Muốn một kho thử nhỏ thì thay `--all` bằng `--limit 50`; chọn thư mục bằng `--folder "Tên thư mục"` (lặp lại được).

   Đo ngày 28/12/2026 trên máy 12 luồng CPU với 3.557 tệp: dưới 4 phút ở lần đầu, 2 phút 30 giây khi chữ các trang đã có đệm, được 171.525 đoạn.

6. Tạo vector cho kho (bỏ `--device cuda` nếu máy không có GPU NVIDIA; CPU chậm hơn nhiều):

   ```powershell
   python -m ingestion.embed --device cuda
   ```

   Kho lớn mất nhiều giờ, màn hình báo thời gian còn lại. Đo ngày 28–30/12/2026 với GTX 1650 Max-Q: khoảng 105.000 đoạn mất 8,4 giờ, thêm 36 phút đối chiếu với CPU. Đừng bật mô hình ở bước 7 trong lúc này: trên máy phát triển, máy nóng lên làm việc tạo vector chậm khoảng một nửa.

   Bị ngắt hay tắt máy thì chạy lại lệnh này, phần đã tính được giữ. Dựng lại kho cũng phải chạy lại, nhưng đoạn không đổi thì không tính lại. Muốn dùng ngay chỉ với tìm từ khóa, bỏ qua bước này và đặt `UTT_RETRIEVAL_MODE=bm25` trong `.env`.

7. Bật mô hình viết câu trả lời (bỏ qua được; khi đó hệ thống chỉ đưa ra nguồn). Cần khoảng 3,5 GB RAM trống, chưa tính máy chủ web ở bước 8:

   - Tải tệp [`Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf`](https://huggingface.co/bartowski/Qwen_Qwen3-4B-Instruct-2507-GGUF/blob/ae44f08e1392f39c0e474af10c3ff8355c8b6688/Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf) (2,5 GB, Apache-2.0).
   - Tải llama.cpp [bản b13043](https://github.com/ggml-org/llama.cpp/releases/tag/b13043) (MIT) rồi giải nén. Windows dùng `llama-b13043-bin-win-cpu-x64.zip`, 26 MB.

   ```powershell
   $env:UTT_LLAMA_SERVER = 'C:/duong/dan/llama-server.exe'
   $env:UTT_LLM_MODEL = 'C:/duong/dan/Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf'
   python -m generation.serve
   ```

   Lệnh kiểm tra mã SHA-256 của tệp mô hình rồi chạy ở `127.0.0.1:8081`, không gửi gì ra ngoài. Để cửa sổ này mở và làm bước 8 ở cửa sổ khác. Địa chỉ của mô hình nằm ở `UTT_LLM_URL` trong `.env`.

8. Chạy máy chủ rồi mở <http://127.0.0.1:8000>:

   ```powershell
   python -m backend.app
   ```

   Với kho 3.557 tệp, máy chủ sẵn sàng sau khoảng 40–50 giây và dùng 3–3,6 GB RAM, cộng thêm 3,1 GB của mô hình ở bước 7. Máy 16 GB chạy được cả hai nhưng nên đóng bớt chương trình khác. Vẫn thiếu bộ nhớ thì đặt `UTT_RETRIEVAL_MODE=bm25` để chỉ tìm theo từ khóa: khoảng 1,3 GB, nhưng hỏi tiếng Việt sẽ không ra tài liệu tiếng Anh.

   Dựng lại kho thì phải khởi động lại máy chủ.

## Duyệt chữ OCR

Mục này chỉ hiện khi `UTT_DEV_ROLE=admin`.

1. Mở **Duyệt chữ OCR**, chọn tài liệu. Màn hình mở trang có nhiều từ máy không chắc nhất.
2. Đối chiếu ảnh trang với ô chữ và sửa. Bấm một từ trong danh sách để thấy chỗ của nó. Danh sách này không đủ: máy cũng sai ở những từ nó cho là chắc, nhất là số và dấu.
3. Bấm **Duyệt trang này**. Còn dở thì **Lưu nháp**.
4. Về danh sách, bấm **Cập nhật kho tìm kiếm** để trang hỏi đáp dùng chữ đã sửa. Không phải khởi động lại máy chủ, nhưng hãy **tắt `generation.serve` trước**: với kho 3.557 tài liệu ở chế độ `hybrid`, bước này mất khoảng 1 phút và cần tới 5,6 GB RAM, không đủ chỗ cho mô hình trên máy 16 GB. Đợi xong rồi bật lại. Trong lúc cập nhật, trang hỏi đáp vẫn dùng được nhưng chậm hơn.

Bản sửa nằm ở `artifacts/reviews/`. Thư mục này không có trong Git và không dựng lại được, nên hãy sao lưu; các thư mục khác trong `artifacts/` thì tạo lại được. Nếu máy chủ chạy ở chế độ `bm25`, sau khi cập nhật kho cần chạy lại `python -m ingestion.embed` trước khi chuyển sang `hybrid`.

## Quyền xem

Bản thử chưa có đăng nhập, nên máy chủ chỉ nhận kết nối từ chính máy đang chạy. Vai trò lấy từ `UTT_DEV_ROLE` trong `.env`.

Tài liệu mới nạp luôn ở trạng thái chưa duyệt, chưa xác nhận quyền, và chỉ vai trò `admin` thấy được. Để `student` và `lecturer` thấy một tài liệu, cần đủ hai việc:

1. **Quyền:** ở mục **Quyền tài liệu**, chọn tài liệu, chọn "Được phép dùng" và ghi căn cứ (công văn, giấy phép, người cho phép). Có thể lọc theo tên, thư mục rồi quyết định cho cả nhóm. Quyền huấn luyện mô hình là ô riêng. Ô lọc "Giấy phép ghi trong tệp" tìm sẵn các tệp có nhắc tới Creative Commons và hiện câu gốc kèm số trang; đây là gợi ý do máy đọc, người duyệt vẫn phải tự xác nhận.
2. **Nội dung:** tài liệu có lớp chữ thì tích "Tôi đã mở xem các tài liệu này và nội dung đúng". Bản scan thì duyệt hết các trang ở mục **Duyệt chữ OCR**, xác nhận cả tài liệu, rồi cập nhật kho.

Cấp và thu hồi có hiệu lực ngay, không phải dựng lại kho hay khởi động lại. Tệp trong `Data/` được thay bằng bản khác thì phải xác nhận lại. Muốn xem thử như sinh viên, đặt `UTT_DEV_ROLE=student` rồi khởi động lại.

Quyết định lưu ở `artifacts/reviews/access.jsonl`, mỗi thay đổi một dòng. Hãy sao lưu cùng bản sửa OCR.

## Kiểm tra

```powershell
python -m pytest
python -m ruff check .
python -m ruff format --check backend evaluation generation ingestion retrieval tests
```

## Cấu trúc

| Thư mục | Nội dung |
|---|---|
| `ingestion/` | Trích chữ theo trang, OCR bản scan, chuyển tệp Word, lưu bản duyệt, chia đoạn, dựng và cập nhật kho |
| `retrieval/` | Định dạng kho, quy tắc quyền, BM25, encoder, FAISS, gộp kết quả |
| `generation/` | Prompt, gọi mô hình cục bộ, kiểm tra trích dẫn và số liệu, xếp trạng thái câu trả lời |
| `evaluation/` | Bộ câu hỏi dev và test không có trong kho công khai này. Phép thử nhanh so các cách tìm: `python -m evaluation.pilot`; đo việc nhận ra câu ngoài phạm vi: `python -m evaluation.scope`; hỏi thử và lưu câu trả lời để chấm: `python -m evaluation.answers --kind regulation` (`--kind table` là các câu về bảng quy đổi giờ chuẩn, tự đối chiếu con số) |
| `backend/app/` | API FastAPI |
| `frontend/`, `assets/` | Giao diện tĩnh |
| `tests/` | Test, dùng PDF tự tạo |
| `doc/` | Phạm vi, yêu cầu, kiến trúc, kế hoạch |
