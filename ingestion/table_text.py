"""Chữ của bảng: cách ghi trong chữ của trang, và cách viết từng hàng cho đủ nghĩa trước khi chia đoạn.

Trong chữ của trang, mỗi hàng là một dòng "| 1.4.3 | Tham gia cuộc thi cấp Quốc gia | | |", giống bảng gốc
để người duyệt đối chiếu. Đứng một mình thì "| | + Giải nhì | Công trình | 1200 |" không cho biết là cuộc thi
nào, nên khi chia đoạn nó được viết thành "▪ Tham gia cuộc thi cấp Quốc gia – Giải nhì: Đơn vị: Công trình;
Tổng giờ chuẩn: 1200". Mọi chữ thêm vào đều lấy từ chính bảng đó.
"""

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, field

ROW_MARK = "▪"
FROM_PAGE_BEFORE = " (mục ở trang trước)"

_BULLET = re.compile(r"\W*[-+*•]\s*(?=\w)")
_ROMAN = re.compile(r"[IVXl]+")
_EDGES = " .,:;-–_“”\"'!"
# Bảng sang trang: trang trước còn nhiều nhất chừng này dòng dưới bảng (số trang), trang sau có nhiều nhất
# chừng này dòng phía trên.
_MAX_AFTER, _MAX_TOP = 2, 5
_MAX_ORDINAL = 4  # "TT", "STT", và ô ở hàng đánh số cột "(1) (2)".


def table_line(cells: Sequence[str]) -> str:
    return f"| {' | '.join(cell.replace('|', ' ').strip() for cell in cells)} |"


def is_table_line(line: str) -> bool:
    return len(line) > 2 and line.startswith("|") and line.endswith("|")


def spell_out(pages: Sequence[str]) -> list[str]:
    """Viết lại các hàng của bảng trên mọi trang của một tài liệu; chữ ngoài bảng giữ nguyên."""
    table: _Table | None = None
    spelled = []
    for number, text in enumerate(pages):
        lines, out = text.split("\n"), []
        top = next((i for i, line in enumerate(lines) if is_table_line(line)), None)
        if top is None or top > _MAX_TOP:
            table = None
        inside, after = False, 0
        for line in lines:
            if not is_table_line(line):
                if inside:
                    out += table.close()
                    inside, after = False, 0
                after += 1
                if table and table.page == number and after > _MAX_AFTER:
                    table = None
                out.append(line)
                continue
            cells = [cell.strip() for cell in line[1:-1].split("|")]
            if not inside:
                starts = table is None or not table.continues_with(cells)
                if starts:
                    titled = all(cells) and not any(cell.isdigit() for cell in cells)
                    table = _Table(cells if titled else [""] * len(cells))
                inside = True
                table.page = number
                if table.is_header(cells):
                    table.fresh = True
                    out.append(" ".join(cell for cell in cells if cell))
                    continue
            out += table.read(cells)
        if inside:
            out += table.close()
        spelled.append("\n".join(out))
    return spelled


@dataclass
class _Heading:
    name: str
    page: int
    depth: int
    used: bool = False  # Đã có hàng nào nằm dưới nó trên trang đang đọc.
    bulleted: bool = False  # Các hàng nằm dưới nó có gạch đầu dòng.


