"""Xác nhận và thu hồi quyền dùng tài liệu. Chỉ dành cho quản trị viên."""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter

from backend.app.api.deps import AdminDep, CatalogDep, RetrieverDep
from backend.app.catalog import Catalog
from backend.app.errors import ApiError, document_unavailable
from backend.app.schemas import AccessIn, AccessItem, AccessList, LicenseHint
from ingestion.licenses import LicenseNote
from retrieval.access import POLICY_INTERNAL, STATUS_APPROVED, User, can_view
from retrieval.corpus import Document
from retrieval.decisions import Decision

router = APIRouter(prefix="/api/v1/admin/access")
logger = logging.getLogger(__name__)

# Người dùng nội bộ bất kỳ, để hỏi đúng quy tắc can_view thay vì chép lại nó.
ANY_MEMBER = User("nguoi-dung-noi-bo", "student")


@router.get("")
def list_access(admin: AdminDep, retriever: RetrieverDep, catalog: CatalogDep) -> AccessList:
    licenses = catalog.licenses(retriever.corpus)
    documents = retriever.visible_documents(admin)
    items = [_item(document, catalog, licenses.get(key)) for key, document in documents.items()]
    items.sort(key=lambda item: item.title.casefold())
    return AccessList(items=items)


@router.post("")
def decide_access(
    body: AccessIn, admin: AdminDep, retriever: RetrieverDep, catalog: CatalogDep
) -> AccessList:
    """Ghi một quyết định cho nhiều tài liệu. Có mã không hợp lệ thì không ghi tài liệu nào."""
    if body.access_policy == POLICY_INTERNAL and not body.basis:
        raise ApiError(422, "INVALID_REQUEST", "Cần ghi căn cứ cho phép dùng tài liệu.")
    if body.may_train and body.access_policy != POLICY_INTERNAL:
        raise ApiError(422, "INVALID_REQUEST", "Chỉ cho huấn luyện trên tài liệu đã được phép dùng.")
    known = retriever.visible_documents(admin)
    documents = [known.get(document_id) for document_id in dict.fromkeys(body.document_ids)]
    if None in documents:
        raise document_unavailable()
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    catalog.decisions.record(_decision(document, body, catalog, admin, now) for document in documents)
    logger.info("Quyết định quyền %s cho %d tài liệu", body.access_policy, len(documents))
    licenses = catalog.licenses(retriever.corpus)
    return AccessList(
        items=[_item(catalog.resolve(doc), catalog, licenses.get(doc.document_id)) for doc in documents]
    )


def _decision(document: Document, body: AccessIn, catalog: Catalog, admin: User, now: str) -> Decision:
    before = catalog.decisions.get(document.file_hash)
    checked = body.content_checked or bool(before and before.content_checked)
    return Decision(
        file_hash=document.file_hash,
        storage_key=document.storage_key,
        access_policy=body.access_policy,
        basis=body.basis,
        may_train=body.may_train,
        content_checked=checked and not document.ocr_pages,
        decided_by=admin.user_id,
        decided_at=now,
    )


def _item(document: Document, catalog: Catalog, note: LicenseNote | None) -> AccessItem:
    decision = catalog.decisions.get(document.file_hash)
    if document.verification_status == STATUS_APPROVED:
        content = "approved"
    else:
        content = "needs_ocr_review" if document.ocr_pages else "needs_check"
    return AccessItem(
        document_id=document.document_id,
        title=document.title,
        domain=document.domain,
        language=document.language,
        page_count=document.page_count,
        access_policy=document.access_policy,
        content_status=content,
        open_to_members=can_view(ANY_MEMBER, document),
        may_train=bool(decision and decision.may_train),
        basis=decision.basis if decision else "",
        decided_by=decision.decided_by if decision else None,
        decided_at=decision.decided_at if decision else None,
        license=LicenseHint(code=note.code, page=note.page, text=note.text, about_itself=note.about_itself)
        if note
        else None,
    )
