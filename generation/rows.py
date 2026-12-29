"""Đưa tên mục vào từng dòng của bảng, để một dòng đứng riêng vẫn đủ nghĩa.

Chữ trích từ bảng chỉ còn là các dòng rời: "+ Thuộc danh mục ISI Bài 750" không cho biết đó là công bố, phản
biện hay biên tập bài báo. Mô hình hay lấy nhầm dòng ở chỗ này, còn người đọc xem câu trích cũng không biết.
"""

import re

_BULLET = re.compile(r"\s*-?[-+*•–]\s+(?=\S)")
_VALUE = re.compile(r"[^\W\d_].*\s\d+(?:[.,]\d+)*\s*$")
_MAX_ROW = 15
_NUMBERED = re.compile(r"\s*\d+(?:\.\d+)*\s*(?:\|\s*|[.)]?\s+(?=[^\W\d_]))")
_MAX_NAME = 40
_PAGE_NUMBER = re.compile(r"\W*(?:\w{0,2}\d\w{0,2})?\W*")  # Gồm cả "l6", chữ OCR đọc sai của "16".
# Giữa hai gạch đầu dòng có nhiều dòng hơn số này thì coi như đã sang phần khác.
_MAX_GAP = 2
# Bảng sang trang: số dòng tối đa đứng trên gạch đầu dòng đầu tiên, thường là đầu bảng in lại.
_MAX_TOP = 5
_FROM_PAGE_BEFORE = " (mục ở trang trước)"


def name_rows(passage: str, before: str = "") -> str:
    """Thêm tên mục phía trên vào đầu mỗi dòng của bảng; chữ còn lại giữ nguyên.

    Bảng ở đây là các gạch đầu dòng chung một mục, trong đó có dòng kết thúc bằng con số.
    before là chữ cuối trang trước, chỉ đưa vào khi passage đứng đầu trang.
    """
    lines = passage.split("\n")
    groups = _groups(lines)
    if groups and before:
        top = lines[: groups[0][1][0]]
        if len(top) <= _MAX_TOP and _heading(top) is None and (name := _open_section(before)):
            groups[0] = (name + _FROM_PAGE_BEFORE, groups[0][1])
    for name, rows in groups:
        if name and any(_VALUE.search(lines[i]) for i in rows):
            for i in rows:
                bullet = _BULLET.match(lines[i]).group()
                row = lines[i][len(bullet) :]
                if len(row.split()) <= _MAX_ROW:
                    lines[i] = f"{bullet}{name}: {row}"
    return "\n".join(lines)


def _groups(lines: list[str]) -> list[tuple[str, list[int]]]:
    """Các gạch đầu dòng xếp theo mục: tên mục (rỗng khi không biết) và vị trí từng dòng."""
    groups: list[tuple[str, list[int]]] = []
    previous = -1
    for i, line in enumerate(lines):
        if not _BULLET.match(line):
            continue
        between = lines[previous + 1 : i]
        name = _name(between)
        if name or not groups or len(between) > _MAX_GAP:
            groups.append((name, []))
        groups[-1][1].append(i)
        previous = i
    return groups


def _open_section(page: str) -> str:
    """Mục còn dở ở cuối trang: tên vừa nêu mà chưa có dòng nào, hoặc mục của dòng cuối cùng."""
    lines = page.split("\n")
    while lines and _PAGE_NUMBER.fullmatch(lines[-1]):
        lines.pop()
    groups = _groups(lines)
    rest = lines[groups[-1][1][-1] + 1 :] if groups else lines
    name = _name(rest) or (groups[-1][0] if groups and len(rest) <= _MAX_GAP else "")
    # Có chữ số thì phần lớn là công thức hay một câu trong bài, không phải tên mục.
    return "" if re.search(r"\d", name) else name


def _name(between: list[str]) -> str:
    """Tên mục nằm ngay trên một gạch đầu dòng. Rỗng khi không có, hoặc khi tên bị cắt mất phần đầu."""
    start = _heading(between)
    if start is None:
        return ""
    texts = [_NUMBERED.sub("", line) if _is_numbered(line) else line.strip() for line in between]
    # Ô có nhiều dòng thì số thứ tự có khi nằm ở dòng giữa; chữ thường ở đầu dòng nghĩa là còn phần phía trên.
    while start >= 0 and texts[start][:1].islower():
        start -= 1
    name = " ".join(texts[start:]).strip(" -.:;,") if start >= 0 else ""
    return name if len(name.split()) <= _MAX_NAME else ""


def _heading(between: list[str]) -> int | None:
    """Vị trí dòng nêu tên mục: dòng có số thứ tự gần nhất, hoặc dòng cuối nếu kết thúc bằng dấu hai chấm."""
    numbered = [i for i, line in enumerate(between) if _is_numbered(line)]
    if numbered:
        return numbered[-1]
    return len(between) - 1 if between and between[-1].rstrip().endswith(":") else None


def _is_numbered(line: str) -> bool:
    """Dòng mở đầu bằng số thứ tự của mục: "2.1 Công bố", "1.5.5 | sáng tạo"; không phải "5 ngày kể từ"."""
    match = _NUMBERED.match(line)
    return bool(match) and ("|" in match.group() or line[match.end() :][:1].isupper())
