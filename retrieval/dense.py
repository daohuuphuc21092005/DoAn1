"""Tìm theo nghĩa: vector đã chuẩn hóa trong FAISS, lọc quyền ngay trong lúc tìm."""

import json
import os
from collections.abc import Sequence, Set
from pathlib import Path

# Mỗi lần chỉ tìm một câu nên nhiều luồng không nhanh hơn, nhưng FAISS vẫn xin sẵn bộ nhớ cho từng luồng: gần
# 3 GB trên máy 12 luồng. Biến này phải có trước khi nạp faiss.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import faiss  # noqa: E402
import numpy as np  # noqa: E402

from retrieval.encoder import ENCODER_VERSION, Encoder
from retrieval.files import file_sha256

_INDEX = "dense.faiss"
_MANIFEST = "dense.json"
faiss.omp_set_num_threads(1)


class DenseIndexNotReady(Exception):
    """Chưa có chỉ mục vector, hoặc nó thuộc phiên bản kho hay encoder khác."""


class DenseIndex:
    def __init__(self, index: faiss.Index, chunk_ids: Sequence[str], encoder: Encoder):
        if index.ntotal != len(chunk_ids):
            raise ValueError("Số vector khác số đoạn")
        self._index = index
        self.encoder = encoder
        # Vị trí trong danh sách chính là ID của FAISS.
        self._chunk_ids = list(chunk_ids)
        self._positions = {chunk_id: position for position, chunk_id in enumerate(self._chunk_ids)}

    def encode(self, question: str) -> np.ndarray:
        return self.encoder.encode_query(question).reshape(1, -1).astype("float32")

    def search(self, vector: np.ndarray, allowed: Set[str], limit: int) -> list[tuple[str, float]]:
        """Chỉ xét các đoạn trong allowed. Lọc sau khi tìm sẽ mất kết quả khi phần được xem nhỏ."""
        positions = [self._positions[key] for key in allowed if key in self._positions]
        if not positions:
            return []
        mask = np.zeros(len(self._chunk_ids), dtype=bool)
        mask[positions] = True
        selector = faiss.IDSelectorBitmap(np.packbits(mask, bitorder="little"))
        scores, ids = self._index.search(vector, limit, params=faiss.SearchParameters(sel=selector))
        # FAISS điền -1 khi số đoạn được xem ít hơn limit.
        found = [(self._chunk_ids[i], float(s)) for i, s in zip(ids[0], scores[0], strict=True) if i >= 0]
        return sorted(found, key=lambda item: (-item[1], item[0]))

    def similarities(self, vector: np.ndarray, chunk_ids: Sequence[str]) -> dict[str, float]:
        """Cosine của câu hỏi với từng đoạn cho trước, kể cả đoạn chỉ tìm được bằng từ khóa."""
        return {
            chunk_id: float(self._index.reconstruct(self._positions[chunk_id]) @ vector[0])
            for chunk_id in chunk_ids
        }


def build_index(vectors: np.ndarray) -> faiss.Index:
    """Tìm chính xác, không xấp xỉ. Vector đã chuẩn hóa nên tích vô hướng chính là cosine."""
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(np.ascontiguousarray(vectors, dtype="float32"))
    return index


def save_dense(directory: Path, vectors: np.ndarray, corpus_version: str, details: dict) -> None:
    """Ghi chỉ mục cạnh kho. Manifest ghi sau cùng, nên lần ghi dở dang sẽ bị từ chối khi nạp.

    Ghi và đọc theo từng khối: chỉ mục của toàn kho nặng 700 MB, không nên có thêm bản sao trong RAM.
    """
    temporary = directory / (_INDEX + ".tmp")
    # Python mở tệp vì faiss.write_index không mở được đường dẫn có dấu tiếng Việt trên Windows.
    with temporary.open("wb") as file:
        faiss.write_index(build_index(vectors), faiss.PyCallbackIOWriter(file.write))
    manifest = {
        "corpus_version": corpus_version,
        "encoder_version": ENCODER_VERSION,
        "sha256": file_sha256(temporary),
        "vectors": len(vectors),
        "dimension": vectors.shape[1],
        "faiss": faiss.__version__,
        **details,
    }
    temporary.replace(directory / _INDEX)
    temporary = directory / (_MANIFEST + ".tmp")
    temporary.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(directory / _MANIFEST)


def load_dense(
    directory: Path, corpus_version: str, chunk_ids: Sequence[str], encoder: Encoder
) -> DenseIndex:
    try:
        manifest = json.loads((directory / _MANIFEST).read_text(encoding="utf-8"))
        stored = [manifest[key] for key in ("corpus_version", "encoder_version", "sha256")]
        actual = file_sha256(directory / _INDEX)
    except (OSError, ValueError, KeyError) as exc:
        raise DenseIndexNotReady(f"Không đọc được chỉ mục vector: {type(exc).__name__}") from exc
    if stored != [corpus_version, ENCODER_VERSION, actual]:
        raise DenseIndexNotReady(
            "Chỉ mục vector không khớp với kho hoặc encoder. Chạy lại: python -m ingestion.embed"
        )
    with (directory / _INDEX).open("rb") as file:
        index = faiss.read_index(faiss.PyCallbackIOReader(file.read))
    return DenseIndex(index, chunk_ids, encoder)
