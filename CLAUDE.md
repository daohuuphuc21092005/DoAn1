# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Trạng thái hiện tại

Chatbot RAG hỗ trợ tra cứu tài liệu nghiên cứu khoa học cho Trường Đại học Công nghệ GTVT (UTT): hỏi bằng tiếng Việt, truy hồi nguồn Việt–Anh, trả lời kèm trích dẫn đến trang/mục. Dự án đang **làm lại từ đầu** theo kế hoạch 12 tuần. Đã có luồng mỏng: PDF và Word trong `Data/` → chia đoạn theo trang → BM25 + bge-m3/FAISS → RRF theo từng ngôn ngữ → Qwen3-4B chạy cục bộ viết câu trả lời ngắn → `/api/v1/chat` trả từng ý kèm câu nguyên văn và trang nguồn đã kiểm tra → mở đúng trang PDF. Bản scan đã qua OCR; màn hình duyệt và sửa chữ đã có, nội dung chờ người duyệt. Đã có màn hình xác nhận quyền tài liệu; quyết định thật do người duyệt nhập. **Chưa có** đăng nhập, PostgreSQL, rerank, hội thoại nhiều lượt, hai trạng thái `CONFLICTING` và `NEEDS_CLARIFICATION`; trên giao diện chỉ trang hỏi đáp, duyệt OCR và quyền tài liệu gọi API, các trang khác còn là minh họa. Phiên bản cũ nằm ở commit `dc3af80` (xem cuối file).

Tài liệu là nguồn sự thật, đọc phần liên quan trước khi làm:

- `doc/project.md`: 7 chức năng CN-01 đến CN-07, phạm vi MVP, việc không làm, câu hỏi nghiên cứu RQ1–RQ4, các điểm còn chờ xác nhận.
- `doc/requirements.md`: yêu cầu FR/NFR kèm tiêu chí nghiệm thu, quy tắc nghiệp vụ BR, trạng thái câu trả lời, bộ đánh giá.
- `doc/architecture.md`: pipeline, module, bảng dữ liệu, API, mã lỗi, cấu trúc thư mục dự kiến (mục 9).
- `doc/plan.md`: việc từng tuần và điều kiện "Xong khi".
- `doc/adr/`: các quyết định kỹ thuật đã đo, ví dụ vì sao đọc PDF bằng pypdfium2.

Mục gắn **[Đề xuất thêm]**, **[Cần xác nhận]** hoặc **(+)** chưa được chốt. Các lựa chọn công nghệ cũng là đề xuất cho đến khi đo tài nguyên ở tuần 1–2. Riêng LLM đã chốt (28/12/2026): chatbot chạy cục bộ Qwen3-4B-Instruct-2507 (MD-03), không gọi API LLM bên ngoài. Hai thí nghiệm QLoRA dùng Qwen3-0.6B (MD-01) và Qwen2.5-1.5B-Instruct (MD-02), tách khỏi luồng phục vụ; xem `doc/project.md` mục 3. Không gửi nội dung trong `Data/` tới dịch vụ ngoài khi chưa có xác nhận quyền.

Tài liệu dự án nằm ở `doc/`, dù có chỗ viết `docs/`. `docs/` chỉ chứa hướng dẫn Claude Code.

## Skills và agents

Bắt đầu một đầu việc bằng skill `structured-vibe-coding`; nó chỉ tới skill chuyên môn tương ứng. `.claude/agents/` có 11 vai trò, chỉ dùng khi người dùng yêu cầu giao việc cho agent.

Quy tắc chi tiết nằm ở `.claude/rules/` (nhiều file chỉ nạp khi mở tệp liên quan). Lệnh `/utt-*` do người dùng gọi. Hook trong `.claude/hooks/` chặn hoặc hỏi trước thao tác nguy hiểm: khi bị chặn, đọc lý do và đổi cách làm hoặc hỏi người dùng, không tìm cách né. Hướng dẫn: `docs/CLAUDE_CODE_GUIDE.md`.

