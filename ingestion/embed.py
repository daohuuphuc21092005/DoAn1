"""Tạo vector cho mọi đoạn của kho rồi ghi chỉ mục FAISS cạnh kho.

    python -m ingestion.embed --device cuda

Chạy lại được sau khi bị ngắt: đoạn đã có vector thì không tính lại. GPU của máy phát triển từng tính sai
mà không báo lỗi, nên mỗi mẻ tính trên GPU phải được đối chiếu với CPU trước khi dùng.
"""

import argparse
import gc
import hashlib
import logging
import time
from collections import defaultdict
from importlib.metadata import version
from pathlib import Path

import numpy as np

from retrieval.corpus import load_corpus
from retrieval.dense import save_dense
from retrieval.encoder import ENCODER_VERSION, BgeM3Encoder, Encoder

SHARD = 512  # Số đoạn mỗi mẻ: mỗi mẻ là một tệp và được kiểm tra một lần.
BATCH = 8  # Trên GTX 1650 (4 GB), 8 nhanh hơn 16.
SAMPLES = 8  # Số đoạn của mỗi mẻ GPU được tính lại trên CPU (CPU chỉ đạt khoảng 1 đoạn mỗi giây).
MIN_COSINE = 0.9999
MAX_NEW = 1000  # Số đoạn mới tối đa mã hóa ngay trong máy chủ; CPU mất khoảng 15 phút.
_UNCHECKED = ".unchecked.npz"

logger = logging.getLogger(__name__)


class TooManyNewTexts(Exception):
    """Thiếu quá nhiều vector để tính ngay trong máy chủ."""


