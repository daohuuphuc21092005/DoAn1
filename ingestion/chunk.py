"""Chia chữ của một trang thành các đoạn chồng nhau.

Đoạn không bao giờ vượt sang trang khác, nên mỗi đoạn chỉ có đúng một số trang.
Có hai giới hạn: số từ, và số token của encoder. Bảng số liệu và danh mục tham khảo tốn nhiều token
mỗi từ; không chặn theo token thì encoder sẽ âm thầm cắt cụt phần cuối.
"""

import re
from collections.abc import Callable, Sequence
from functools import lru_cache

from tokenizers import Tokenizer

from ingestion.table_text import ROW_MARK

CHUNK_WORDS = 220
OVERLAP_WORDS = 40
CHUNK_TOKENS = 500  # Chừa chỗ cho token đầu và cuối trong giới hạn 512 đang dùng.
CHUNKING_CONFIG = f"page-words-{CHUNK_WORDS}-{OVERLAP_WORDS}-tokens-{CHUNK_TOKENS}-bge-m3-rows"

_WORD = re.compile(r"\S+")


class TokenCounter:
    """Đếm token từng từ và nhớ lại, vì cùng một từ xuất hiện rất nhiều lần trong kho."""

    def __init__(self, tokenizer_file: str):
        self._tokenizer = Tokenizer.from_file(tokenizer_file)
        self._known: dict[str, int] = {}

    def __call__(self, words: Sequence[str]) -> list[int]:
        new = sorted(set(words) - self._known.keys())
        for word, encoding in zip(
            new, self._tokenizer.encode_batch(new, add_special_tokens=False), strict=True
        ):
            self._known[word] = len(encoding.ids)
        return [self._known[word] for word in words]


@lru_cache(maxsize=1)
def token_counter(tokenizer_file: str) -> TokenCounter:
    return TokenCounter(tokenizer_file)


def split_page(
    text: str,
    count_tokens: Callable[[Sequence[str]], list[int]],
    size: int = CHUNK_WORDS,
    overlap: int = OVERLAP_WORDS,
    max_tokens: int = CHUNK_TOKENS,
) -> list[str]:
    if not 0 <= overlap < size:
        raise ValueError("overlap phải từ 0 và nhỏ hơn size")
    words = list(_WORD.finditer(text))
    costs = count_tokens([word[0] for word in words])
    chunks = []
    start = 0
    while start < len(words):
        stop, used = start + 1, costs[start]  # Luôn lấy ít nhất một từ, kể cả từ dài bất thường.
        while stop < len(words) and stop - start < size and used + costs[stop] <= max_tokens:
            used += costs[stop]
            stop += 1
        row = _row_start(text, words, start, stop)
        if row:
            stop = row
        chunks.append(text[words[start].start() : words[stop - 1].end()])
        if stop == len(words):
            break
        # Đoạn ngắn vì nhiều token thì chồng ít lại theo cùng tỷ lệ, nên vị trí bắt đầu luôn tiến lên.
        # Hàng của bảng đã đủ nghĩa khi đứng riêng nên không cần chồng.
        start = stop if row else stop - (stop - start) * overlap // size
    return chunks


def _row_start(text: str, words: list[re.Match], start: int, stop: int) -> int | None:
    """Chỗ bắt đầu hàng bị cắt ngang ở words[stop], để cả hàng sang đoạn sau. None nếu không có."""
    if stop == len(words):
        return None
    line = text.rfind("\n", 0, words[stop].start()) + 1
    if not text.startswith(ROW_MARK, line):
        return None
    first = next(i for i in range(stop, -1, -1) if words[i].start() == line)
    return first if first > start else None
