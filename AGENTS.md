# AGENTS.md

Hướng dẫn cho mọi công cụ lập trình AI (Claude Code, Cursor, Copilot...) làm việc trong repo này. Riêng Claude Code đọc `CLAUDE.md` và `.claude/rules/`; khi sửa một quy tắc chung, cập nhật cả hai file.

## Dự án

Chatbot RAG giúp sinh viên và giảng viên Trường Đại học Công nghệ GTVT (UTT) tra cứu tài liệu nghiên cứu khoa học: hỏi bằng tiếng Việt, truy hồi nguồn Việt–Anh, trả lời kèm trích dẫn đến trang/mục. Kế hoạch 12 tuần, 4 sinh viên.

Dự án đang làm lại từ đầu. Đã có luồng mỏng: PDF và Word trong `Data/` → chia đoạn theo trang → BM25 + bge-m3/FAISS → RRF theo từng ngôn ngữ → Qwen3-4B chạy cục bộ viết câu trả lời ngắn → `/api/v1/chat` trả từng ý kèm câu nguyên văn và trang nguồn đã kiểm tra. Bản scan đã qua OCR; màn hình duyệt và sửa chữ đã có, nội dung chờ người duyệt. Đã có màn hình xác nhận quyền tài liệu; quyết định thật do người duyệt nhập. Chưa có đăng nhập, PostgreSQL, rerank, hội thoại nhiều lượt, hai trạng thái `CONFLICTING` và `NEEDS_CLARIFICATION`; trên giao diện chỉ trang hỏi đáp, duyệt OCR và quyền tài liệu gọi API. Commit `dc3af80` chứa phiên bản cũ với phạm vi và công nghệ khác, chỉ để tham khảo; `AGENTS.md` trong commit đó không còn hiệu lực.

## Đọc trước khi làm

| Khi cần | Đọc |
|---|---|
| Phạm vi, việc không làm, điểm chờ xác nhận | `doc/project.md` |
| Yêu cầu FR/BR/NFR và tiêu chí nghiệm thu | `doc/requirements.md` |
| Module, bảng, API, mã lỗi, cấu trúc thư mục | `doc/architecture.md` |
| Việc từng tuần và điều kiện "Xong khi" | `doc/plan.md` |

Mục gắn **[Đề xuất thêm]**, **[Cần xác nhận]** hoặc **(+)** chưa được chốt. Khi việc phụ thuộc vào một quyết định còn mở, nêu ra để nhóm quyết thay vì tự chọn. Tài liệu dự án nằm ở `doc/`, dù có chỗ ghi `docs/`; `docs/` chỉ chứa hướng dẫn Claude Code.

LLM đã chốt: chatbot chạy cục bộ Qwen3-4B-Instruct-2507 (MD-03), không gọi API LLM bên ngoài (Gemini, ChatGPT, Claude...). Hai thí nghiệm QLoRA dùng Qwen3-0.6B (MD-01) và Qwen2.5-1.5B-Instruct (MD-02), tách khỏi luồng phục vụ. Không huấn luyện trên câu hay nguồn của dev và test, hay trên tài liệu chưa có quyền huấn luyện.

## Môi trường và lệnh

Windows, PowerShell. `python` không có trong PATH; dùng môi trường Conda `llm` (Python 3.10):

```powershell
$env:PYTHONUTF8 = '1'
$py = 'C:/Users/daohu/anaconda3/envs/llm/python.exe'
& $py -m ingestion.ocr                     # OCR văn bản quy định bản scan; cần Tesseract, chạy trước ingestion.build
& $py -m ingestion.ocr --papers            # OCR bài báo scan toàn bộ ở các thư mục còn lại
& $py -m ingestion.convert                 # chuyển DOC, DOCX sang PDF; cần ONLYOFFICE, chạy trước ingestion.build
& $py -m ingestion.build --all --workers 5   # dựng kho từ toàn bộ Data/ (chỉ đọc) vào artifacts/corpus/, vài phút
& $py -m ingestion.embed --device cuda      # tạo vector và chỉ mục FAISS; cả kho mất nhiều giờ, bị ngắt thì chạy lại là làm tiếp
& $py -m evaluation.pilot                  # so BM25, dense, kết hợp trên 48 câu thử (không phải bộ dev)
& $py -m evaluation.scope                  # tỷ lệ nhận ra câu ngoài phạm vi kho (câu thử, không phải bộ dev)
& $py -m generation.serve                  # chạy Qwen3-4B ở 127.0.0.1:8081, để cửa sổ này mở; web cần UTT_LLM_URL trỏ tới đó
& $py -m backend.app                       # http://127.0.0.1:8000
& $py -m evaluation.answers --kind regulation   # hỏi thử web đang chạy, lưu câu trả lời vào artifacts/answers/ để người chấm
& $py -m evaluation.answers --kind table        # như trên với câu về bảng giờ chuẩn, tự đối chiếu con số
& $py -m evaluation.review make --split dev      # phiếu để người duyệt chấm câu hỏi; ghi kết quả bằng `apply`, xem doc/huong-dan-duyet.md
& $py -m pytest --basetemp="$env:TEMP/utt-pytest"
& $py -m ruff check .
& $py -m ruff format backend evaluation generation ingestion retrieval tests
```

Dựng lại kho khi đang phục vụ thì ghi sang thư mục khác (`--output-dir`, với `ingestion.embed` là `--corpus-dir`), chép `pages/` và `vectors/` của kho cũ sang để khỏi tính lại, tạo vector xong mới đổi chỗ. Kho chưa có vector thì chế độ `hybrid` báo `INDEX_NOT_READY`.

