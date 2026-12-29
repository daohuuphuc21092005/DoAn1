"""BM25 Okapi trong bộ nhớ. Chưa tách từ tiếng Việt: đây là mốc so sánh cho tuần 4.

Danh sách đoạn chứa mỗi từ nằm trong mảng NumPy: với 170.000 đoạn, để trong dict của Python thì tốn thêm
800 MB và mỗi câu hỏi mất khoảng nửa giây, vì từ như "của" có mặt ở hầu hết đoạn tiếng Việt.
"""

import math
import re
import unicodedata
from array import array
from collections import Counter
from collections.abc import Mapping, Set

import numpy as np

_TOKEN = re.compile(r"[^\W_]+")


def tokenize(text: str) -> list[str]:
    """Dùng chung cho đoạn văn và câu hỏi, để hai bên luôn tách giống nhau."""
    return _TOKEN.findall(unicodedata.normalize("NFC", text).casefold())


class BM25Index:
    def __init__(self, texts: Mapping[str, str], k1: float = 1.5, b: float = 0.75):
        self._k1 = k1
        # Xếp theo khóa, nên hai đoạn bằng điểm luôn đứng theo thứ tự khóa.
        self._keys = sorted(texts)
        self._rows: dict[str, int] = {}  # Từ -> hàng của nó trong _starts.
        rows, positions, frequencies = array("I"), array("I"), array("I")
        lengths = np.zeros(len(self._keys))
        for position, key in enumerate(self._keys):
            tokens = tokenize(texts[key])
            lengths[position] = len(tokens)
            for term, frequency in Counter(tokens).items():
                rows.append(self._rows.setdefault(term, len(self._rows)))
                positions.append(position)
                frequencies.append(frequency)

        by_term = np.argsort(np.frombuffer(rows, dtype="uint32"), kind="stable") if rows else []
        self._positions = np.array(positions, dtype="uint32")[by_term]
        self._frequencies = np.array(frequencies, dtype="uint32")[by_term]
        counts = np.bincount(np.array(rows, dtype="int64"), minlength=len(self._rows))
        self._starts = np.concatenate([[0], np.cumsum(counts)])
        average = lengths.mean() if len(lengths) else 0.0
        self._norms = k1 * (1 - b + b * lengths / average) if average else lengths

    def search(self, query: str, allowed: Set[str], limit: int) -> list[tuple[str, float]]:
        """Chỉ trả về khóa trong allowed, nên đoạn bị cấm không chiếm chỗ của đoạn được xem."""
        scores = np.zeros(len(self._keys))
        # sorted: thứ tự cộng số thực cố định, để cùng câu hỏi luôn ra cùng thứ hạng.
        for row in (self._rows.get(term) for term in sorted(set(tokenize(query)))):
            if row is None:
                continue
            found = slice(self._starts[row], self._starts[row + 1])
            positions, frequencies = self._positions[found], self._frequencies[found].astype(float)
            idf = math.log1p((len(self._keys) - len(positions) + 0.5) / (len(positions) + 0.5))
            scores[positions] += idf * frequencies * (self._k1 + 1) / (frequencies + self._norms[positions])

        matched = np.flatnonzero(scores)
        results = []
        for position in matched[np.argsort(-scores[matched], kind="stable")]:
            if len(results) == limit:
                break
            if self._keys[position] in allowed:
                results.append((self._keys[position], float(scores[position])))
        return results
