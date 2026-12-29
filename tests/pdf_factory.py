"""Tạo PDF nhỏ có chữ tiếng Việt cho test, không cần thêm thư viện và không lấy từ Data/.

Chữ được đặt giống PDF do Word xuất ra: chữ không dấu dùng một phông, chữ có dấu dùng phông khác,
mỗi lần đổi phông là một khối riêng có tọa độ riêng. Chỗ đổi phông nằm giữa từ ("c" + "ầu"),
và đó là nơi công cụ đọc PDF dễ chèn nhầm khoảng trắng.
"""

import re

_SIZE = 10
_ADVANCE = 5  # Mọi chữ rộng 500/1000 cỡ chữ.


def make_pdf(pages: list[str]) -> bytes:
    """Mỗi phần tử là chữ của một trang; chuỗi rỗng cho ra trang trống, giống trang scan."""
    accented = sorted({c for text in pages for c in text if not c.isascii()})
    codes = {c: index for index, c in enumerate(accented, start=0x100)}
    objects = ["", "", *_fonts(codes)]  # Hai chỗ đầu điền sau: Catalog và Pages.
    kids = []
    for text in pages:
        content = "\n".join(_line(line, 780 - 14 * row, codes) for row, line in enumerate(text.split("\n")))
        objects.append(_stream(content))
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 842 842] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {len(objects)} 0 R >>"
        )
        kids.append(f"{len(objects)} 0 R")
    objects[0] = "<< /Type /Catalog /Pages 2 0 R >>"
    objects[1] = f"<< /Type /Pages /Count {len(kids)} /Kids [{' '.join(kids)}] >>"
    return _assemble(objects)


def _line(line: str, y: int, codes: dict[str, int]) -> str:
    blocks = []
    for run in re.finditer(r"[\x00-\x7f]+|[^\x00-\x7f]+", line):
        x = 50 + _ADVANCE * run.start()
        plain = run[0].isascii()
        shown = "".join(f"{ord(c):02X}" if plain else f"{codes[c]:04X}" for c in run[0])
        font = "F1" if plain else "F2"
        blocks.append(f"q BT /{font} {_SIZE} Tf 1 0 0 1 {x} {y} Tm [<{shown}>] TJ ET Q")
    return "\n".join(blocks)


def _fonts(codes: dict[str, int]) -> list[str]:
    """Các đối tượng số 3 đến 6."""
    widths = " ".join(["500"] * 95)
    mapping = "\n".join(f"<{code:04X}> <{c.encode('utf-16-be').hex()}>" for c, code in codes.items())
    cmap = (
        "/CIDInit /ProcSet findresource begin 12 dict begin begincmap\n"
        "/CMapName /T def /CMapType 2 def\n"
        "1 begincodespacerange <0000> <FFFF> endcodespacerange\n"
        f"{len(codes)} beginbfchar\n{mapping}\nendbfchar\n"
        "endcmap end end"
    )
    return [
        "<< /Type /Font /Subtype /TrueType /BaseFont /Helvetica /Encoding /WinAnsiEncoding "
        f"/FirstChar 32 /LastChar 126 /Widths [{widths}] >>",
        "<< /Type /Font /Subtype /Type0 /BaseFont /Helvetica /Encoding /Identity-H "
        "/DescendantFonts [5 0 R] /ToUnicode 6 0 R >>",
        "<< /Type /Font /Subtype /CIDFontType2 /BaseFont /Helvetica /DW 500 "
        "/CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> >>",
        _stream(cmap),
    ]


def _assemble(objects: list[str]) -> bytes:
    body, offsets = b"%PDF-1.4\n", []
    for number, content in enumerate(objects, start=1):
        offsets.append(len(body))
        body += f"{number} 0 obj\n{content}\nendobj\n".encode("latin-1")
    xref = "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    trailer = (
        f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{xref}"
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{len(body)}\n%%EOF"
    )
    return body + trailer.encode("latin-1")


def _stream(content: str) -> str:
    return f"<< /Length {len(content)} >>\nstream\n{content}\nendstream"
