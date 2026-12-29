"""Dựng ảnh một trang PDF, cho OCR và cho người duyệt xem."""

import struct
import zlib

import numpy as np
import pypdfium2

from ingestion.extract import PDFIUM_LOCK, ExtractionError


def render_rgb(document: pypdfium2.PdfDocument, number: int, dpi: int, turns: int = 0) -> np.ndarray:
    """Mảng cao x rộng x 3. turns: số lần xoay 90 độ ngược chiều kim đồng hồ."""
    with PDFIUM_LOCK:
        pixels = document[number - 1].render(scale=dpi / 72, rev_byteorder=True).to_numpy()[:, :, :3].copy()
    return np.rot90(pixels, turns)


def page_png(data: bytes, number: int, dpi: int, turns: int = 0) -> bytes:
    try:
        with PDFIUM_LOCK:
            document = pypdfium2.PdfDocument(data)
        return _png(render_rgb(document, number, dpi, turns))
    except pypdfium2.PdfiumError as exc:
        raise ExtractionError("unreadable_page") from exc


def _png(pixels: np.ndarray) -> bytes:
    """PNG RGB 8 bit bằng thư viện chuẩn, để không thêm thư viện ảnh."""
    height, width, _ = pixels.shape
    # Mỗi dòng ảnh bắt đầu bằng một byte 0: không dùng bộ lọc.
    rows = np.zeros((height, 1 + width * 3), dtype=np.uint8)
    rows[:, 1:] = pixels.reshape(height, width * 3)

    def part(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + part(b"IHDR", header)
        + part(b"IDAT", zlib.compress(rows.tobytes(), 4))
        + part(b"IEND", b"")
    )
