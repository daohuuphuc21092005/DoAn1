"""Gộp nhiều bảng xếp hạng bằng RRF. Chỉ dùng thứ hạng, vì điểm BM25 và cosine không cùng thang đo."""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from itertools import zip_longest

RRF_C = 60  # Giá trị thường dùng; chọn lại trên bộ dev (doc/architecture.md mục 5).


def reciprocal_rank_fusion(rankings: Iterable[Sequence[str]], c: int = RRF_C) -> list[str]:
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, key in enumerate(ranking, start=1):
            scores[key] += 1 / (c + rank)
    return sorted(scores, key=lambda key: (-scores[key], key))


def interleave(rankings: Sequence[Sequence[str]]) -> list[str]:
    """Lấy lần lượt hạng nhất của từng danh sách, rồi hạng nhì... Các danh sách không trùng phần tử."""
    return [key for row in zip_longest(*rankings) for key in row if key is not None]
