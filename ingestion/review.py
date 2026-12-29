"""Bản sửa chữ OCR của người duyệt, mỗi tệp gốc một tệp JSON.

Đây là công sức sửa tay, không dựng lại được, nên lưu ngoài artifacts/corpus/: chạy lại OCR hay dựng lại
kho không bao giờ ghi vào đây. Khóa là hash của tệp gốc, nên tệp gốc đổi thì bản sửa cũ không áp nhầm.
"""

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Literal

from ingestion.extract import clean_text

PageStatus = Literal["draft", "reviewed"]
_HASH = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class PageReview:
    number: int
    text: str
    status: PageStatus
    updated_by: str
    updated_at: str


@dataclass(frozen=True)
class Review:
    pages: dict[int, PageReview] = field(default_factory=dict)
    approved_by: str | None = None
    approved_at: str | None = None

    @property
    def reviewed(self) -> dict[int, str]:
        """Chỉ trang đã duyệt mới vào kho; bản nháp thì chưa."""
        return {number: page.text for number, page in self.pages.items() if page.status == "reviewed"}

    @property
    def version(self) -> str | None:
        """Định danh của phần có ảnh hưởng tới kho. Không gồm thời điểm, nên dựng lại ra cùng phiên bản."""
        if not self.reviewed:
            return None
        content = [sorted(self.reviewed.items()), self.approved_by is not None]
        return hashlib.sha256(json.dumps(content, ensure_ascii=False).encode()).hexdigest()[:16]


class ReviewStore:
    def __init__(self, directory: Path):
        self._directory = directory
        self._lock = Lock()

    def load(self, file_hash: str) -> Review:
        """Tệp hỏng thì báo lỗi chứ không coi như chưa duyệt, để không âm thầm mất bản sửa."""
        try:
            saved = json.loads(self._path(file_hash).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return Review()
        pages = {row["number"]: PageReview(**row) for row in saved["pages"]}
        return Review(pages, saved["approved_by"], saved["approved_at"])

    def save_page(self, file_hash: str, number: int, text: str, status: PageStatus, user_id: str) -> Review:
        page = PageReview(number, clean_text(text), status, user_id, _now())
        with self._lock:
            review = self.load(file_hash)
            review = replace(review, pages={**review.pages, number: page})
            if status == "draft":  # Còn trang chưa xong thì cả tài liệu chưa thể coi là đã duyệt.
                review = replace(review, approved_by=None, approved_at=None)
            return self._save(file_hash, review)

    def set_approved(self, file_hash: str, user_id: str | None) -> Review:
        """user_id là None thì bỏ duyệt."""
        with self._lock:
            review = self.load(file_hash)
            at = _now() if user_id else None
            return self._save(file_hash, replace(review, approved_by=user_id, approved_at=at))

    def _save(self, file_hash: str, review: Review) -> Review:
        path = self._path(file_hash)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "approved_by": review.approved_by,
            "approved_at": review.approved_at,
            "pages": [asdict(review.pages[number]) for number in sorted(review.pages)],
        }
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        temporary.replace(path)
        return review

    def _path(self, file_hash: str) -> Path:
        if not _HASH.fullmatch(file_hash):
            raise ValueError("Hash không hợp lệ")
        return self._directory / "ocr" / f"{file_hash}.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