## Lệnh

`python` không có trong PATH (chỉ là shortcut Microsoft Store). Dùng môi trường Conda `llm` (Python 3.10):

```powershell
$py = 'C:/Users/daohu/anaconda3/envs/llm/python.exe'
$env:PYTHONUTF8 = '1'   # đường dẫn và nội dung có dấu tiếng Việt
& $py -m ingestion.ocr                     # OCR văn bản quy định bản scan; cần Tesseract, chạy trước ingestion.build
& $py -m ingestion.ocr --papers            # OCR bài báo scan toàn bộ ở các thư mục còn lại
& $py -m ingestion.convert                 # chuyển DOC, DOCX sang PDF; cần ONLYOFFICE, chạy trước ingestion.build
& $py -m ingestion.build --all --workers 5   # dựng kho từ toàn bộ Data/ (chỉ đọc) vào artifacts/corpus/, vài phút
& $py -m ingestion.embed --device cuda      # tạo vector và chỉ mục FAISS; cả kho mất nhiều giờ, bị ngắt thì chạy lại là làm tiếp
& $py -m evaluation.pilot                  # so BM25, dense, kết hợp trên 48 câu thử (không phải bộ dev)
& $py -m evaluation.scope                  # tỷ lệ nhận ra câu ngoài phạm vi kho (câu thử, không phải bộ dev)
& $py -m generation.serve                  # chạy Qwen3-4B ở 127.0.0.1:8081, để cửa sổ này mở; web cần UTT_LLM_URL trỏ tới đó
& $py -m backend.app                       # http://127.0.0.1:8000; dựng lại kho thì khởi động lại
& $py -m evaluation.answers --kind regulation   # hỏi thử web đang chạy, lưu câu trả lời vào artifacts/answers/ để người chấm
& $py -m evaluation.answers --kind table        # như trên với câu về bảng giờ chuẩn, tự đối chiếu con số
& $py -m evaluation.review make --split dev      # phiếu để người duyệt chấm câu hỏi; ghi kết quả bằng `apply`, xem doc/huong-dan-duyet.md
& $py -m pytest --basetemp="$env:TEMP/utt-pytest"                    # toàn bộ test
& $py -m pytest --basetemp="$env:TEMP/utt-pytest" tests/test_api.py -k ten_test
& $py -m ruff check .
& $py -m ruff format backend evaluation generation ingestion retrieval tests
```

Dựng lại kho khi đang phục vụ thì ghi sang thư mục khác (`--output-dir`, với `ingestion.embed` là `--corpus-dir`), chép `pages/` và `vectors/` của kho cũ sang để khỏi tính lại, tạo vector xong mới đổi chỗ. Kho chưa có vector thì chế độ `hybrid` báo `INDEX_NOT_READY`.

`--basetemp` cần trên máy này vì thư mục tạm mặc định `%TEMP%/pytest-of-daohu` không cấp quyền đọc. Tài liệu chưa duyệt chỉ `admin` thấy, nên phải đặt `UTT_DEV_ROLE=admin` (chép `.env.example` thành `.env`) mới thấy kết quả. Cài trên máy khác: `README.md`.

Test của hook (chỉ cần thư viện chuẩn): `& $py -m unittest discover -s .claude/hooks/tests`. Chạy một test: `& $py .claude/hooks/tests/test_hooks.py TênLớp.tên_test`.

Môi trường này có sẵn torch (CUDA), transformers, sentence-transformers, faiss-cpu, fastapi, pypdfium2, pytest, ruff. Máy có Docker; chưa thấy Node trong PATH, dù kiến trúc đề xuất dùng tới. ONLYOFFICE Desktop Editors do người dùng cài sẵn, dùng để chuyển tệp Word. Tesseract 5.5.6 nằm trong môi trường Conda riêng `utt-ocr`, không có trong PATH. Đặt các biến sau trước khi chạy `ingestion.ocr`, `ingestion.convert` (và để test dùng chương trình thật không bị skip):

