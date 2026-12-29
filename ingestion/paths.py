"""Đường dẫn dài trên Windows, và chỗ lưu bản PDF của tệp Word."""

import os
from pathlib import Path

WORD_SUFFIXES = (".doc", ".docx")


def long_path(path: Path | str) -> str:
    """Thêm tiền tố để Windows mở được đường dẫn từ 260 ký tự."""
    absolute = os.path.abspath(path)
    if os.name == "nt" and not absolute.startswith("\\\\"):
        return "\\\\?\\" + absolute
    return absolute


def rendered_file(cache_dir: Path, file_hash: str) -> Path:
    """Bản PDF do ingestion.convert tạo từ một tệp Word, theo hash của tệp Word."""
    return cache_dir / "rendered" / f"{file_hash}.pdf"
