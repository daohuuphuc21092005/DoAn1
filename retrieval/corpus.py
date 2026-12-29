"""Định dạng kho đã xử lý trên đĩa: ghi bởi ingestion, đọc bởi backend.

Tạm thay cho PostgreSQL trong bản thử. Tên trường theo doc/architecture.md mục 6.
"""

import hashlib
import json
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

_DOCUMENTS = "documents.jsonl"
_CHUNKS = "chunks.jsonl"
_MANIFEST = "manifest.json"


class CorpusNotReady(Exception):
    """Chưa có kho, hoặc các tệp của kho không cùng một phiên bản."""


@dataclass(frozen=True)
class Document:
    document_id: str
    version_id: str
    title: str
    storage_key: str  # Đường dẫn tương đối trong Data/. Không trả ra API.
    file_hash: str
    domain: str
    language: str
    page_count: int
    pages_without_text: list[int]
    access_policy: str
    verification_status: str
    # Không suy đoán từ tên tệp (BR-06): để trống cho tới khi có người xác minh.
    authors: str | None = None
    year: int | None = None
    # Trang có chữ do OCR nhận dạng; engine ghi phiên bản công cụ để làm lại được.
    ocr_pages: list[int] = field(default_factory=list)
    ocr_engine: str | None = None
    # Trang OCR đã có người duyệt; review_version đổi mỗi khi bản duyệt đổi.
    reviewed_pages: list[int] = field(default_factory=list)
    review_version: str | None = None
    # Tệp gốc là Word: hash của bản PDF đã chuyển, vì số trang trong trích dẫn là số trang của đúng bản đó.
    rendered_hash: str | None = None


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    document_id: str
    version_id: str
    text: str
    page: int


@dataclass(frozen=True)
class Corpus:
    version: str
    documents: dict[str, Document]
    chunks: dict[str, Chunk]
    extraction_version: str = ""
    chunking_config: str = ""


def save_corpus(
    directory: Path,
    documents: Iterable[Document],
    chunks: Iterable[Chunk],
    *,
    extraction_version: str,
    chunking_config: str,
) -> str:
    """Ghi kho rồi trả về corpus_version. Cùng nội dung và cấu hình thì cùng phiên bản."""
    directory.mkdir(parents=True, exist_ok=True)
    payloads = {_DOCUMENTS: _to_jsonl(documents), _CHUNKS: _to_jsonl(chunks)}
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in payloads.items()}
    identity = json.dumps([hashes, extraction_version, chunking_config], sort_keys=True)
    version = "corpus-" + hashlib.sha256(identity.encode()).hexdigest()[:12]
    manifest = {
        "corpus_version": version,
        "extraction_version": extraction_version,
        "chunking_config": chunking_config,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sha256": hashes,
    }
    # Manifest ghi sau cùng: nếu bị ngắt giữa chừng, hash không khớp và kho cũ-mới lẫn lộn bị từ chối.
    payloads[_MANIFEST] = json.dumps(manifest, ensure_ascii=False, indent=2).encode()
    for name, data in payloads.items():
        temporary = directory / (name + ".tmp")
        temporary.write_bytes(data)
        temporary.replace(directory / name)
    return version


def load_corpus(directory: Path) -> Corpus:
    try:
        manifest = json.loads((directory / _MANIFEST).read_text(encoding="utf-8"))
        documents = {
            row["document_id"]: Document(**row)
            for row in _read_jsonl(directory / _DOCUMENTS, manifest["sha256"][_DOCUMENTS])
        }
        chunks = {
            row["chunk_id"]: Chunk(**row)
            for row in _read_jsonl(directory / _CHUNKS, manifest["sha256"][_CHUNKS])
        }
        return Corpus(
            manifest["corpus_version"],
            documents,
            chunks,
            manifest["extraction_version"],
            manifest["chunking_config"],
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise CorpusNotReady(f"Không đọc được kho: {type(exc).__name__}") from exc


def stored_version(directory: Path) -> str | None:
    """Phiên bản kho đang nằm trên đĩa, có thể mới hơn bản máy chủ đã nạp."""
    try:
        return json.loads((directory / _MANIFEST).read_text(encoding="utf-8"))["corpus_version"]
    except (OSError, ValueError, KeyError):
        return None


def _to_jsonl(records: Iterable[Document | Chunk]) -> bytes:
    return "".join(json.dumps(asdict(r), ensure_ascii=False) + "\n" for r in records).encode()


def _read_jsonl(path: Path, expected_hash: str) -> Iterator[dict]:
    """Vừa đọc từng dòng vừa băm, để không giữ cả tệp trong RAM. Sai hash thì báo lỗi ở cuối tệp."""
    digest = hashlib.sha256()
    with path.open("rb") as file:  # Đọc nhị phân thì chỉ tách ở \n, không cắt ở U+2028 nằm trong nội dung.
        for line in file:
            digest.update(line)
            if line.strip():
                yield json.loads(line)
    if digest.hexdigest() != expected_hash:
        raise CorpusNotReady("Tệp của kho không khớp manifest")
