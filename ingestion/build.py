"""Dựng kho từ các tệp trong Data/ (chỉ đọc) và ghi vào artifacts/.

    python -m ingestion.build --all
    python -m ingestion.build --limit 50    # kho thử, lấy xen kẽ từ các nhóm ứng viên MVP

Mọi tài liệu ra khỏi bước này đều chưa duyệt và chưa xác nhận quyền; xem retrieval/access.py.
"""

import argparse
import hashlib
import json
import logging
import os
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field, replace
from itertools import repeat, zip_longest
from pathlib import Path

from ingestion.chunk import CHUNKING_CONFIG, split_page, token_counter
from ingestion.extract import (
    EXTRACTION_VERSION,
    PAGE_OCR,
    PAGE_OCR_REQUIRED,
    PAGE_OK,
    PAGE_REVIEWED,
    ExtractionError,
    Page,
    extract_pages,
    has_enough_text,
)
from ingestion.paths import WORD_SUFFIXES, long_path, rendered_file
from ingestion.review import Review, ReviewStore
from ingestion.table_text import spell_out
from retrieval.access import POLICY_UNVERIFIED, STATUS_APPROVED, STATUS_PENDING
from retrieval.corpus import Chunk, Document, save_corpus
from retrieval.encoder import tokenizer_file
from retrieval.language import guess_language

# Các nhóm ứng viên MVP trong doc/project.md mục 5 hiện có trong kho.
DEFAULT_FOLDERS = (
    "Quy định & Biểu mẫu",
    "Công nghệ thông tin và AI",
    "Công trình đường bộ, cầu hầm",
    "Logistics và vận tải",
    "Kinh tế và quản trị",
)
_READABLE = (PAGE_OK, PAGE_OCR, PAGE_REVIEWED)

logger = logging.getLogger(__name__)


@dataclass
class Result:
    storage_key: str
    status: str  # indexed, duplicate, hoặc mã lỗi trong doc/architecture.md mục 8
    reason: str = ""
    document: Document | None = None
    chunks: list[Chunk] = field(default_factory=list)


def all_folders(data_dir: Path) -> tuple[str, ...]:
    with os.scandir(long_path(data_dir)) as entries:
        kinds = {entry.name: entry.is_dir() for entry in entries}
    # Tên thư mục là lĩnh vực của tài liệu, nên tệp nằm ngoài các thư mục thì không nạp nhưng phải báo.
    for name in sorted(name for name, is_folder in kinds.items() if not is_folder):
        logger.warning("Không nạp tệp nằm ngoài các thư mục lĩnh vực: %s", name)
    return tuple(sorted(name for name, is_folder in kinds.items() if is_folder))


def list_candidates(data_dir: Path, folders: tuple[str, ...]) -> list[str]:
    """Mọi tệp, xen kẽ giữa các thư mục, theo thứ tự băm tên để mẫu không lệch theo bảng chữ cái."""
    root = long_path(data_dir)
    actual = {nfc(name): name for name in os.listdir(root)}
    groups = []
    for folder in folders:
        if nfc(folder) not in actual:
            raise SystemExit(f"Không có thư mục trong kho: {folder}")
        top = os.path.join(root, actual[nfc(folder)])
        keys = [
            os.path.relpath(os.path.join(parent, name), root).replace(os.sep, "/")
            for parent, _, names in os.walk(top)
            for name in names
        ]
        groups.append(sorted(keys, key=lambda key: _digest(nfc(key).encode())))
    return [key for row in zip_longest(*groups) for key in row if key is not None]


def load_pages(data: bytes, file_hash: str, cache_dir: Path) -> list[Page]:
    """Trích xuất là bước chậm nhất, nên giữ kết quả theo hash tệp và phiên bản trích xuất."""
    cached = cache_dir / EXTRACTION_VERSION / f"{file_hash}.json"
    try:
        return [Page(**row) for row in json.loads(cached.read_text(encoding="utf-8"))]
    except FileNotFoundError:
        pages = extract_pages(data)
    try:
        cached.parent.mkdir(parents=True, exist_ok=True)
        temporary = cached.with_suffix(f".{os.getpid()}.tmp")
        temporary.write_text(json.dumps([asdict(p) for p in pages], ensure_ascii=False), encoding="utf-8")
        temporary.replace(cached)
    except OSError as exc:  # Không lưu đệm được thì lần sau trích lại, kết quả vẫn đúng.
        logger.warning("Không lưu được trang đã trích: %s", type(exc).__name__)
    return pages


