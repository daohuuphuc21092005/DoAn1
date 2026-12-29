"""Đưa các trang OCR đã duyệt vào kho mà không dựng lại cả kho.

Chỉ xử lý lại tài liệu có bản duyệt thay đổi, bằng đúng process_file của ingestion.build, nên kết quả
giống hệt khi dựng lại toàn bộ.
"""

from collections import defaultdict
from pathlib import Path

from ingestion.build import process_file
from ingestion.chunk import CHUNKING_CONFIG
from ingestion.embed import TooManyNewTexts, update_vectors
from ingestion.extract import EXTRACTION_VERSION
from ingestion.review import ReviewStore
from retrieval.corpus import Chunk, Corpus, Document, load_corpus, save_corpus, stored_version
from retrieval.dense import load_dense, save_dense
from retrieval.service import Retriever


class PublishError(Exception):
    """Không cập nhật được kho; thông báo dành cho quản trị viên. Kho đang phục vụ giữ nguyên."""


def needs_publish(document: Document, store: ReviewStore) -> bool:
    return bool(document.ocr_pages) and store.load(document.file_hash).version != document.review_version


def publish(
    data_dir: Path, corpus_dir: Path, reviews_dir: Path, current: Retriever, tokenizer: Path
) -> Retriever:
    """Trả về Retriever mới; trả lại chính current nếu không có gì thay đổi."""
    corpus = current.corpus
    if stored_version(corpus_dir) != corpus.version:
        raise PublishError("Kho trên đĩa đã được dựng lại. Hãy khởi động lại máy chủ rồi thử lại.")
    if (corpus.extraction_version, corpus.chunking_config) != (EXTRACTION_VERSION, CHUNKING_CONFIG):
        raise PublishError("Cách trích chữ đã đổi từ khi dựng kho. Cần chạy lại ingestion.build.")

    store = ReviewStore(reviews_dir)
    changed = {}
    for document in corpus.documents.values():
        if needs_publish(document, store):
            result = process_file(
                str(data_dir),
                document.storage_key,
                str(corpus_dir / "pages"),
                str(tokenizer),
                str(reviews_dir),
            )
            if result.document is None or result.document.file_hash != document.file_hash:
                raise PublishError(
                    "Một tệp nguồn đã thay đổi hoặc không mở được. Cần chạy lại ingestion.build."
                )
            changed[document.document_id] = result
    if not changed:
        return current

    documents, chunks = _replace(corpus, changed)
    # Tính vector trước khi ghi: nếu bước này hỏng thì kho trên đĩa vẫn nguyên.
    vectors = None
    if current.dense:
        try:
            vectors = update_vectors(corpus_dir, [chunk.text for chunk in chunks], current.dense.encoder)
        except TooManyNewTexts as exc:
            raise PublishError("Quá nhiều đoạn chưa có vector. Cần chạy ingestion.embed trước.") from exc

    version = save_corpus(
        corpus_dir, documents, chunks, extraction_version=EXTRACTION_VERSION, chunking_config=CHUNKING_CONFIG
    )
    dense = None
    if current.dense:
        save_dense(corpus_dir, vectors, version, {"device_of_last_run": "cpu"})
        vectors = None  # Trả lại 700 MB trước khi nạp chỉ mục mới; chỉ mục cũ vẫn đang phục vụ.
        dense = load_dense(corpus_dir, version, [chunk.chunk_id for chunk in chunks], current.dense.encoder)
    return Retriever(load_corpus(corpus_dir), dense, current.resolve)


def _replace(corpus: Corpus, changed: dict) -> tuple[list[Document], list[Chunk]]:
    """Giữ nguyên thứ tự tài liệu của kho cũ, vì corpus_version phụ thuộc vào thứ tự."""
    by_document: dict[str, list[Chunk]] = defaultdict(list)
    for chunk in corpus.chunks.values():
        by_document[chunk.document_id].append(chunk)
    documents, chunks = [], []
    for document_id, document in corpus.documents.items():
        result = changed.get(document_id)
        documents.append(result.document if result else document)
        chunks.extend(result.chunks if result else by_document[document_id])
    return documents, chunks
