# Kiến trúc hệ thống

Đề cương ghi các lựa chọn công nghệ là **đề xuất**, chốt sau đo tài nguyên ở tuần 1-2. Mục **[Đề xuất thêm]** không có trong đề cương.

## 1. Tổng quan

Một backend chia module + một worker xử lý dữ liệu. Chưa tách microservice.

```mermaid
flowchart LR
  UI[Web UI] --> API[FastAPI]
  API --> PG[(PostgreSQL)]
  API --> BM25[BM25 index]
  API --> FAISS[FAISS index]
  API --> LLM[Qwen3-4B local]
  API --> FS[(File storage)]
  W[Ingestion worker] --> FS
  W --> PG
  W --> BM25
  W --> FAISS
```

## 2. Pipeline

**Nạp dữ liệu (offline):** tệp gốc → kiểm kê, xác nhận quyền → trích xuất/OCR → kiểm tra chất lượng → chuẩn hóa, chia đoạn → chỉ mục BM25, vector, metadata → công bố `corpus_version`.

**Hỏi đáp (online):** kiểm tra quyền, nhận diện nhu cầu → BM25 + dense → RRF → rerank → kiểm tra bằng chứng → LLM sinh câu trả lời → kiểm tra trích dẫn, quyền → hiển thị, nhận phản hồi.

## 3. Công nghệ

| Thành phần | Lựa chọn | Ghi chú |
|---|---|---|
| Backend | Python, FastAPI | Theo đề cương |
| Database | PostgreSQL | Theo đề cương |
| Vector index | FAISS | Theo đề cương |
| Keyword index | BM25 riêng | **[Đề xuất thêm]** thử `bm25s` hoặc `rank_bm25`; full-text search của PostgreSQL không phải BM25 |
| Tách từ tiếng Việt | Thử trên dev | **[Đề xuất thêm]** ứng viên: `underthesea`, `pyvi` |
| Embedding | `BAAI/bge-m3` | Người dùng chọn 28/12/2026. So với `intfloat/multilingual-e5-base` và số đo: `adr/0002-tim-kiem-lai-bge-m3-faiss.md` |
| Reranker | So sánh có/không | **[Đề xuất thêm]** ứng viên: `BAAI/bge-reranker-v2-m3` |
| Đọc PDF có lớp chữ | `pypdfium2` | **[Đề xuất thêm]** đã đo trên kho thử, xem `adr/0001-doc-pdf-bang-pypdfium2.md` |
| OCR | Tesseract 5 (`vie`; bài báo dùng `vie+eng`) | Đang dùng cho văn bản quy định và bài báo bản scan, số đo ở `adr/0003-ocr-bang-tesseract.md`. PaddleOCR chưa thử |
| DOC/DOCX | Chuyển sang PDF một lần bằng ONLYOFFICE | **[Đề xuất thêm]** Bản PDF được giữ cố định để trích dẫn đến trang, xem `adr/0007-chuyen-tep-word-bang-onlyoffice.md` |
| LLM của chatbot | `Qwen/Qwen3-4B-Instruct-2507` chạy cục bộ (MD-03) | **[Nhóm chốt 28/12/2026]** Không dùng API LLM bên ngoài (Gemini, ChatGPT, Claude...). Đang dùng bản lượng tử hóa Q4_K_M; số đo và cách kiểm tra câu trả lời: `adr/0006-qwen3-4b-viet-cau-tra-loi.md` |
| LLM thí nghiệm | `Qwen/Qwen3-0.6B` (MD-01), `Qwen/Qwen2.5-1.5B-Instruct` (MD-02) | **[Nhóm chốt 28/12/2026]** Huấn luyện adapter bằng QLoRA, tách khỏi luồng phục vụ; xem `project.md` mục 3 |
| Huấn luyện | Transformers, PEFT, bitsandbytes | **[Đề xuất thêm]** NF4 4-bit, fp16 vì GTX 1650 không hỗ trợ bf16 |
| Chạy LLM | llama.cpp b13043 (chỉ CPU), tệp GGUF | Tiến trình riêng `python -m generation.serve`, chỉ lắng nghe `127.0.0.1`. Backend từ chối địa chỉ mô hình nằm ngoài máy |
| Frontend | Đề cương chưa nêu | **[Đề xuất thêm]** React + PDF.js cho khung bằng chứng |
| Job queue | Đề cương chưa nêu | **[Đề xuất thêm]** dùng bảng `ingestion_jobs`, chưa cần Redis/Celery |
| Deploy | Docker Compose | frontend, backend, postgres, worker; volume có backup |