def text_key(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def encode_missing(texts: dict[str, str], cache: Path, encoder: Encoder, *, checked: bool) -> None:
    """Tính vector cho các đoạn chưa có. Xếp theo độ dài để ít phải đệm thêm token rỗng."""
    cache.mkdir(parents=True, exist_ok=True)
    missing = sorted(texts.keys() - _known_keys(cache), key=lambda key: (len(texts[key]), key))
    # Đoạn ngắn chạy trước, nên ước lượng thời gian theo số ký tự thay vì số đoạn.
    remaining = total = sum(len(texts[key]) for key in missing)
    started = time.monotonic()
    for start in range(0, len(missing), SHARD):
        keys = missing[start : start + SHARD]
        batches = [keys[i : i + BATCH] for i in range(0, len(keys), BATCH)]
        vectors = np.concatenate(
            [encoder.encode_passages([texts[key] for key in batch]) for batch in batches]
        )
        name = text_key("".join(keys))[:16] + (".npz" if checked else _UNCHECKED)
        temporary = cache / (name + ".tmp")
        with temporary.open("wb") as file:
            np.savez(file, keys=np.array(keys), vectors=vectors)
        temporary.replace(cache / name)
        remaining -= sum(len(texts[key]) for key in keys)
        minutes = (time.monotonic() - started) / (total - remaining) * remaining / 60
        logger.info("Đã tính %d/%d đoạn, còn khoảng %.0f phút", start + len(keys), len(missing), minutes)


def check_gpu_shards(texts: dict[str, str], cache: Path, reference: Encoder) -> int:
    """Nhận mẻ nào khớp với CPU, xóa cả mẻ nếu có một đoạn lệch. Trả về số mẻ bị xóa."""
    rejected = 0
    for shard in sorted(cache.glob("*" + _UNCHECKED)):
        keys, vectors = _read(shard)
        rows = [row for row, key in enumerate(keys) if key in texts]
        rows = np.random.default_rng(0).permutation(rows)[:SAMPLES].astype(int)
        expected = [reference.encode_passages([texts[keys[row]]])[0] for row in rows]
        if len(rows) and _is_valid(vectors) and np.min(np.sum(vectors[rows] * expected, axis=1)) > MIN_COSINE:
            shard.replace(cache / shard.name.replace(_UNCHECKED, ".npz"))
        else:
            logger.warning("Mẻ %s không khớp CPU, bỏ cả mẻ", shard.name)
            shard.unlink()
            rejected += 1
    return rejected


def collect(keys: list[str], cache: Path) -> np.ndarray:
    """Vector theo đúng thứ tự keys. Dừng nếu thiếu hoặc hỏng, thay vì ghi một chỉ mục sai."""
    rows: dict[str, list[int]] = defaultdict(list)  # Các đoạn trùng chữ dùng chung một vector.
    for row, key in enumerate(keys):
        rows[key].append(row)
    vectors = np.empty((len(keys), 0))
    for shard in cache.glob("*.npz"):
        if shard.name.endswith(_UNCHECKED):
            continue
        names, values = _read(shard)
        used = [i for i, name in enumerate(names) if name in rows]
        if not _is_valid(values[used]):
            raise ValueError("Có vector chứa NaN hoặc chưa chuẩn hóa")
        if not vectors.size:  # Cấp chỗ một lần rồi điền dần, để RAM không phải giữ hai bản.
            vectors = np.empty((len(keys), values.shape[1]), dtype=values.dtype)
        for i in used:
            vectors[rows.pop(names[i])] = values[i]
    if rows:
        raise KeyError(f"Còn {len(rows)} đoạn chưa có vector")
    return vectors


def update_vectors(corpus_dir: Path, texts: list[str], encoder: Encoder) -> np.ndarray:
    """Vector cho toàn bộ kho sau một thay đổi nhỏ: chỉ tính đoạn chưa có, bằng CPU của máy chủ."""
    cache = corpus_dir / "vectors" / ENCODER_VERSION
    keys = [text_key(text) for text in texts]
    by_key = dict(zip(keys, texts, strict=True))
    if len(by_key.keys() - _known_keys(cache)) > MAX_NEW:
        raise TooManyNewTexts
    encode_missing(by_key, cache, encoder, checked=True)
    return collect(keys, cache)


def _known_keys(cache: Path) -> set[str]:
    return {key for shard in cache.glob("*.npz") for key in _read(shard)[0]}


def _is_valid(vectors: np.ndarray) -> bool:
    return bool(np.all(np.abs(np.linalg.norm(vectors, axis=1) - 1) < 1e-3))  # NaN cũng làm sai điều kiện này.


def _read(shard: Path) -> tuple[list[str], np.ndarray]:
    with np.load(shard) as data:
        return data["keys"].tolist(), data["vectors"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Tạo vector và chỉ mục FAISS cho kho đã dựng.")
    parser.add_argument("--corpus-dir", type=Path, default=Path("artifacts/corpus"))
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    corpus = load_corpus(args.corpus_dir)
    keys = [text_key(chunk.text) for chunk in corpus.chunks.values()]
    texts = dict(zip(keys, (chunk.text for chunk in corpus.chunks.values()), strict=True))
    cache = args.corpus_dir / "vectors" / ENCODER_VERSION

    if args.device == "cuda":
        encode_missing(texts, cache, BgeM3Encoder("cuda"), checked=False)
        gc.collect()  # Trả bộ nhớ của mô hình trên GPU trước khi nạp bản CPU.
    encoder = BgeM3Encoder("cpu")
    rejected = check_gpu_shards(texts, cache, encoder)
    encode_missing(texts, cache, encoder, checked=True)

    vectors = collect(keys, cache)
    details = {
        "device_of_last_run": args.device,  # Mẻ từ các lần chạy trước có thể tính trên thiết bị khác.
        "gpu_shards_rejected": rejected,
        "chunks_truncated": encoder.count_truncated(list(texts.values())),
        "distinct_texts": len(texts),
        "distinct_vectors": len({hashlib.sha256(vector).digest() for vector in vectors}),
        "torch": version("torch"),
        "transformers": version("transformers"),
    }
    save_dense(args.corpus_dir, vectors, corpus.version, details)
    logger.info("%s: %d vector. %s", corpus.version, len(vectors), details)


if __name__ == "__main__":
    main()
