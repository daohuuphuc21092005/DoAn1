"""Trích chữ từ PDF theo từng trang vật lý (đánh số từ 1).

Dùng pypdfium2 (giấy phép BSD/Apache). Lý do chọn và số đo: doc/adr/0001-doc-pdf-bang-pypdfium2.md.
"""

import logging
import re
import unicodedata
from dataclasses import dataclass
from importlib.metadata import version
from threading import Lock

import pypdfium2

# Tăng số sau "clean" khi sửa clean_text hoặc cách xếp trạng thái trang, để bỏ kết quả đã lưu đệm.
EXTRACTION_VERSION = f"pypdfium2-{version('pypdfium2')}-clean2"
MIN_LETTERS = 50  # Ít chữ cái hơn mức này thì coi là trang scan, cần OCR.

PAGE_OK = "ok"
PAGE_OCR_REQUIRED = "ocr_required"
PAGE_OCR = "ocr"  # Chữ do ingestion.ocr nhận dạng từ ảnh, chưa chắc đúng.
PAGE_REVIEWED = "reviewed"  # Chữ OCR đã được người duyệt sửa và xác nhận.
PAGE_FAILED = "failed"

_LIGATURES = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "\u00ad": ""})
_HYPHEN_BREAK = re.compile(r"(?<=\w)-\n(\w)")

PDFIUM_LOCK = Lock()  # pdfium không an toàn khi nhiều luồng gọi cùng lúc.

logger = logging.getLogger(__name__)


class ExtractionError(Exception):
    """Không mở được tệp dưới dạng PDF."""


@dataclass(frozen=True)
class Page:
    number: int
    text: str
    status: str


def clean_text(raw: str) -> str:
    """Chuẩn hóa NFC, bỏ ký tự điều khiển, nối từ bị ngắt dòng; giữ xuống dòng."""
    text = raw.replace("\r\n", "\n").replace("\r", "\n").translate(_LIGATURES)
    # pdfium thay dấu gạch nối và chỗ xuống dòng bằng U+FFFE.
    text = re.sub("\ufffe\n?", "-\n", text)
    # Cs: ký tự surrogate lẻ mà một số PDF tạo ra, không ghi được bằng UTF-8.
    text = "".join(c if c == "\n" or unicodedata.category(c) not in ("Cc", "Cs") else " " for c in text)
    lines = (" ".join(line.split()) for line in text.split("\n"))
    text = _HYPHEN_BREAK.sub(_join_hyphen, "\n".join(line for line in lines if line))
    return unicodedata.normalize("NFC", text)


def _join_hyphen(match: re.Match) -> str:
    """con-/crete là một từ bị ngắt; Grad-/CAM, Covid-/19 thì dấu gạch thuộc về từ."""
    following = match[1]
    return following if following.islower() else "-" + following


def extract_pages(data: bytes) -> list[Page]:
    """Trả về mọi trang, kể cả trang lỗi, để số trang luôn khớp với tệp gốc."""
    if b"%PDF-" not in data[:1024]:
        raise ExtractionError("not_a_pdf")
    with PDFIUM_LOCK:
        return _read_pages(data)


def _read_pages(data: bytes) -> list[Page]:
    try:
        document = pypdfium2.PdfDocument(data)
    except pypdfium2.PdfiumError as exc:  # Tệp hỏng hoặc có mật khẩu.
        raise ExtractionError("unreadable_pdf") from exc

    pages = []
    for index in range(len(document)):
        try:
            text = clean_text(document[index].get_textpage().get_text_range())
        except pypdfium2.PdfiumError as exc:  # Một trang hỏng không được làm mất cả tài liệu.
            logger.warning("Trang %d lỗi trích xuất: %s", index + 1, type(exc).__name__)
            pages.append(Page(index + 1, "", PAGE_FAILED))
            continue
        pages.append(Page(index + 1, text, PAGE_OK if has_enough_text(text) else PAGE_OCR_REQUIRED))
    return pages


def has_enough_text(text: str) -> bool:
    return sum(c.isalpha() for c in text) >= MIN_LETTERS
