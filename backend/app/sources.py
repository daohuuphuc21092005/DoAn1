"""Đọc tệp nguồn sau khi nơi gọi đã kiểm tra quyền."""

import hashlib
import logging
from pathlib import Path

from backend.app.config import Settings
from backend.app.errors import ApiError, document_unavailable
from ingestion.paths import long_path, rendered_file
from retrieval.corpus import Document

logger = logging.getLogger(__name__)


def read_source(settings: Settings, document: Document) -> bytes:
    """Bản PDF mà số trang trong trích dẫn trỏ tới: chính tệp gốc, hoặc bản đã chuyển của tệp Word."""
    root = settings.data_dir.resolve()
    path = (root / document.storage_key).resolve()
    if not path.is_relative_to(root):
        logger.error("storage_key nằm ngoài kho: %s", document.document_id)
        raise document_unavailable()
    source = _read(path, document.file_hash, document)
    if document.rendered_hash is None:
        return source
    rendered = rendered_file(settings.corpus_dir / "pages", document.file_hash)
    return _read(rendered, document.rendered_hash, document)


def _read(path: Path, expected_hash: str, document: Document) -> bytes:
    try:
        content = Path(long_path(path)).read_bytes()
    except OSError as exc:
        logger.error("Không mở được tệp nguồn %s: %s", document.document_id, type(exc).__name__)
        raise ApiError(503, "SERVICE_UNAVAILABLE", "Chưa mở được tệp nguồn. Hãy thử lại sau.") from exc
    # Tệp đã bị thay thì số trang trong trích dẫn có thể sai, nên không mở.
    if hashlib.sha256(content).hexdigest() != expected_hash:
        logger.error("Tệp nguồn khác với bản đã lập chỉ mục: %s", document.document_id)
        raise ApiError(503, "INDEX_NOT_READY", "Tệp nguồn đã thay đổi sau khi lập chỉ mục. Cần dựng lại kho.")
    return content