def ocr_file(cache_dir: Path, file_hash: str) -> Path:
    return cache_dir / "ocr" / f"{file_hash}.json"


def read_ocr(path: Path) -> tuple[dict[int, dict], str | None]:
    """Kết quả của ingestion.ocr theo số trang, và phiên bản công cụ; rỗng nếu tệp chưa qua OCR."""
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}, None
    return {row["number"]: row for row in saved["pages"]}, saved["engine"]


def add_ocr_text(pages: list[Page], path: Path) -> tuple[list[Page], str | None]:
    """Điền chữ do ingestion.ocr nhận dạng vào trang scan. Trang có lớp chữ thì giữ nguyên."""
    rows, engine = read_ocr(path)
    texts = {number: row["text"] for number, row in rows.items() if has_enough_text(row["text"])}
    merged = [
        Page(page.number, texts[page.number], PAGE_OCR)
        if page.status == PAGE_OCR_REQUIRED and page.number in texts
        else page
        for page in pages
    ]
    return merged, engine


def add_reviewed_text(pages: list[Page], review: Review) -> list[Page]:
    """Bản đã duyệt thay chữ OCR, kể cả khi người duyệt xác nhận trang trống. Không thay lớp chữ thật."""
    texts = review.reviewed
    return [
        Page(page.number, texts[page.number], PAGE_REVIEWED)
        if page.status != PAGE_OK and page.number in texts
        else page
        for page in pages
    ]


def read_as_pdf(data: bytes, file_hash: str, suffix: str, cache_dir: Path) -> bytes | None:
    """Chính tệp gốc, hoặc bản PDF đã chuyển của tệp Word; None nếu chưa chuyển."""
    if suffix not in WORD_SUFFIXES:
        return data
    try:
        return rendered_file(cache_dir, file_hash).read_bytes()
    except FileNotFoundError:
        return None


def process_file(
    data_dir: str, storage_key: str, cache_dir: str, tokenizer: str, reviews_dir: str | None = None
) -> Result:
    suffix = Path(storage_key).suffix.lower()
    if suffix != ".pdf" and suffix not in WORD_SUFFIXES:
        return Result(storage_key, "FILE_UNSUPPORTED", f"chưa hỗ trợ tệp {suffix or 'không có đuôi'}")
    try:
        with open(long_path(Path(data_dir) / storage_key), "rb") as file:
            data = file.read()
        file_hash = _digest(data)
        pdf = read_as_pdf(data, file_hash, suffix, Path(cache_dir))
        if pdf is None:
            return Result(storage_key, "FILE_UNSUPPORTED", "chưa chuyển sang PDF, chạy ingestion.convert")
        rendered_hash = None if pdf is data else _digest(pdf)
        pages = load_pages(pdf, rendered_hash or file_hash, Path(cache_dir))
        if rendered_hash:
            pages = [_real_text(page) for page in pages]
        pages, ocr_engine = add_ocr_text(pages, ocr_file(Path(cache_dir), file_hash))
        review = ReviewStore(Path(reviews_dir)).load(file_hash) if reviews_dir else Review()
        pages = add_reviewed_text(pages, review)
    except (OSError, ExtractionError) as exc:
        return Result(
            storage_key, "EXTRACTION_FAILED", str(exc) if isinstance(exc, ExtractionError) else "io_error"
        )

    readable = [page for page in pages if page.status in _READABLE]
    reviewed_pages = [page.number for page in readable if page.status == PAGE_REVIEWED]
    ocr_pages = [page.number for page in readable if page.status != PAGE_OK]
    # Duyệt chữ không phải xác nhận quyền. Quyết định về quyền nằm ngoài kho, ở retrieval/decisions.py.
    approved = review.approved_by is not None and all(p.status in (PAGE_OK, PAGE_REVIEWED) for p in pages)
    if not readable:
        return Result(storage_key, "OCR_REVIEW_REQUIRED", f"0/{len(pages)} trang có lớp chữ")

    version_id = "ver_" + file_hash[:16]
    document_id = "doc_" + _digest(nfc(storage_key).encode())[:16]
    document = Document(
        document_id=document_id,
        version_id=version_id,
        title=nfc(Path(storage_key).stem),
        storage_key=storage_key,
        file_hash=file_hash,
        domain=nfc(storage_key.split("/")[0]),
        language=guess_language(" ".join(page.text for page in readable)),
        page_count=len(pages),
        pages_without_text=[page.number for page in pages if page.status not in _READABLE],
        access_policy=POLICY_UNVERIFIED,
        verification_status=STATUS_APPROVED if approved else STATUS_PENDING,
        ocr_pages=ocr_pages,
        ocr_engine=ocr_engine if ocr_pages else None,
        reviewed_pages=reviewed_pages,
        review_version=review.version if ocr_pages else None,
        rendered_hash=rendered_hash,
    )
    spelled = spell_out([page.text if page.status in _READABLE else "" for page in pages])
    chunks = [
        Chunk(f"{version_id}-p{page.number:04d}-{index:02d}", document_id, version_id, text, page.number)
        for page, full in zip(pages, spelled, strict=True)
        if page.status in _READABLE
        for index, text in enumerate(split_page(full, token_counter(tokenizer)), start=1)
    ]
    reason = f"{len(readable) - len(ocr_pages)}/{len(pages)} trang có lớp chữ"
    if ocr_pages:
        reason += f", {len(ocr_pages)} trang OCR"
    if reviewed_pages:
        reason += f" ({len(reviewed_pages)} đã duyệt)"
    return Result(storage_key, "indexed", reason, document, chunks)