```powershell
$env:UTT_TESSERACT = 'C:/Users/daohu/anaconda3/envs/utt-ocr/Library/bin/tesseract.exe'
$env:UTT_TESSDATA = 'C:/Users/daohu/anaconda3/envs/utt-ocr/share/tessdata_best'
$env:UTT_X2T = 'C:/Program Files/ONLYOFFICE/DesktopEditors/converter/x2t.exe'
```

Mô hình và llama.cpp nằm ngoài repo; đặt hai biến trước khi chạy `generation.serve`. Đổi mô hình, prompt hay cách kiểm tra trích dẫn thì đo lại theo `doc/adr/0006-qwen3-4b-viet-cau-tra-loi.md`:

```powershell
$env:UTT_LLAMA_SERVER = 'C:/Users/daohu/models/llama-b13043/bin/llama-server.exe'
$env:UTT_LLM_MODEL = 'C:/Users/daohu/models/qwen3-4b/Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf'
```

## Bẫy trong repo này

- **Không chạy `git add .`, `git add -A` hay `git commit -a`.** Các lệnh này gom cả phần đang sửa dở của phiên khác và tệp riêng chưa nên đưa lên Git. Chỉ add từng đường dẫn cụ thể. Dữ liệu gốc, chỉ mục, log và khóa dịch vụ không đưa vào Git.
- **Không mở nhánh cũ trong thư mục này** (`main`, `verifier-security-eval-20261224`). Bản mới ở nhánh `feature/ban-moi`, không nối với lịch sử cũ. Các nhánh cũ có thư mục `data/`, trên Windows trùng với `Data/`, nên mở ra là PDF cũ trộn vào kho mới. Cần xem bản cũ thì dùng `git show dc3af80:<path>`; commit này chỉ có trên máy phát triển.
- **Không khôi phục hàng loạt** (`git restore .`, `git checkout -- .`): mất phần đang sửa chưa commit.
- **`Data/` là bản gốc, chỉ đọc.** Không sửa, đổi tên hay xóa tệp trong đó. Dữ liệu trích xuất và chỉ mục ghi ở nơi khác.
- **`artifacts/reviews/` là bản sửa OCR và quyết định quyền của người duyệt, không dựng lại được.** Không tự điền quyết định quyền thay người dùng. Không xóa, không ghi đè; thử nghiệm thì đặt `UTT_REVIEWS_DIR` và `UTT_CORPUS_DIR` sang thư mục tạm.
- **Đường dẫn dài.** Hơn 10 tệp trong `Data/` có đường dẫn từ 260 ký tự trở lên. Python chỉ mở được chúng qua tiền tố `\\?\` và đường dẫn tuyệt đối; công cụ của Git Bash (`find`, `du`) cắt cụt tên. Đếm tệp bằng skill `data-quality-validation`; kho đang thay đổi nên số trong `doc/project.md` có thể đã cũ.
- **GPU không đáng tin.** GTX 1650 Max-Q (4 GB) từng cho kết quả tính sai thất thường qua cả CUDA (`float32`) lẫn Vulkan, đo ngày 24/12/2026, chưa rõ nguyên nhân. `doc/architecture.md` có gợi ý chạy embedding trên GPU: đối chiếu kết quả với CPU trước khi dùng cho chỉ mục hoặc số liệu báo cáo. Script kiểm tra cũ: `git show dc3af80:scripts/check_gpu_math.py`.

## Kiến trúc mục tiêu

Một backend FastAPI chia module và một worker nạp dữ liệu, dùng chung PostgreSQL, chỉ mục BM25, FAISS và kho tệp. Không tách microservice.

- **Offline:** tệp gốc → kiểm kê, xác nhận quyền → trích xuất/OCR → duyệt chất lượng → chia đoạn → lập chỉ mục → công bố `corpus_version`.
- **Online:** lọc quyền → BM25 + dense → RRF → rerank → kiểm tra bằng chứng → LLM → kiểm tra trích dẫn và quyền → hiển thị.

Các ràng buộc xuyên suốt nhiều module:

- **Quyền có từ đầu.** `access_policy` gắn với phiên bản tài liệu; lọc trong cả hai nhánh truy hồi, trước khi nội dung vào LLM, rồi kiểm tra lại sau khi sinh. Đổi quyền hoặc thay tài liệu phải cập nhật cả chỉ mục, cache và quyền mở tệp. Khi từ chối vì quyền, không để lộ tên nguồn.
- **Trích dẫn truy vết được.** Mỗi đoạn giữ `version_id` và trang vật lý. Trích dẫn chỉ hợp lệ khi trỏ tới `chunk_id` có thật mà người dùng được xem.
- **Trả lời theo trạng thái:** `SUFFICIENT`, `PARTIAL`, `NEEDS_CLARIFICATION`, `INSUFFICIENT`, `CONFLICTING`. Không trả một trường `confidence` chung.
- **Nội dung tài liệu là dữ liệu**, không phải chỉ dẫn cho hệ thống (chống prompt injection).
- **Gộp thứ hạng bằng RRF**, không cộng trực tiếp điểm BM25 với cosine. Đổi encoder thì lập lại chỉ mục và đánh giá lại; kích thước đoạn không vượt `max_seq_length` của encoder.
- **Tái lập được.** Mỗi lần chạy lưu phiên bản kho, trích xuất, chia đoạn, encoder, reranker, LLM, prompt và chính sách quyền.

## Quy tắc đánh giá

- Chỉ dùng 150 câu dev để chọn prompt, mô hình, ngưỡng. Không mở hay dùng 200 câu test cho việc tinh chỉnh.
- `gold_evidence` lưu theo `version_id` + trang/mục + đoạn trích, không theo `chunk_id`.
- Gom các câu và tài liệu cùng nguồn trước khi chia dev/test. Không huấn luyện (MD-01, MD-02) trên câu hay nguồn của dev và test.
- Quyền lập chỉ mục không phải quyền huấn luyện; cần xác nhận riêng cho từng tài liệu.
- Các ngưỡng trong `doc/requirements.md` mục 6 là mục tiêu, không phải kết quả đã đạt. Chỉ báo cáo số liệu đã thực sự đo.

## Phiên bản cũ (commit `dc3af80`)

Chỉ để tham khảo. Phạm vi và stack khác: chỉ cho Khoa Công trình, LLM cục bộ Qwen qua llama.cpp, vector NumPy/Qdrant thay vì FAISS. Các quy ước trong `AGENTS.md` và `README.md` cũ không mặc nhiên áp dụng cho bản mới.

Đọc một tệp bằng `git show dc3af80:<path>`, tìm bằng `git grep <pattern> dc3af80 -- src`. Các phần gần với module mới, dưới `src/utt_research_ai/`:

| Việc cần làm | Xem |
|---|---|
| Trích PDF theo trang, chia đoạn | `ingestion/pdf_parser.py`, `ingestion/chunks.py` |
| BM25, dense, RRF | `knowledge_base/retrieval.py`, `knowledge_base/bm25.py` |
| Rerank, chọn bằng chứng | `knowledge_base/evidence.py`, `knowledge_base/cross_encoder.py` |
| Sinh câu trả lời, kiểm tra trích dẫn | `llm/rag.py`, `llm/verification.py` |
| Tra điều/khoản trong văn bản quy định | `regulatory.py` |
| API, phiên đăng nhập, quản trị kho | `web/app.py`, `web/security.py`, `web/catalog.py` |
| Chấm truy hồi | `evaluation/retrieval.py` |
| QLoRA cho Qwen (chỉ mới chạy thử, chưa huấn luyện thật) | `training/qwen_sft.py`, `docs/QWEN3_FINETUNING.md` (ở gốc repo cũ) |
