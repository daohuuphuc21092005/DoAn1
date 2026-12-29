"""Danh mục tài liệu và mở tệp nguồn, đều giới hạn trong phạm vi người dùng được xem."""

import unicodedata
from urllib.parse import quote

from fastapi import APIRouter
from fastapi.responses import Response

from backend.app.api.deps import RetrieverDep, SettingsDep, UserDep
from backend.app.errors import document_unavailable
from backend.app.schemas import DocumentList, DocumentOut
from backend.app.sources import read_source

router = APIRouter(prefix="/api/v1/documents")


@router.get("")
def list_documents(
    retriever: RetrieverDep,
    user: UserDep,
    q: str = "",
    domain: str | None = None,
    language: str | None = None,
) -> DocumentList:
    needle = _fold(q)
    items = [
        DocumentOut.model_validate(doc, from_attributes=True)
        for doc in retriever.visible_documents(user).values()
        if needle in _fold(doc.title)
        and (domain is None or _fold(domain) == _fold(doc.domain))
        and (language is None or language == doc.language)
    ]
    items.sort(key=lambda item: item.title)
    return DocumentList(total=len(items), items=items, corpus_version=retriever.corpus.version)


@router.get("/{document_id}/evidence")
def open_evidence(
    document_id: str, retriever: RetrieverDep, user: UserDep, settings: SettingsDep
) -> Response:
    """Trả tệp PDF; trình duyệt nhảy tới trang nhờ phần #page=N trong link."""
    document = retriever.visible_documents(user).get(document_id)
    if document is None:
        raise document_unavailable()

    content = read_source(settings, document)
    filename = quote(document.title + ".pdf")
    return Response(
        content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{filename}",
            # Đổi quyền phải có hiệu lực ngay ở lần mở sau (FR-05).
            "Cache-Control": "no-store",
        },
    )


def _fold(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold().strip()
