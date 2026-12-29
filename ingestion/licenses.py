"""Tìm câu nói về giấy phép Creative Commons trong chữ của tài liệu, để người duyệt xem trước.

Đây chỉ là gợi ý đọc từ chính tệp. Không quyết định quyền, và không kiểm tra câu đó có đúng hay không.
"""

import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from retrieval.corpus import Chunk

_NAMED = re.compile(r"creative\s*commons|\bCC[\s-]?BY\b|\bCC0\b", re.IGNORECASE)
# Câu nói về chính tài liệu: "This article is ... licensed under", "© 2024 ...: CC BY". Bài báo cũng hay nhắc
# giấy phép của ảnh, bộ dữ liệu hay phần mềm người khác; các câu đó không khớp mẫu nào ở đây.
_ABOUT_ITSELF = re.compile(
    r"this\s+(?:open[\s-]access\s+)?(?:article|work|paper|publication|manuscript(?:\s+version)?)\s+is\b"
    r"|this\s+is\s+an\s+open[\s-]access"
    r"|use\s+permitted\s+under"
    r"|published\s+under"
    r"|©",
    re.IGNORECASE,
)
# Tạp chí ghi tên giấy phép thành một dòng riêng, không kèm câu nào.
_ALONE = re.compile(r"creative commons attribution[\w\s-]*\d\.\d international licen[sc]e\.?", re.IGNORECASE)
_REACH = 200  # Số ký tự tối đa giữa phần nói về tài liệu và tên giấy phép.
_TAIL = 140  # Số ký tự đọc tiếp sau tên giấy phép, để thấy loại và số phiên bản.
_SENTENCE_END = re.compile(r"\.(?=\s+\D)")
_TERMS = (
    ("NC", re.compile(r"non-?\s?commercial|\bNC\b", re.IGNORECASE)),
    ("ND", re.compile(r"no-?\s?deriv|\bND\b", re.IGNORECASE)),
    ("SA", re.compile(r"share-?\s?alike|\bSA\b", re.IGNORECASE)),
)


@dataclass(frozen=True)
class LicenseNote:
    code: str  # Ví dụ "CC BY-NC 4.0"; "CC" khi câu không nói rõ loại.
    page: int
    text: str  # Câu gốc trong tệp.
    about_itself: bool  # False: tệp chỉ nhắc tới giấy phép này, có thể là của thứ khác.


def find_licenses(chunks: Iterable[Chunk]) -> dict[str, LicenseNote]:
    """Câu giấy phép theo document_id. Tài liệu không nhắc tới Creative Commons thì không có mặt."""
    passages = defaultdict(list)
    for chunk in chunks:
        passages[chunk.document_id].append((chunk.page, chunk.text))
    notes = {document_id: find_license(found) for document_id, found in passages.items()}
    return {document_id: note for document_id, note in notes.items() if note}


def find_license(passages: Iterable[tuple[int, str]]) -> LicenseNote | None:
    """Chọn câu nói về chính tài liệu nếu có, rồi tới câu ghi rõ loại giấy phép, rồi tới trang nhỏ nhất."""
    notes = [note for page, text in passages for note in _notes(page, text)]
    return min(notes, key=lambda note: (not note.about_itself, -len(note.code), note.page), default=None)


def _notes(page: int, text: str) -> list[LicenseNote]:
    # Lọc nhanh: gần như mọi đoạn đều dừng ở đây.
    if "ommons" not in text and "OMMONS" not in text and "CC" not in text:
        return []
    notes, named_until, covered_until = [], 0, 0
    for match in _NAMED.finditer(text):
        # Phần nói về tài liệu chỉ tính cho tên giấy phép đầu tiên sau nó: câu sau có thể nói về thứ khác.
        opening = _ABOUT_ITSELF.search(text, max(named_until, match.start() - _REACH), match.start())
        named_until = match.end()
        if match.start() < covered_until and not opening:
            continue  # Nhắc lại trong cùng câu, như "Creative Commons Attribution (CC BY)".
        stop = _SENTENCE_END.search(text, match.end(), match.end() + _TAIL)
        covered_until = stop.end() if stop else match.end() + _TAIL
        begin = opening.start() if opening else max(0, match.start() - 100)
        quote = " ".join(text[begin:covered_until].split())
        if covered_until < len(text) and not stop:
            quote = quote.rsplit(" ", 1)[0] + "…"  # Câu còn dài: cắt ở ranh giới từ.
        notes.append(
            LicenseNote(
                code=_code(text[match.start() : covered_until]),
                page=page,
                text=quote,
                about_itself=bool(opening) or _ALONE.fullmatch(_line_of(text, match)) is not None,
            )
        )
    return notes


def _line_of(text: str, match: re.Match) -> str:
    return text[text.rfind("\n", 0, match.start()) + 1 :].split("\n", 1)[0].strip()


def _code(text: str) -> str:
    if re.match(r"CC0\b", text, re.IGNORECASE):
        return "CC0"
    if not re.search(r"attribution|\bby\b", text, re.IGNORECASE):
        return "CC"
    terms = "".join(f"-{name}" for name, pattern in _TERMS if pattern.search(text))
    version = re.search(r"\b[1-4]\.\d\b", text)
    return f"CC BY{terms}" + (f" {version[0]}" if version else "")
