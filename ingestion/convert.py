"""Chuyển tệp Word trong Data/ (chỉ đọc) sang PDF một lần, để mỗi đoạn có số trang cố định mà trích dẫn được.

    python -m ingestion.convert

Dùng bộ chuyển của ONLYOFFICE Desktop Editors cài trên máy, không gửi tài liệu ra ngoài. Bản PDF lưu theo hash
của tệp gốc và không bị ghi đè: số trang trong trích dẫn là số trang của đúng bản này. Lý do và số đo:
doc/adr/0007-chuyen-tep-word-bang-onlyoffice.md.
"""

import argparse
import hashlib
import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from ingestion.build import all_folders, list_candidates
from ingestion.paths import WORD_SUFFIXES, long_path, rendered_file

TIMEOUT = 120  # Giây cho mỗi tệp.
_PDF = 513  # Mã định dạng PDF của x2t.
_TASK = """<?xml version="1.0" encoding="utf-8"?>
<TaskQueueDataConvert xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<m_sFileFrom>{source}</m_sFileFrom><m_sFileTo>{target}</m_sFileTo><m_nFormatTo>{format}</m_nFormatTo>
<m_sAllFontsPath>{fonts}/AllFonts.js</m_sAllFontsPath><m_sFontDir>{fonts}</m_sFontDir>
<m_bDontSaveAdditional>true</m_bDontSaveAdditional></TaskQueueDataConvert>"""


class ConversionError(Exception):
    """Không chuyển được một tệp."""


@dataclass(frozen=True)
class Converter:
    command: Path  # x2t của ONLYOFFICE.
    fonts: Path  # Danh sách phông do ONLYOFFICE tạo ở lần mở đầu tiên.

    def to_pdf(self, data: bytes, suffix: str) -> bytes:
        # Chép sang thư mục tạm tên ngắn: x2t không nhận đường dẫn dài, và không được chạm vào Data/.
        with tempfile.TemporaryDirectory() as folder:
            source, target, task = (Path(folder) / name for name in ("in" + suffix, "out.pdf", "task.xml"))
            source.write_bytes(data)
            paths = {"source": source, "target": target, "fonts": self.fonts}
            task.write_text(
                _TASK.format(format=_PDF, **{key: escape(str(path)) for key, path in paths.items()}),
                encoding="utf-8",
            )
            try:
                done = subprocess.run(
                    [str(self.command), str(task)], capture_output=True, timeout=TIMEOUT, cwd=folder
                )
            except subprocess.TimeoutExpired as exc:
                raise ConversionError(f"quá {TIMEOUT} giây") from exc
            pdf = target.read_bytes() if target.exists() else b""
        if done.returncode or not pdf.startswith(b"%PDF-"):
            raise ConversionError(f"mã lỗi {done.returncode}")
        return pdf


def default_fonts() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", ""), "ONLYOFFICE", "DesktopEditors", "data", "fonts")


def convert_all(data_dir: Path, cache: Path, converter: Converter) -> dict[str, str]:
    """Kết quả theo tệp: converted, kept (đã có bản PDF từ trước), hoặc failed kèm lý do."""
    results = {}
    for key in list_candidates(data_dir, all_folders(data_dir)):
        suffix = Path(key).suffix.lower()
        if suffix not in WORD_SUFFIXES:
            continue
        with open(long_path(data_dir / key), "rb") as file:
            data = file.read()
        target = rendered_file(cache, hashlib.sha256(data).hexdigest())
        if target.exists():
            results[key] = "kept"
            continue
        try:
            pdf = converter.to_pdf(data, suffix)
        except ConversionError as exc:
            results[key] = f"failed: {exc}"
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".tmp")
        temporary.write_bytes(pdf)
        temporary.replace(target)
        results[key] = "converted"
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Chuyển DOC/DOCX trong Data/ (chỉ đọc) sang PDF.")
    parser.add_argument("--data-dir", type=Path, default=Path("Data"))
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/corpus"))
    parser.add_argument("--converter", type=Path, default=os.environ.get("UTT_X2T"))
    parser.add_argument("--fonts", type=Path, default=default_fonts())
    args = parser.parse_args()
    if args.output_dir.resolve().is_relative_to(args.data_dir.resolve()):
        parser.error("Không ghi vào trong Data/")
    if args.converter is None or not args.converter.is_file():
        raise SystemExit("Cần --converter hoặc UTT_X2T: đường dẫn tới x2t của ONLYOFFICE Desktop Editors")
    if not (args.fonts / "AllFonts.js").is_file():
        raise SystemExit(f"Chưa có danh sách phông ở {args.fonts}: mở ONLYOFFICE một lần rồi chạy lại")
    results = convert_all(args.data_dir, args.output_dir / "pages", Converter(args.converter, args.fonts))
    for key, result in results.items():
        print(f"  {result:<12} {key}")
    failed = sum(result.startswith("failed") for result in results.values())
    print(f"{len(results)} tệp Word, {failed} tệp lỗi")


if __name__ == "__main__":
    main()