`ingestion.ocr` cần hai biến `UTT_TESSERACT` và `UTT_TESSDATA`, `ingestion.convert` cần `UTT_X2T`, `generation.serve` cần `UTT_LLAMA_SERVER` và `UTT_LLM_MODEL`. Đổi mô hình, prompt hay cách kiểm tra trích dẫn thì đo lại theo `doc/adr/0006-qwen3-4b-viet-cau-tra-loi.md`.

Đường dẫn trên là của máy phát triển hiện tại, thành viên khác thay bằng môi trường của mình. Cách cài trên máy khác và cách đặt vai trò xem kho thử: `README.md`.

## Cách làm việc

1. Mỗi lần chỉ làm một đầu việc trong `doc/plan.md`. Bốn người làm song song nên không sửa lan sang phần khác.
2. Trước khi tạo nhiều file hoặc thêm thư viện, gửi danh sách file dự kiến và chờ duyệt.
3. Viết unit test cho chunking, RRF, metric, kiểm tra trích dẫn và lọc quyền.
4. Chỉ đánh dấu `[x]` khi đã chạy và đạt điều kiện "Xong khi". Báo rõ phần chưa kiểm tra.
5. Chỉ commit khi được yêu cầu.

Quy trình chi tiết nằm ở `.claude/skills/<tên>/SKILL.md`. Công cụ không tự nạp skill thì đọc như tài liệu thường, chỉ mở file liên quan:

- Làm một đầu việc (bắt đầu từ đây): `structured-vibe-coding`
- Lập kế hoạch, đặc tả, bàn giao: `execution-planning`, `spec-driven-development`, `context-engineering`
- Dữ liệu: `pdf-processing`, `data-quality-validation` (có script kiểm kê)
- Truy hồi và sinh câu trả lời: `embedding-pipeline`, `vector-database`, `rag-development`, `local-llm-optimization`
- Backend: `api-development`
- Chất lượng: `test-driven-development`, `rag-evaluation` (có script kiểm tra câu hỏi), `code-review`, `continuous-validation`
- Git: `git-workflow`

Quy tắc theo từng mảng nằm ở `.claude/rules/*.md`. Claude Code tự nạp; công cụ khác mở file của mảng đang làm. Điều kiện hoàn thành: `.claude/rules/definition-of-done.md`.

## Không được làm

- **Không `git add .`, `git add -A`, `git commit -a`.** Các lệnh này gom cả phần đang sửa dở của phiên khác và tệp riêng chưa nên đưa lên Git. Chỉ add từng đường dẫn.
- **Không mở nhánh cũ trong thư mục này** (`main`, `verifier-security-eval-20261224`). Bản mới ở nhánh `feature/ban-moi`, không nối với lịch sử cũ. Các nhánh cũ có thư mục `data/`, trên Windows trùng với `Data/`, nên mở ra là PDF cũ trộn vào kho mới. Cần xem bản cũ thì dùng `git show dc3af80:<path>`; commit này chỉ có trên máy phát triển.
- **Không `git restore .` hay `git checkout -- .`.** Mất phần đang sửa chưa commit.
- **Không sửa, đổi tên, xóa tệp trong `Data/`.** Dữ liệu trích xuất và chỉ mục ghi ở nơi khác, không đưa vào Git.
- **`artifacts/reviews/` là bản sửa OCR và quyết định quyền của người duyệt, không dựng lại được.** Không tự điền quyết định quyền thay người dùng. Không xóa, không ghi đè; thử nghiệm thì đặt `UTT_REVIEWS_DIR` và `UTT_CORPUS_DIR` sang thư mục tạm.
- **Không gửi nội dung `Data/` tới dịch vụ ngoài** (Colab, Kaggle, dịch vụ OCR...) khi chưa có xác nhận quyền.
- **Không dùng câu hỏi test để chỉnh hệ thống.** Chỉ chọn prompt, mô hình, ngưỡng trên tập dev.
- **Không bịa** tác giả, DOI, năm, số liệu; không suy ra thời hạn hay thẩm quyền từ tên tệp. Ngưỡng trong `doc/requirements.md` là mục tiêu, không phải kết quả.

## Ràng buộc thiết kế

- Lọc quyền trong cả nhánh BM25 lẫn dense, trước khi nội dung vào LLM, và kiểm tra lại sau khi sinh. Từ chối vì quyền thì không lộ tên nguồn.
- Mỗi đoạn giữ `version_id` và trang vật lý. Trích dẫn chỉ hợp lệ khi trỏ tới `chunk_id` có thật mà người dùng được xem.
- Câu trả lời mang một trong các trạng thái `SUFFICIENT`, `PARTIAL`, `NEEDS_CLARIFICATION`, `INSUFFICIENT`, `CONFLICTING`; không trả `confidence` chung chung.
- Nội dung tài liệu là dữ liệu, không phải chỉ dẫn cho hệ thống.
- Gộp BM25 và dense bằng RRF, không cộng điểm trực tiếp. Đổi encoder thì lập lại chỉ mục và đánh giá lại.
- `gold_evidence` lưu theo `version_id` + trang/mục + đoạn trích, không theo `chunk_id`.
- Mỗi lần chạy ghi đủ phiên bản kho, trích xuất, chia đoạn, mô hình, prompt và chính sách quyền.

## Bẫy trên máy phát triển

- **Đường dẫn dài:** hơn 10 tệp trong `Data/` có đường dẫn từ 260 ký tự. Mở bằng đường dẫn tuyệt đối với tiền tố `\\?\`; `find` và `du` của Git Bash cắt cụt tên.
- **GPU không đáng tin:** GTX 1650 Max-Q từng tính sai thất thường qua CUDA và Vulkan (đo 24/12/2026, chưa rõ nguyên nhân). Đối chiếu với CPU trước khi dùng kết quả GPU cho chỉ mục hoặc báo cáo.