**Tài nguyên:** đề cương giả định RAM ≥ 16 GB. **[Đề xuất thêm]** Với GPU 4 GB VRAM: chạy embedding/reranker theo batch nhỏ, fp16, không nạp đồng thời nếu thiếu VRAM; lập chỉ mục khối lượng lớn trên Colab/Kaggle chỉ khi dữ liệu được phép đưa lên; LLM chạy cục bộ.

**Bộ nhớ cho LLM:** đo ngày 28/12/2026 trên máy phát triển (6 nhân CPU, RAM 16 GB), Qwen3-4B Q4_K_M (tệp 2,5 GB) với context 4096 chiếm 3,0 GB RAM, đọc prompt 40–68 token/s và viết 11,7 token/s khi máy không chạy việc nặng khác; cách đo ở `adr/0006-qwen3-4b-viet-cau-tra-loi.md`. Ngày 30/12/2026, trên kho 3.557 tài liệu, máy chủ web ở chế độ `hybrid` dùng thêm 3,0–3,6 GB; chạy cùng nhau thì máy còn trống khoảng 1,5 GB khi đang mở trình duyệt và vài chương trình khác. Chưa đo cùng reranker. Thẻ mô hình ghi context tối đa 262.144 token; con số đó không dùng được với RAM này.

**Ba mô hình** đều dùng giấy phép Apache-2.0: [Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B), [Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct), [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507). Chỉ thẻ của Qwen2.5-1.5B nêu đích danh tiếng Việt, nên chất lượng tiếng Việt của cả ba phải đo.

**Lưu ý chunk size:** thử 300-600 token, overlap 50-100. Kiểm tra `max_seq_length` của encoder; ví dụ dòng e5 giới hạn 512 token nên đoạn dài hơn bị cắt.

## 4. Module

| Module | Trách nhiệm |
|---|---|
| `DocumentIngestion` | Nạp, kiểm tra định dạng, trích xuất/OCR, chất lượng, tiến độ |
| `CatalogAndAccess` | Tài liệu, phiên bản, vai trò, phạm vi truy cập |
| `Retrieval` | BM25, dense, RRF, lọc quyền |
| `RerankingAndEvidence` | Rerank, chọn nguồn, kiểm tra độ bao phủ |
| `AnswerGeneration` | Gọi LLM, câu trả lời có nguồn và trạng thái (`generation/answer.py`, `llm.py`, `prompt.py`; `rows.py` thêm tên mục vào từng dòng của bảng, kể cả khi bảng sang trang, trước khi đưa cho mô hình) |
| `CitationValidation` | Kiểm tra mã nguồn, vị trí, quyền, cấu trúc trích dẫn (`generation/citations.py`, gọi từ `answer.py`) |
| `Conversation / Feedback` | Lưu trao đổi, phản hồi, xóa lịch sử |
| `ResearchProjects` **[Đề xuất thêm]** | Đề tài, nhiệm vụ, tài liệu gắn kèm (CN-06) |
| `SurveyDesign` **[Đề xuất thêm]** | Bảng hỏi, thang đo, gợi ý câu hỏi (CN-07) |
| `Evaluation / Monitoring` | Chạy đánh giá, chỉ số, độ trễ, lỗi |

`ResearchProjects` hỏi `CatalogAndAccess` mỗi lần hiện tài liệu. `SurveyDesign` chỉ dùng `AnswerGeneration` cho phần gợi ý câu hỏi; soạn và xuất bảng hỏi vẫn chạy khi LLM lỗi.

## 5. Retrieval

