"""Những đoạn mà điểm gần nghĩa thấp không có nghĩa là lạc đề.

Encoder cho điểm thấp với mã hiệu và từ viết tắt đứng một mình ("TCVN 4054", "CBR"), dù đoạn có đúng mã đó, và
với bảng, vì chữ trích từ bảng là các dòng rời nhau.
"""

import re
import unicodedata

from retrieval.bm25 import tokenize

_WORD = re.compile(r"[^\W_]+")
# "Biên soạn sách chuyên khảo Quyển 500": có chữ và kết thúc bằng con số.
_ROW = re.compile(r"[^\W\d_].*\s\d+(?:[.,]\d+)*\s*$")
_MIN_ROWS = 3


def mentions(question: str, text: str) -> bool:
    words = tokenize(text)
    asked = tokenize(question)
    if not asked:
        return False
    if f" {' '.join(asked)} " in f" {' '.join(words)} ":
        return True
    codes = _codes(question)
    return bool(codes) and codes <= set(words)


def is_table(text: str) -> bool:
    return sum(bool(_ROW.search(line)) for line in text.split("\n")) >= _MIN_ROWS


def _codes(question: str) -> set[str]:
    """Các phần của mã như "TCVN 4054:2005": từ viết hoa và số. Chỉ có một trong hai thì chưa phải mã."""
    words = _WORD.findall(unicodedata.normalize("NFC", question))
    numbers = {word for word in words if any(c.isdigit() for c in word)}
    letters = {word for word in words if len(word) > 1 and word.isupper()}
    if not numbers or not (letters or any(c.isalpha() for word in numbers for c in word)):
        return set()
    return {word.casefold() for word in numbers | letters}