def _real_text(page: Page) -> Page:
    """Trang chuyển từ Word mà ít chữ là bìa phụ lục hay dòng ghi chú, không phải bản scan."""
    has_words = any(c.isalpha() for c in page.text)
    return replace(page, status=PAGE_OK) if page.status == PAGE_OCR_REQUIRED and has_words else page


def build(
    data_dir: Path,
    output_dir: Path,
    folders: tuple[str, ...],
    limit: int,
    workers: int,
    tokenizer: Path,
    reviews_dir: Path | None = None,
) -> dict:
    candidates = list_candidates(data_dir, folders)
    results: list[Result] = []
    seen: dict[str, str] = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        # Tệp hỏng, scan hoặc trùng được ghi lại rồi thay bằng ứng viên kế tiếp.
        while candidates and len(seen) < limit:
            batch, candidates = candidates[: limit - len(seen)], candidates[limit - len(seen) :]
            for result in pool.map(
                process_file,
                repeat(str(data_dir)),
                batch,
                repeat(str(output_dir / "pages")),
                repeat(str(tokenizer)),
                repeat(str(reviews_dir) if reviews_dir else None),
            ):
                if result.document:
                    first = seen.setdefault(result.document.file_hash, result.storage_key)
                    if first != result.storage_key:
                        result = Result(result.storage_key, "duplicate", f"trùng nội dung với {first}")
                results.append(result)

    indexed = [r for r in results if r.document]
    if not indexed:
        raise SystemExit("Không có tài liệu nào đọc được; giữ nguyên kho hiện có.")
    version = save_corpus(
        output_dir,
        [r.document for r in indexed],
        [chunk for r in indexed for chunk in r.chunks],
        extraction_version=EXTRACTION_VERSION,
        chunking_config=CHUNKING_CONFIG,
    )
    report = {
        "corpus_version": version,
        "documents": len(indexed),
        "chunks": sum(len(r.chunks) for r in indexed),
        "files": [{"storage_key": r.storage_key, "status": r.status, "reason": r.reason} for r in results],
    }
    (output_dir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description="Dựng kho từ các tệp trong Data/ (chỉ đọc).")
    parser.add_argument("--data-dir", type=Path, default=Path("Data"))
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/corpus"))
    parser.add_argument("--reviews-dir", type=Path, default=Path("artifacts/reviews"))
    parser.add_argument("--folder", action="append", help="Thư mục trong kho; lặp lại để chọn nhiều")
    parser.add_argument("--limit", type=int, default=50, help="Số tài liệu của kho thử")
    parser.add_argument("--all", action="store_true", help="Mọi thư mục, không giới hạn số tài liệu")
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    if args.limit < 1 or args.workers < 1:
        parser.error("--limit và --workers phải từ 1")
    if args.output_dir.resolve().is_relative_to(args.data_dir.resolve()):
        parser.error("Không ghi vào trong Data/")
    if args.all:
        folders, limit = all_folders(args.data_dir), sys.maxsize
    else:
        folders, limit = tuple(args.folder or DEFAULT_FOLDERS), args.limit
    report = build(
        args.data_dir,
        args.output_dir,
        folders,
        limit,
        args.workers,
        tokenizer_file(),
        args.reviews_dir,
    )
    print(f"{report['corpus_version']}: {report['documents']} tài liệu, {report['chunks']} đoạn")
    for item in report["files"]:
        print(f"  {item['status']:<20} {item['reason']:<32} {item['storage_key']}")


if __name__ == "__main__":
    main()