- Mỗi nhánh lấy tối đa 30 kết quả, loại trùng.
- RRF: `score(d) = sum(1 / (c + rank_i(d)))`; chọn `c` trên dev. Không cộng trực tiếp điểm BM25 với cosine.
- Xếp hạng riêng từng ngôn ngữ rồi xen kẽ. Gộp chung thì đoạn cùng ngôn ngữ với câu hỏi đẩy hết nguồn tiếng Anh ra ngoài (đã đo, xem `adr/0002-tim-kiem-lai-bge-m3-faiss.md`).
- Hỏi bằng tiếng Việt thì nguồn tiếng Anh chỉ xếp theo dense, vì BM25 ở đó thường trùng chữ tình cờ. Câu không có dấu tiếng Việt vẫn dùng cả hai nhánh.
- Bỏ đoạn có cosine dưới ngưỡng, trừ đoạn chứa nguyên văn câu hỏi hoặc mã hiệu trong câu hỏi, và bảng đứng đầu nhánh từ khóa. Lý do, số đo và giới hạn: `adr/0005-nhan-ra-cau-ngoai-pham-vi.md`.
- Đưa 5-8 đoạn vào context, chỉnh trên dev; câu tổng hợp cần đa dạng nguồn. Hiện hiển thị 8 đoạn nhưng chỉ đưa 4 đoạn đầu cho LLM, vì đọc prompt trên CPU chiếm phần lớn thời gian chờ (`adr/0006-qwen3-4b-viet-cau-tra-loi.md`).
- Lọc quyền ngay trong truy vấn hoặc trước các bước sau.
- Đổi encoder thì phải lập lại chỉ mục và đánh giá lại.

## 6. Dữ liệu

| Bảng | Trường chính |
|---|---|
| `documents` | document_id, title, document_type, domain, language, authors, year, doi_or_url, source_family_id |
| `document_versions` | version_id, document_id, original_name, storage_key, file_hash, version_label, supersedes_id, access_policy, verification_status, effective_status |
| `chunks` | chunk_id, version_id, text, section, physical_page_start, physical_page_end, printed_page_label, extraction_method, quality_status |
| `embeddings` | chunk_id, encoder_id, encoder_version, vector_dimension, index_version |
| `users_and_roles` | user_id, role, group_id, status |
| `conversations_messages` | conversation_id, owner_id, message_id, role, content, created_at, retention_status |
| `answer_evidence` | answer_id, claim_id, chunk_id, cited_location, validation_status |
| `feedback` | feedback_id, answer_id, category, comment, reviewer_status |
| `eval_questions_runs` | question_id, task_type, split, source_group, gold_evidence, expected_action, run_id, configuration_id, answer, metrics |
| `ingestion_jobs` | job_id, version_id, stage, status, error_code, timestamps |

**[Đề xuất thêm]** khi viết schema thật:
- Tách `conversations` và `messages`; tách `eval_questions` và `eval_runs`.
- Thêm `answers` (đang được `answer_evidence`, `feedback` tham chiếu nhưng chưa có bảng).
- Thêm `rendered_hash` vào `document_versions` cho tệp Word: SHA-256 của bản PDF mà số trang trong trích dẫn trỏ tới. Đã có trong kho dạng tệp.
- Thêm `corpus_versions`, `groups`, bảng quyền theo nhóm, và `password_hash` cho tài khoản.
- Cho CN-06: `research_projects` (project_id, owner_id, title, created_at), `project_tasks` (task_id, project_id, title, done, position), `project_documents` (project_id, document_id).
- Cho CN-07: `surveys` (survey_id, owner_id, title), `survey_questions` (question_id, survey_id, position, text, type, options). Không có bảng phản hồi.

## 7. API

| Method | Path | Chức năng |
|---|---|---|
| POST | `/api/v1/chat` | Câu hỏi, conversation_id, bộ lọc → answer_id, nội dung, evidence[], trạng thái, phần thiếu |
| GET | `/api/v1/documents` | Tìm danh mục trong phạm vi được phép |
| GET | `/api/v1/documents/{id}/evidence` | Mở đoạn/trang sau kiểm tra quyền |
| POST | `/api/v1/admin/documents` | Nạp tệp, tạo job_id |
| GET | `/api/v1/jobs/{job_id}` | Tiến độ, trạng thái, lỗi |
| POST | `/api/v1/feedback` | Phản hồi theo answer_id |
| GET | `/api/v1/conversations/{id}` | Đọc hội thoại |
| DELETE | `/api/v1/conversations/{id}` | Xóa lịch sử |

**[Đề xuất thêm]** đề cương còn thiếu: `POST /api/v1/auth/login`, `GET /api/v1/conversations`, `POST /api/v1/admin/documents/{id}/approve`, `POST /api/v1/admin/access` (nhận nhiều tài liệu một lần, thay cho `PATCH /api/v1/admin/documents/{id}/access`), `POST /api/v1/admin/corpus/publish`. `/chat` cần nhận thêm `document_ids` cho tóm tắt/so sánh; `GET /documents` cần nhận thêm `author`. Cho CN-06, CN-07: `GET/POST /api/v1/projects`, `GET/PATCH/DELETE /api/v1/projects/{id}`, `GET/POST /api/v1/surveys`, `GET/PATCH/DELETE /api/v1/surveys/{id}`, `POST /api/v1/surveys/suggestions`; tất cả chỉ trả dữ liệu của chủ sở hữu.

