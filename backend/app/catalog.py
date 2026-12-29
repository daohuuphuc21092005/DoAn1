"""Ghép quyết định của người duyệt vào tài liệu trong kho.

Tính lại ở mỗi yêu cầu, không lưu kết quả vào kho hay cache, nên thu hồi quyền có hiệu lực ngay (FR-05).
"""

import dataclasses

from ingestion.licenses import LicenseNote, find_licenses
from ingestion.review import ReviewStore
from retrieval.access import STATUS_APPROVED, STATUS_PENDING
from retrieval.corpus import Corpus, Document
from retrieval.decisions import DecisionStore


class Catalog:
    def __init__(self, decisions: DecisionStore, reviews: ReviewStore):
        self.decisions = decisions
        self.reviews = reviews
        self._licenses: tuple[str, dict[str, LicenseNote]] = ("", {})

    def licenses(self, corpus: Corpus) -> dict[str, LicenseNote]:
        """Gợi ý giấy phép đọc từ chữ trong tệp, quét một lần cho mỗi phiên bản kho. Không ảnh hưởng quyền."""
        if self._licenses[0] != corpus.version:
            self._licenses = (corpus.version, find_licenses(corpus.chunks.values()))
        return self._licenses[1]

    def resolve(self, document: Document) -> Document:
        decision = self.decisions.get(document.file_hash)
        policy = decision.access_policy if decision else document.access_policy
        status = STATUS_APPROVED if self._content_approved(document) else STATUS_PENDING
        if (policy, status) == (document.access_policy, document.verification_status):
            return document
        return dataclasses.replace(document, access_policy=policy, verification_status=status)

    def _content_approved(self, document: Document) -> bool:
        if document.ocr_pages:
            # Kho ghi "đã duyệt" từ lần cập nhật trước; người duyệt có thể vừa rút lại.
            approved_in_corpus = document.verification_status == STATUS_APPROVED
            return approved_in_corpus and self.reviews.load(document.file_hash).approved_by is not None
        decision = self.decisions.get(document.file_hash)
        return document.verification_status == STATUS_APPROVED or bool(decision and decision.content_checked)
