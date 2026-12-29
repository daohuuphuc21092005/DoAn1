"""Dạng dữ liệu vào và ra của API. Không trả storage_key hay điểm số."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from generation.answer import ErrorCode as GenerationError
from retrieval.access import Role
from retrieval.service import Mode

AnswerStatus = Literal["SUFFICIENT", "PARTIAL", "NEEDS_CLARIFICATION", "INSUFFICIENT", "CONFLICTING"]


class Health(BaseModel):
    status: Literal["ok"]
    index_ready: bool
    corpus_version: str | None


class Me(BaseModel):
    role: Role


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    document_ids: list[str] | None = Field(default=None, min_length=1, max_length=20)


class Evidence(BaseModel):
    document_id: str
    version_id: str
    chunk_id: str
    source_name: str
    page: int
    excerpt: str
    url: str
    verification_status: str
    # ocr: chữ nhận dạng từ ảnh scan, có thể sai dấu và số; phải đối chiếu trang gốc.
    extraction_method: Literal["text_layer", "ocr"]
    # Chỉ nói về chữ của trang này: ok là lớp chữ thật, reviewed là chữ OCR đã có người đối chiếu.
    quality_status: Literal["ok", "needs_review", "reviewed"]


class ClaimOut(BaseModel):
    """Một ý của câu trả lời. chunk_id luôn có trong evidence của cùng câu trả lời."""

    text: str
    # Câu trong tài liệu làm căn cứ, đúng chữ của tài liệu, để người đọc đối chiếu.
    quote: str
    chunk_id: str


class ChatResponse(BaseModel):
    answer_id: str
    # None: đã tìm được đoạn nhưng chưa có mô hình đánh giá chúng có trả lời được câu hỏi hay không.
    status: AnswerStatus | None
    # None: chưa bật mô hình, mô hình lỗi, hoặc nguồn không có câu trả lời.
    answer: list[ClaimOut] | None
    # Phần câu hỏi mà nguồn không trả lời được, chỉ có với PARTIAL.
    missing: str | None
    notice: str
    evidence: list[Evidence]
    # Mô hình lỗi thì vẫn trả danh sách nguồn (NFR-06).
    generation_error: GenerationError | None
    corpus_version: str
    # Cách tìm đã dùng cho câu hỏi này, để đối chiếu khi đánh giá.
    retrieval_mode: Mode
    llm_version: str | None
    prompt_version: str | None


class StreamSources(BaseModel):
    """Đã có nguồn, mô hình bắt đầu đọc."""

    type: Literal["sources"] = "sources"
    response: ChatResponse


class StreamReading(BaseModel):
    """Mô hình đã đọc bao nhiêu token của các đoạn nguồn."""

    type: Literal["reading"] = "reading"
    done: int
    total: int


class StreamClaim(BaseModel):
    type: Literal["claim"] = "claim"
    claim: ClaimOut


class StreamDone(BaseModel):
    """Bản cuối, thay cho mọi thứ đã gửi trước đó."""

    type: Literal["done"] = "done"
    response: ChatResponse


StreamEvent = StreamSources | StreamReading | StreamClaim | StreamDone


class DocumentOut(BaseModel):
    document_id: str
    version_id: str
    title: str
    domain: str
    language: str
    authors: str | None
    year: int | None
    page_count: int
    verification_status: str


class DocumentList(BaseModel):
    total: int
    items: list[DocumentOut]
    corpus_version: str


AccessPolicy = Literal["internal", "restricted", "unverified"]


class PublishState(BaseModel):
    state: Literal["idle", "running", "done", "failed"]
    message: str


class OcrDocument(BaseModel):
    document_id: str
    title: str
    page_count: int
    ocr_pages: int
    reviewed_pages: int
    # Người duyệt đã xác nhận chữ của cả tài liệu. Không nói gì về quyền sử dụng.
    approved: bool
    # Có thay đổi chưa đưa vào kho tìm kiếm.
    unpublished: bool


class OcrQueue(BaseModel):
    items: list[OcrDocument]
    publish: PublishState


ReviewStatus = Literal["needs_review", "draft", "reviewed"]


class OcrPageSummary(BaseModel):
    page: int
    status: ReviewStatus
    doubtful: int


class OcrDocumentDetail(OcrDocument):
    pages: list[OcrPageSummary]


class DoubtfulWord(BaseModel):
    word: str
    # Vị trí ký tự trong ocr_text.
    start: int
    # Trái, trên, rộng, cao; theo tỷ lệ của ảnh trang ở góc xoay turns.
    box: tuple[float, float, float, float]


class OcrPageOut(BaseModel):
    document_id: str
    page: int
    text: str
    ocr_text: str
    status: ReviewStatus
    # Các từ máy tự thấy không chắc. Máy không nhận ra mọi lỗi, nhất là lỗi số và dấu.
    doubtful: list[DoubtfulWord]
    # Số lần xoay 90 độ ngược chiều kim đồng hồ để ảnh trang đứng thẳng.
    turns: int


class OcrPageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(max_length=20000)
    status: Literal["draft", "reviewed"]


class LicenseHint(BaseModel):
    """Câu nhắc tới Creative Commons do máy tìm trong tệp. Chỉ để người duyệt xem trước, không phải căn cứ."""

    code: str
    page: int
    text: str
    # false: có thể là giấy phép của ảnh, bộ dữ liệu hay phần mềm được nhắc tới trong bài.
    about_itself: bool


class AccessItem(BaseModel):
    document_id: str
    title: str
    domain: str
    language: str
    page_count: int
    access_policy: AccessPolicy
    # needs_check: có lớp chữ, chưa ai xác nhận đã xem. needs_ocr_review: bản scan chưa duyệt xong chữ OCR.
    content_status: Literal["approved", "needs_check", "needs_ocr_review"]
    # Sinh viên và giảng viên đang thấy tài liệu này: đủ cả quyền lẫn nội dung đã duyệt.
    open_to_members: bool
    may_train: bool
    basis: str
    decided_by: str | None
    decided_at: str | None
    license: LicenseHint | None


class AccessList(BaseModel):
    items: list[AccessItem]


class AccessIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    document_ids: list[str] = Field(min_length=1, max_length=5000)
    access_policy: AccessPolicy
    basis: str = Field(default="", max_length=500)
    may_train: bool = False
    # true: người gửi xác nhận đã xem nội dung. false: giữ nguyên xác nhận trước đó.
    content_checked: bool = False


class ApproveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approved: bool
