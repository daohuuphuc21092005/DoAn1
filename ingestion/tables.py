"""Tìm các ô của bảng kẻ đủ đường trong ảnh trang scan.

Chỉ nhận bảng kẻ đều: mọi đường dọc chạy suốt bảng, mọi đường ngang cắt đủ các cột. Bảng có ô gộp thì bỏ qua,
vì ghép nhầm hàng còn tệ hơn để nguyên các dòng chữ. Số đo: doc/adr/0007-doc-bang-theo-o.md.
"""

from collections.abc import Sequence
from itertools import combinations, pairwise

import numpy as np

# Trái, trên, phải, dưới; tính bằng điểm ảnh. Mọi khoảng cách dưới đây dành cho ảnh 300 dpi.
Box = tuple[int, int, int, int]
Table = list[list[Box]]  # Từng hàng, mỗi hàng có một ô cho mỗi cột.

_INK = 170  # Điểm ảnh tối hơn mức này là mực.
_STRIP = 60  # Đường dọc được dò trong từng dải cao 5 mm: chữ không cao tới mức đó.
_EDGE = 0.015  # Viền trang quét hay có vệt đen dọc.
_NEAR = 12  # Hai vị trí cách nhau ít hơn mức này là cùng một đường; đủ cho trang nghiêng khoảng 0,3 độ.
_BIN = 12  # Đường ngang có khi chỉ là hàng chấm, nên xét từng quãng này có mực hay không.
_COVERED = 0.85
_MARGIN = 6  # Lùi vào trong ô để không dính đường kẻ.
_MIN_ROWS = 3


def find_tables(gray: np.ndarray) -> list[Table]:
    ink = gray < _INK
    lines_at = _vertical_lines(ink)
    tables = []
    for first, last in _runs(np.array([len(found) >= 3 for found in lines_at])):
        columns = _columns(lines_at[first:last], first)
        top, bottom = max(0, first - 1) * _STRIP, min(len(ink), (last + 1) * _STRIP)
        rows = _rows(ink[top:bottom], top, columns) if columns else []
        if len(rows) > _MIN_ROWS:
            tables.append([_cells(upper, lower, columns) for upper, lower in pairwise(rows)])
    return tables


def _vertical_lines(ink: np.ndarray) -> list[list[float]]:
    """Vị trí ngang của các đường dọc trong từng dải."""
    height, width = ink.shape
    wide = ink.copy()  # Nới mỗi bên một điểm ảnh, vì trang nghiêng thì đường dọc lệch dần.
    wide[:, 1:] |= ink[:, :-1]
    wide[:, :-1] |= ink[:, 1:]
    strips = height // _STRIP
    dark = wide[: strips * _STRIP].reshape(strips, _STRIP, width).mean(axis=1) > 0.9
    edge = int(width * _EDGE)
    dark[:, :edge] = dark[:, width - edge :] = False
    return [[(start + stop - 1) / 2 for start, stop in _runs(strip)] for strip in dark]


def _columns(lines_at: Sequence[list[float]], first: int) -> list[np.ndarray]:
    """Mỗi đường dọc là các cặp (y, x) từ trên xuống. Rỗng khi có đường chỉ chạy một phần bảng."""
    lines: list[list[tuple[float, float]]] = []
    for strip, found in enumerate(lines_at, start=first):
        for x in found:
            line = next((line for line in lines if abs(line[-1][1] - x) < _NEAR), None)
            if line is None:
                lines.append(line := [])
            line.append(((strip + 0.5) * _STRIP, x))
    full = [line for line in lines if len(line) >= 0.8 * len(lines_at)]
    if any(len(line) > 2 for line in lines if line not in full):
        return []
    return sorted((np.array(line) for line in full), key=lambda line: line[0][1])


def _rows(ink: np.ndarray, top: int, columns: list[np.ndarray]) -> list[list[float]]:
    """Các đường ngang; mỗi đường là vị trí y ở từng cột. Rỗng khi có ô gộp."""
    thick = ink.copy()  # Nới lên xuống 3 điểm ảnh để đường hơi nghiêng vẫn liền.
    for shift in (1, 2, 3):
        thick[shift:] |= ink[:-shift]
        thick[:-shift] |= ink[shift:]
    found = []
    for left, right in pairwise(columns):
        inside = thick[:, int(left[:, 1].max()) + _MARGIN : int(right[:, 1].min()) - _MARGIN]
        bins = inside.shape[1] // _BIN
        if not bins:
            return []
        covered = inside[:, : bins * _BIN].reshape(len(inside), bins, _BIN).any(axis=2).mean(axis=1)
        found.append([top + (start + stop - 1) / 2 for start, stop in _runs(covered >= _COVERED)])

    rows = []
    for y in min(found, key=len):
        nearest = [min(ys, key=lambda other: abs(other - y)) for ys in found]
        if all(abs(other - y) <= _NEAR for other in nearest):
            rows.append(nearest)
    # Một dòng chữ kín cả cột cũng giống đường kẻ, nhưng không trùng chỗ ở hai cột; đường của ô gộp thì có.
    extra = [[y for y in ys if y not in {row[i] for row in rows}] for i, ys in enumerate(found)]
    shared = sum(abs(a - b) <= _NEAR for one, two in combinations(extra, 2) for a in one for b in two)
    return [] if shared > 1 else rows


def _cells(upper: list[float], lower: list[float], columns: list[np.ndarray]) -> list[Box]:
    middle = (upper[0] + lower[0]) / 2
    xs = [round(float(np.interp(middle, line[:, 0], line[:, 1]))) for line in columns]
    return [
        (left + _MARGIN, round(top) + _MARGIN, right - _MARGIN, round(bottom) - _MARGIN)
        for (left, right), top, bottom in zip(pairwise(xs), upper, lower, strict=True)
    ]


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """Các quãng True liên tiếp, dạng [đầu, cuối)."""
    edges = np.flatnonzero(np.diff(np.concatenate(([0], mask.astype(np.int8), [0]))))
    return [(int(start), int(stop)) for start, stop in zip(edges[::2], edges[1::2], strict=True)]