Mỗi evidence: `document_id, version_id, chunk_id`, tên nguồn, trang/mục, đoạn trích, link mở có kiểm soát quyền, `extraction_method` (`text_layer` hoặc `ocr`; chữ OCR có thể sai dấu và số nên giao diện phải nhắc xem trang gốc), `quality_status` của trang (`ok` là lớp chữ thật, `needs_review` là chữ OCR chưa ai đối chiếu, `reviewed` là đã có người đối chiếu). Không trả trường `confidence` chung chung.

**Đã có code (28/12/2026)**, bản thử chưa có đăng nhập và chỉ nhận kết nối từ chính máy chạy máy chủ:

| Path | Dạng thật |
|---|---|
| `GET /health` | `status`, `index_ready`, `corpus_version` |
| `POST /api/v1/chat` | Nhận `question`, `document_ids` (tùy chọn). Trả một lần khi viết xong: `answer_id`, `status`, `answer[]`, `missing`, `notice`, `evidence[]`, `generation_error`, `corpus_version`, `retrieval_mode` (`hybrid` hoặc `bm25`), `llm_version`, `prompt_version` |
| `POST /api/v1/chat/stream` | Cùng đầu vào, trả dần `application/x-ndjson`, mỗi dòng một JSON có `type`: `sources` (nguồn vừa tìm được), `reading` (`done`, `total`: số token mô hình đã đọc), `claim` (một ý đã qua kiểm tra), `done` (bản đầy đủ như `/chat`). Đóng kết nối là dừng mô hình |
| `GET /api/v1/documents` | Nhận `q`, `domain`, `language`. Chưa lọc được theo tác giả và năm vì chưa ai xác minh hai trường này |
| `GET /api/v1/documents/{id}/evidence` | Trả tệp PDF, với tệp Word là bản PDF đã chuyển; link trong evidence kèm `#page=N` để trình duyệt nhảy tới trang |
| `GET /api/v1/me` | `role` của người dùng hiện tại, để giao diện biết nên hiện mục nào |

Câu trả lời của hai địa chỉ `/chat`:

- Mỗi mục trong `answer` có `text` (ý do mô hình viết), `quote` (trọn câu chứa phần mô hình chép, đúng chữ của tài liệu, `…` ở chỗ câu dài bị cắt; dòng của bảng có thêm tên mục ở đầu, ghi "(mục ở trang trước)" nếu tên đó nằm cuối trang trước) và `chunk_id` luôn có trong `evidence`. Không còn ý nào thì `answer` là `null`.
- `status`: `SUFFICIENT`; `PARTIAL` khi mô hình báo còn thiếu (`missing` nêu phần thiếu) hoặc có ý bị loại; `INSUFFICIENT` khi không có đoạn liên quan, mô hình không thấy câu trả lời, hoặc mọi ý đều bị loại; `null` khi chưa bật mô hình hoặc mô hình lỗi, tức có đoạn liên quan nhưng chưa biết chúng có trả lời được câu hỏi không. `NEEDS_CLARIFICATION` và `CONFLICTING` chưa có.
- Mô hình lỗi, quá giờ hay quá bận vẫn trả 200 kèm nguồn (NFR-06); `generation_error` là `MODEL_TIMEOUT` hoặc `SERVICE_UNAVAILABLE`.
- Quyền được kiểm tra lại trước khi đưa ra từng ý và ở dòng cuối, nên `done` có thể ít ý, ít nguồn hơn các dòng trước. Giao diện phải thay toàn bộ bằng `done`.

Duyệt chữ OCR, chỉ vai trò `admin`; vai trò khác luôn nhận 403 `ACCESS_DENIED`, không phân biệt tài liệu có thật hay không. Vì chưa có phiên đăng nhập, các địa chỉ này từ chối yêu cầu có `Origin` khác máy chủ:

