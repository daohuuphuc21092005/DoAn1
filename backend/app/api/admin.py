"""Duyệt và sửa chữ OCR. Mọi route ở đây chỉ dành cho quản trị viên."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import Response

from backend.app.api.deps import AdminDep, RetrieverDep, SettingsDep, get_publisher, get_reviews
from backend.app.errors import ApiError, document_unavailable
from backend.app.publisher import Publisher
from backend.app.schemas import (
    ApproveIn,
    OcrDocument,
    OcrDocumentDetail,
    OcrPageIn,
    OcrPageOut,
    OcrPageSummary,
    OcrQueue,
    PublishState,
)
from backend.app.sources import read_source
from ingestion.build import ocr_file, read_ocr
from ingestion.extract import ExtractionError
from ingestion.publish import needs_publish
from ingestion.render import page_png
from ingestion.review import Review, ReviewStore
from retrieval.corpus import Document

router = APIRouter(prefix="/api/v1/admin")

ReviewsDep = Annotated[ReviewStore, Depends(get_reviews)]
PublisherDep = Annotated[Publisher, Depends(get_publisher)]
IMAGE_DPI = 150


def get_ocr_document(document_id: str, admin: AdminDep, retriever: RetrieverDep) -> Document:
    document = retriever.visible_documents(admin).get(document_id)
    if document is None or not document.ocr_pages:
        raise document_unavailable()
    return document


def get_page_number(page: Annotated[int, Path(ge=1)], document: "DocumentDep") -> int:
    if page not in _pages(document):
        raise ApiError(404, "INVALID_REQUEST", "Trang này không có chữ OCR để duyệt.")
    return page


DocumentDep = Annotated[Document, Depends(get_ocr_document)]
PageDep = Annotated[int, Depends(get_page_number)]


@router.get("/ocr")
def list_ocr_documents(
    admin: AdminDep, retriever: RetrieverDep, reviews: ReviewsDep, publisher: PublisherDep
) -> OcrQueue:
    items = []
    for document in retriever.visible_documents(admin).values():
        if document.ocr_pages:
            items.append(_summary(document, reviews.load(document.file_hash), reviews))
    items.sort(key=lambda item: item.title)
    return OcrQueue(items=items, publish=publisher.state)


@router.get("/documents/{document_id}/ocr")
def get_document(document: DocumentDep, reviews: ReviewsDep, settings: SettingsDep) -> OcrDocumentDetail:
    review = reviews.load(document.file_hash)
    recognized, _ = read_ocr(ocr_file(settings.corpus_dir / "pages", document.file_hash))
    pages = [
        OcrPageSummary(
            page=number,
            status=_status(review, number),
            doubtful=len(recognized.get(number, {}).get("doubtful", [])),
        )
        for number in _pages(document)
    ]
    return OcrDocumentDetail(**_summary(document, review, reviews).model_dump(), pages=pages)


@router.get("/documents/{document_id}/ocr/{page}")
def get_page(document: DocumentDep, page: PageDep, reviews: ReviewsDep, settings: SettingsDep) -> OcrPageOut:
    return _page_out(document, page, reviews.load(document.file_hash), settings)


@router.put("/documents/{document_id}/ocr/{page}")
def save_page(
    body: OcrPageIn,
    document: DocumentDep,
    page: PageDep,
    admin: AdminDep,
    reviews: ReviewsDep,
    settings: SettingsDep,
) -> OcrPageOut:
    review = reviews.save_page(document.file_hash, page, body.text, body.status, admin.user_id)
    return _page_out(document, page, review, settings)


@router.get("/documents/{document_id}/ocr/{page}/image")
def get_page_image(
    document: DocumentDep, page: PageDep, settings: SettingsDep, turns: Annotated[int, Query(ge=0, le=3)] = 0
) -> Response:
    try:
        image = page_png(read_source(settings, document), page, IMAGE_DPI, turns)
    except ExtractionError as exc:
        raise ApiError(503, "SERVICE_UNAVAILABLE", "Không dựng được ảnh trang này.") from exc
    return Response(image, media_type="image/png", headers={"Cache-Control": "no-store"})


@router.post("/documents/{document_id}/approve")
def approve_document(
    body: ApproveIn, document: DocumentDep, admin: AdminDep, reviews: ReviewsDep
) -> OcrDocument:
    """Xác nhận chữ của cả tài liệu. Không thay cho việc xác nhận quyền sử dụng tài liệu."""
    if body.approved:
        reviewed = reviews.load(document.file_hash).reviewed
        left = sum(number not in reviewed for number in _pages(document))
        if left:
            raise ApiError(409, "OCR_REVIEW_REQUIRED", f"Còn {left} trang chưa duyệt.")
    review = reviews.set_approved(document.file_hash, admin.user_id if body.approved else None)
    return _summary(document, review, reviews)


@router.post("/corpus/publish", status_code=202)
def publish_corpus(admin: AdminDep, retriever: RetrieverDep, publisher: PublisherDep) -> PublishState:
    """Bắt đầu chạy nền rồi trả lời ngay; tiến độ xem ở GET /api/v1/admin/ocr."""
    publisher.start()
    return publisher.state


def _pages(document: Document) -> list[int]:
    """Mọi trang không có lớp chữ thật, kể cả trang OCR không đọc được: người duyệt có thể gõ tay."""
    return sorted({*document.ocr_pages, *document.pages_without_text})


def _status(review: Review, number: int) -> str:
    return review.pages[number].status if number in review.pages else "needs_review"


def _summary(document: Document, review: Review, reviews: ReviewStore) -> OcrDocument:
    pages = _pages(document)
    return OcrDocument(
        document_id=document.document_id,
        title=document.title,
        page_count=document.page_count,
        ocr_pages=len(pages),
        reviewed_pages=sum(number in review.reviewed for number in pages),
        approved=review.approved_by is not None,
        unpublished=needs_publish(document, reviews),
    )


def _page_out(document: Document, page: int, review: Review, settings: SettingsDep) -> OcrPageOut:
    recognized, _ = read_ocr(ocr_file(settings.corpus_dir / "pages", document.file_hash))
    row = recognized.get(page, {})
    ocr_text = row.get("text", "")
    return OcrPageOut(
        document_id=document.document_id,
        page=page,
        text=review.pages[page].text if page in review.pages else ocr_text,
        ocr_text=ocr_text,
        status=_status(review, page),
        doubtful=row.get("doubtful", []),
        turns=row.get("turns", 0),
    )