@dataclass
class _Table:
    columns: list[str]  # Tên cột, lấy từ hàng đầu tiên.
    page: int = 0
    headings: list[_Heading] = field(default_factory=list)
    number: tuple[int, ...] = ()  # Số thứ tự của hàng gần nhất: (1, 4, 3).
    has_rows: bool = False  # Số thứ tự đó đã có số liệu, của chính nó hoặc của hàng nằm dưới.
    fresh: bool = False  # Vừa đọc xong hàng tên cột.

    @property
    def numbered(self) -> bool:
        return len(self.columns) > 2 and len(self.columns[0]) <= _MAX_ORDINAL

    def continues_with(self, cells: list[str]) -> bool:
        """Trang sau in lại đầu bảng, hoặc bỏ đầu bảng mà viết tiếp luôn."""
        return len(cells) == len(self.columns) and (self.is_header(cells) or not all(cells))

    def is_header(self, cells: list[str]) -> bool:
        """So không dấu, vì mỗi trang OCR sai một kiểu."""
        ours, theirs = (set(_plain(" ".join(row)).split()) for row in (self.columns, cells))
        return len(ours & theirs) >= 0.6 * max(len(ours), len(theirs), 1)

    def read(self, cells: list[str]) -> list[str]:
        cells = (cells + [""] * len(self.columns))[: max(len(self.columns), len(cells))]
        fresh, self.fresh = self.fresh, False
        if fresh and all(cells) and max(map(len, cells)) <= _MAX_ORDINAL:
            return []  # Hàng "(1) (2) (3) (4)" đánh số cột.
        label = cells[0] if self.numbered else ""
        first = 1 if self.numbered else 0
        raw, values = cells[first], cells[first + 1 :]
        bullet = _BULLET.match(raw)
        name = raw[bullet.end() if bullet else 0 :].strip(_EDGES)
        if not any(values) and not bullet:  # Có gạch đầu dòng mà không có số liệu thì là OCR đọc sót.
            return self._heading(label, name)
        return self._row(label, name, bool(bullet), first + 1, values)

    def close(self) -> list[str]:
        """Hết trang hoặc hết bảng: mục chưa có hàng nào trên trang này thì vẫn phải có mặt trong chữ."""
        out = self._unused(0)
        for heading in self.headings:
            heading.used = True
        return out

    def _heading(self, label: str, name: str) -> list[str]:
        if not name:
            return []
        if name.isupper() or (label and _ROMAN.fullmatch(label)):  # Phần lớn của bảng: I, II, III.
            out = self._unused(0)
            self.headings, self.number, self.has_rows = [], (), False
            return [*out, name]
        # Mục con không có số thứ tự nằm dưới mục có số gần nhất.
        depth = self._depth(label) if label else len(self.number) + 1
        out = self._unused(depth)
        self.headings = [h for h in self.headings if h.depth < depth]
        self.headings.append(_Heading(name, self.page, depth))
        return out

    def _row(self, label: str, name: str, bullet: bool, first: int, values: list[str]) -> list[str]:
        depth = self._depth(label) if label else len(self.number) + 2
        last = self.headings[-1] if self.headings else None
        # "Nhận xét tóm tắt luận án" đứng sau các gạch đầu dòng thì không còn thuộc mục con phía trên nữa.
        if not label and not bullet and last and last.bulleted and last.depth > len(self.number):
            depth = last.depth
        out = self._unused(depth)
        self.headings = [h for h in self.headings if h.depth < depth]
        self.has_rows = True
        if self.headings:
            self.headings[-1].bulleted = bullet
        for heading in self.headings:
            heading.used = True
        names = [heading.name for heading in self.headings]
        if older := [i for i, heading in enumerate(self.headings) if heading.page < self.page]:
            names[older[-1]] += FROM_PAGE_BEFORE
        titles = (self.columns[first:] + [""] * len(values))[: len(values)]
        pairs = zip(titles, values, strict=True)
        shown = "; ".join(f"{title}: {value}" if title else value for title, value in pairs if value)
        spelled = f"{ROW_MARK} {' – '.join(part for part in [*names, name] if part)}"
        return [*out, f"{spelled}: {shown}" if shown else spelled]

    def _unused(self, depth: int) -> list[str]:
        """Các mục từ độ sâu này trở đi sắp bị thay mà chưa có hàng nào: "7.5 Một số hoạt động khác"."""
        return [f"{ROW_MARK} {h.name}" for h in self.headings if h.depth >= depth and not h.used]

    def _depth(self, label: str) -> int:
        """Độ sâu của mục, và ghi nhớ số thứ tự của nó.

        OCR hay làm mất dấu chấm ("142", "13.1"), nên so chữ số với những số có thể đứng tiếp theo.
        """
        digits = re.sub(r"\D", "", label)
        previous = self.number
        following = [(*previous, 1)] + [
            (*previous[:i], previous[i] + 1) for i in reversed(range(len(previous)))
        ]
        match = next((n for n in following if previous and "".join(map(str, n)) == digits), None)
        parts = tuple(int(part) for part in re.findall(r"\d+", label))
        if match is None and not previous and digits:
            match = parts if len(parts) > 1 else tuple(int(digit) for digit in digits)
        if match is None and previous and len(parts) > 1 and parts[0] == previous[0]:
            match = parts  # Có hàng bị sót ở giữa.
        if match is None:  # Không đọc được số: ngang hàng với mục trước, hoặc là mục con đầu tiên của nó.
            match = following[1] if previous and self.has_rows else (*previous, 1)
        self.number, self.has_rows = match, False
        return len(match)


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    return re.sub(r"\W+", " ", "".join(c for c in text if not unicodedata.combining(c)))