| Path | Dạng thật |
|---|---|
| `GET /api/v1/admin/ocr` | `items[]` các tài liệu có trang OCR (số trang, số trang đã duyệt, `approved`, `unpublished`) và `publish` (`idle`, `running`, `done`, `failed`, kèm thông báo) |
| `GET /api/v1/admin/documents/{id}/ocr` | Như một mục ở trên, thêm `pages[]`: số trang, trạng thái (`needs_review`, `draft`, `reviewed`), số từ máy không chắc |
| `GET /api/v1/admin/documents/{id}/ocr/{page}` | `text` đang dùng, `ocr_text` máy đọc, `status`, `turns` (số lần xoay 90° ngược chiều kim đồng hồ), `doubtful[]` (từ, vị trí trong `ocr_text`, khung trên ảnh) |
| `PUT /api/v1/admin/documents/{id}/ocr/{page}` | Nhận `text` (tối đa 20.000 ký tự), `status` là `draft` hoặc `reviewed` |
| `GET /api/v1/admin/documents/{id}/ocr/{page}/image` | Ảnh PNG của trang; `turns` từ 0 đến 3 |
| `POST /api/v1/admin/documents/{id}/approve` | Nhận `approved`. Còn trang chưa duyệt thì 409 `OCR_REVIEW_REQUIRED` |
| `POST /api/v1/admin/corpus/publish` | Trả 202 rồi chạy nền: xử lý lại các tài liệu có bản duyệt thay đổi, ghi kho mới, đổi sang kho mới. Lỗi thì kho cũ vẫn phục vụ |

Quyền dùng tài liệu, cùng quy tắc chỉ `admin` như trên. Lý do và giới hạn ở `adr/0004-quyen-tai-lieu-de-ngoai-kho.md`:

| Path | Dạng thật |
|---|---|
| `GET /api/v1/admin/access` | `items[]` mọi tài liệu: `access_policy` (`internal`, `restricted`, `unverified`), `content_status` (`approved`, `needs_check`, `needs_ocr_review`), `open_to_members`, `may_train`, `basis`, `decided_by`, `decided_at`, `license` (câu nhắc tới Creative Commons do máy tìm trong tệp: `code`, `page`, `text`, `about_itself`; `null` khi không có). `license` chỉ là gợi ý, không tham gia lọc quyền |
| `POST /api/v1/admin/access` | Nhận `document_ids[]` (1 đến 5.000), `access_policy`, `basis` (tối đa 500 ký tự, bắt buộc với `internal`), `may_train` (chỉ với `internal`), `content_checked`. Có mã không tồn tại thì 404 và không ghi gì. Trả các mục vừa đổi; có hiệu lực ở yêu cầu kế tiếp |

Quy tắc của bước duyệt:

- Bản sửa nằm ở `artifacts/reviews/ocr/<file_hash>.json`, tách khỏi kết quả OCR và khỏi kho, nên chạy lại OCR hay dựng lại kho không làm mất.
- Chỉ trang `reviewed` vào kho; bản nháp thì chưa. Không trang nào có lớp chữ thật bị thay.
- Xác nhận cả tài liệu đổi `verification_status` thành `approved`. Rút xác nhận hoặc đưa một trang về nháp thì tài liệu ẩn ngay với vai trò khác, không chờ cập nhật kho. `access_policy` không đổi: duyệt chữ không phải xác nhận quyền.

## 8. Lỗi và logging

Mã lỗi: `FILE_UNSUPPORTED`, `EXTRACTION_FAILED`, `OCR_REVIEW_REQUIRED`, `INDEX_NOT_READY`, `ACCESS_DENIED`, `NO_EVIDENCE`, `MODEL_TIMEOUT`, `SERVICE_UNAVAILABLE`. **[Đề xuất thêm]** `INVALID_REQUEST` cho dữ liệu gửi lên sai dạng hoặc địa chỉ không tồn tại.

Dạng lỗi chung: `{"error": {"code", "message", "request_id"}}`. Tài liệu không tồn tại và tài liệu ngoài quyền cùng trả 404 `ACCESS_DENIED`, để không lộ kho có gì.

Log: request_id, phiên bản kho/model/prompt, loại nhiệm vụ, số đoạn, thời gian từng bước, token, mã lỗi.

Version mỗi lần chạy: `corpus_version, extraction_version, chunking_config, encoder_version, reranker_version, llm_version, prompt_version, access_policy_version`.

## 9. Cấu trúc repository

```
repo/
├── backend/
├── frontend/
├── ingestion/
├── retrieval/
├── generation/    # prompt, gọi LLM cục bộ, kiểm tra trích dẫn
├── evaluation/
├── training/      # [Đề xuất thêm] mã cho MD-01, MD-02; không chứa trọng số hay dữ liệu
├── configs/
├── deployment/
└── docs/
```

Dữ liệu gốc, chỉ mục, tập huấn luyện, adapter, log và khóa dịch vụ **không** đưa vào Git.
