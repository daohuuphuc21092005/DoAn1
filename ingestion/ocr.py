"""Nhận dạng chữ ở các trang scan bằng Tesseract, ghi ra tệp để ingestion.build điền vào kho.

    python -m ingestion.ocr            # văn bản quy định: mọi trang scan
    python -m ingestion.ocr --papers   # các thư mục còn lại: chỉ bài báo scan toàn bộ

Chạy ngay trên máy, không gửi tài liệu ra ngoài. Kết quả còn sai dấu và sai số nên mọi trang OCR
đều phải có người duyệt. Cách chọn cấu hình và số đo: doc/adr/0003-ocr-bang-tesseract.md.
"""

import argparse
import hashlib
import json
import logging
import os
import subprocess
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import TypedDict

import numpy as np
import pypdfium2

from ingestion.build import all_folders, list_candidates, load_pages, nfc, ocr_file
from ingestion.extract import PAGE_OCR_REQUIRED, PAGE_OK, PDFIUM_LOCK, ExtractionError, clean_text
from ingestion.paths import long_path
from ingestion.render import render_rgb
from ingestion.tables import Box, find_tables

DPI = 300
LOW_CONFIDENCE = 60  # Từ dưới mức này (thang 100 của Tesseract) thường là chữ viết tay, dấu mộc hoặc nhiễu.
# Trang đứng thường có dưới 10% từ kém tin cậy, trang quét xoay ngang khoảng 80%.
MAX_UNCERTAIN = 0.3
PAGE_TIMEOUT = 180  # Giây.
READING = 4  # Tăng số này khi sửa render_page hoặc read_tsv, để bỏ kết quả cũ.
TABLE_READING = 1  # Tương tự, cho cách đọc bảng theo từng ô.
CELL_PSM = 6  # Mỗi ô là một khối chữ.
CELL_PAD = 20  # Viền trắng quanh ô, vì Tesseract đọc kém chữ sát mép ảnh.
INK, MIN_CELL_INK = 140, 40  # Ô có ít điểm ảnh tối hơn mức này là ô trống hoặc chỉ có vết bẩn.
SAME_LETTERS_LEAD = 15
REGULATIONS = "Quy định & Biểu mẫu"

logger = logging.getLogger(__name__)


class Doubtful(TypedDict):
    """Một từ dưới LOW_CONFIDENCE và chỗ của nó, để người duyệt nhảy tới đúng nơi cần xem."""

    word: str
    start: int  # Vị trí ký tự trong OcrPage.text.
    box: list[float]  # Trái, trên, rộng, cao; tính theo tỷ lệ của ảnh trang đã xoay đứng.


@dataclass(frozen=True)
class OcrPage:
    number: int
    text: str
    words: int
    doubtful: list[Doubtful]  # Theo thứ tự trên trang.
    turns: int = 0  # Số lần xoay 90 độ ngược chiều kim đồng hồ để trang đứng thẳng.

    @property
    def uncertain(self) -> float:
        return len(self.doubtful) / self.words if self.words else 0.0


@dataclass(frozen=True)
class Recipe:
    languages: tuple[str, ...]
    psm: int  # Cách Tesseract chia trang.
    tables: bool = False  # Bảng kẻ đủ đường thì đọc thêm từng ô.


# Văn bản hành chính: một cột chữ, cỡ chữ có thể khác nhau.
LETTER = Recipe(("vie",), 4, tables=True)
PAPER = Recipe(("vie", "eng"), 3)  # Bài báo: tự nhận các cột, tiếng Việt xen tiếng Anh.


@dataclass(frozen=True)
class Tesseract:
    command: str
    tessdata: Path  # Thư mục chứa vie.traineddata và, với bài báo, eng.traineddata.
    recipe: Recipe = LETTER

    def engine(self) -> str:
        """Định danh gồm cả phiên bản dữ liệu ngôn ngữ, vì đổi dữ liệu cũng làm đổi kết quả."""
        shown = subprocess.run([self.command, "--version"], capture_output=True, check=True, timeout=30)
        version = (shown.stdout or shown.stderr).decode().split()[1]
        languages = self.recipe.languages
        files = [(self.tessdata / f"{name}.traineddata").read_bytes() for name in languages]
        models = "-".join(hashlib.sha256(data).hexdigest()[:8] for data in files)
        name = (
            f"tesseract-{version}-{models}-{'+'.join(languages)}-psm{self.recipe.psm}-{DPI}dpi-red-{READING}"
        )
        return f"{name}-cells-{TABLE_READING}" if self.recipe.tables else name

    def read(self, image: bytes, psm: int | None = None) -> str:
        done = subprocess.run(
            [
                *(self.command, "stdin", "stdout", "--tessdata-dir", str(self.tessdata)),
                *("-l", "+".join(self.recipe.languages), "--psm", str(psm or self.recipe.psm)),
                *("--dpi", str(DPI), "-c", "tessedit_create_tsv=1"),
            ],
            input=image,
            capture_output=True,
            check=True,
            timeout=PAGE_TIMEOUT,
            env={**os.environ, "OMP_THREAD_LIMIT": "1"},  # Đã chạy song song theo trang.
        )
        return done.stdout.decode("utf-8")


def render_page(document: pypdfium2.PdfDocument, number: int, turns: int = 0) -> bytes:
    """Ảnh xám PGM lấy từ kênh đỏ: dấu mộc và hình chìm màu đỏ gần như biến mất, chữ đen giữ nguyên."""
    return _pgm(render_rgb(document, number, DPI, turns)[:, :, 0])


def _pgm(gray: np.ndarray) -> bytes:
    height, width = gray.shape
    return b"P5 %d %d 255\n" % (width, height) + gray.tobytes()


@dataclass(frozen=True)
class _Word:
    text: str
    line: tuple[str, ...]  # Khối, đoạn, dòng theo Tesseract.
    box: Box
    confidence: float

    @property
    def center(self) -> tuple[float, float]:
        left, top, right, bottom = self.box
        return (left + right) / 2, (top + bottom) / 2


# Trang là chuỗi các mảnh theo thứ tự đọc: phần đệm (dấu cách, xuống dòng, vạch ô) rồi tới từ, nếu có.
_Piece = tuple[str, _Word | None]


def read_tsv(number: int, tsv: str, turns: int = 0) -> OcrPage:
    """Ghép các từ thành dòng. Từ kém tin cậy vẫn giữ trong chữ và được liệt kê để người duyệt xem kỹ."""
    size, words = _words(tsv)
    return _join(number, _lines(words), size, turns)


def _words(tsv: str) -> tuple[tuple[int, int], list[_Word]]:
    """Cỡ ảnh và các từ trong kết quả của Tesseract."""
    size, words = (1, 1), []
    for row in tsv.splitlines()[1:]:
        # level, page, block, paragraph, line, word, left, top, width, height, conf, text
        cells = row.split("\t", 11)
        if cells[0] == "1":  # Dòng mô tả cả trang.
            size = int(cells[8]), int(cells[9])
        if len(cells) < 12 or cells[0] != "5" or not cells[11].strip():
            continue
        left, top, width, height = (int(cell) for cell in cells[6:10])
        box = (left, top, left + width, top + height)
        words.append(_Word(cells[11], tuple(cells[2:5]), box, float(cells[10])))
    return size, words


def _lines(words: list[_Word]) -> list[_Piece]:
    return [("\n" if i == 0 or word.line != words[i - 1].line else " ", word) for i, word in enumerate(words)]


def _join(number: int, pieces: list[_Piece], size: tuple[int, int], turns: int) -> OcrPage:
    raw, words, doubtful = "", 0, []
    for before, found in pieces:
        raw += before
        if found is None:
            continue
        raw, words = raw + found.text, words + 1
        if found.confidence < LOW_CONFIDENCE:
            left, top, right, bottom = found.box
            word = clean_text(found.text)
            # Làm sạch phần chữ tính đến từ này cho ra vị trí đúng, kể cả sau chỗ nối từ ngắt dòng.
            start = len(clean_text(raw)) - len(word)
            box = [left / size[0], top / size[1], (right - left) / size[0], (bottom - top) / size[1]]
            doubtful.append(Doubtful(word=word, start=start, box=[round(value, 4) for value in box]))
    return OcrPage(number, clean_text(raw), words, doubtful, turns)


def read_with_tables(number: int, tsv: str, gray: np.ndarray, tesseract: Tesseract, turns: int) -> OcrPage:
    """Như read_tsv, nhưng mỗi bảng kẻ đủ đường được ghi từng hàng, các ô cách nhau bằng dấu |."""
    size, words = _words(tsv)
    pieces: list[_Piece] = []
    for table in find_tables(gray):
        (left, top, _, _), (_, _, right, bottom) = table[0][0], table[-1][-1]
        inside = [w for w in words if left <= w.center[0] <= right and top <= w.center[1] <= bottom]
        rest = [w for w in words if w not in inside]
        above = [w for w in rest if w.center[1] < top]
        words = [w for w in rest if w not in above]
        pieces += _lines(above)
        for row in table:
            for i, box in enumerate(row):
                pieces.append((" | " if i else "\n| ", None))
                pieces += _in_cell(_read_cell(gray, box, inside, tesseract))
            pieces.append((" |", None))
    return _join(number, pieces + _lines(words), size, turns)


def _in_cell(words: list[_Word]) -> list[_Piece]:
    """Ô nhiều dòng được viết liền; chữ ngắt ở dấu gạch nối thì không thêm dấu cách."""
    broken = [
        i and word.line != words[i - 1].line and words[i - 1].text[-1] == "-" for i, word in enumerate(words)
    ]
    return [("" if i == 0 or broken[i] else " ", word) for i, word in enumerate(words)]


def _read_cell(gray: np.ndarray, box: Box, page_words: list[_Word], tesseract: Tesseract) -> list[_Word]:
    """Đọc riêng một ô rồi so với lần đọc cả trang, lấy bản đáng tin hơn.

    Đọc riêng thì không mất chữ sát đường kẻ ("75" thành "5"); đọc cả trang thì ô ngắn ít sai dấu hơn.
    """
    left, top, right, bottom = box
    crop = gray[top:bottom, left:right]
    if (crop < INK).sum() < MIN_CELL_INK:
        return []
    padded = np.pad(crop, CELL_PAD, constant_values=255)
    _, found = _words(tesseract.read(_pgm(padded), CELL_PSM))
    x, y = left - CELL_PAD, top - CELL_PAD
    found = [replace(w, box=(w.box[0] + x, w.box[1] + y, w.box[2] + x, w.box[3] + y)) for w in found]
    alone = _without_rules(found)
    together = _without_rules(
        [w for w in page_words if left <= w.center[0] <= right and top <= w.center[1] <= bottom]
    )
    if not alone or not together:
        return alone or together
    ours, theirs = ("".join(w.text for w in words) for words in (alone, together))
    # Chỉ khác dấu câu thì nghiêng về bản đọc riêng: đọc cả trang hay mất dấu chấm của "1.4.2".
    lead = SAME_LETTERS_LEAD if _letters(ours) == _letters(theirs) else 0
    better = _confidence(together) > _confidence(alone) + lead and len(theirs) >= len(ours) - 2
    return together if better else alone


def _without_rules(words: list[_Word]) -> list[_Word]:
    """Bỏ vệt đường kẻ đọc thành "|"; dấu này cũng là dấu ngăn ô."""
    stripped = [replace(word, text=word.text.replace("|", "")) for word in words]
    return [word for word in stripped if word.text.strip()]


def _letters(text: str) -> str:
    return "".join(c for c in text if c.isalnum())


def _confidence(words: list[_Word]) -> float:
    return sum(word.confidence for word in words) / len(words)


def recognize(data: bytes, numbers: Iterable[int], tesseract: Tesseract, workers: int) -> list[OcrPage]:
    """Trang lỗi bị bỏ qua và ghi log; nó vẫn mang trạng thái cần OCR trong kho."""
    with PDFIUM_LOCK:
        document = pypdfium2.PdfDocument(data)

    def read(number: int, turns: int) -> tuple[OcrPage, str]:
        tsv = tesseract.read(render_page(document, number, turns))
        return read_tsv(number, tsv, turns), tsv

    def one(number: int) -> OcrPage | None:
        try:
            page, tsv = read(number, 0)
            if page.uncertain > MAX_UNCERTAIN:  # Có thể trang bị quét xoay.
                turned = [(page, tsv), *(read(number, turns) for turns in (1, 2, 3))]
                page, tsv = min(turned, key=lambda result: result[0].uncertain)
            if page.uncertain > MAX_UNCERTAIN:
                logger.warning("Trang %d không đọc được, bỏ chữ nhận dạng", number)
                return replace(page, text="", turns=0)
            if tesseract.recipe.tables:
                gray = render_rgb(document, number, DPI, page.turns)[:, :, 0]
                return read_with_tables(number, tsv, gray, tesseract, page.turns)
            return page
        except (subprocess.SubprocessError, pypdfium2.PdfiumError) as exc:
            logger.warning("Trang %d lỗi OCR: %s", number, type(exc).__name__)
            return None

    with ThreadPoolExecutor(workers) as pool:
        return [page for page in pool.map(one, numbers) if page]


def ocr_document(
    path: Path, cache: Path, tesseract: Tesseract, engine: str, workers: int, only_scans: bool = False
) -> list[OcrPage]:
    """OCR các trang thiếu chữ của một PDF. Trang đã có kết quả cùng phiên bản thì không làm lại.

    only_scans: bỏ qua tệp có ít nhất một trang chữ, vì trang thiếu chữ ở đó thường là trang hình.
    """
    with open(long_path(path), "rb") as file:
        data = file.read()
    file_hash = hashlib.sha256(data).hexdigest()
    pages = load_pages(data, file_hash, cache)
    if only_scans and any(page.status == PAGE_OK for page in pages):
        return []
    wanted = [page.number for page in pages if page.status == PAGE_OCR_REQUIRED]
    target = ocr_file(cache, file_hash)
    done: dict[int, OcrPage] = {}
    if target.exists():
        saved = json.loads(target.read_text(encoding="utf-8"))
        if saved["engine"] == engine:
            done = {row["number"]: OcrPage(**row) for row in saved["pages"]}
    missing = [number for number in wanted if number not in done]
    if missing:
        done.update({page.number: page for page in recognize(data, missing, tesseract, workers)})
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".tmp")
        payload = {"engine": engine, "pages": [asdict(done[number]) for number in sorted(done)]}
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        temporary.replace(target)
    return [done[number] for number in wanted if number in done]


def main() -> None:
    parser = argparse.ArgumentParser(description="OCR các trang scan trong Data/ (chỉ đọc).")
    parser.add_argument("--data-dir", type=Path, default=Path("Data"))
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/corpus"))
    parser.add_argument("--folder", action="append", help=f"Mặc định: {REGULATIONS}")
    parser.add_argument(
        "--papers",
        action="store_true",
        help=f"Đọc bài báo scan toàn bộ, cần thêm eng.traineddata. Mặc định: mọi thư mục trừ {REGULATIONS}",
    )
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--tesseract", default=os.environ.get("UTT_TESSERACT", "tesseract"))
    parser.add_argument("--tessdata", type=Path, default=os.environ.get("UTT_TESSDATA"))
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers phải từ 1")
    if args.tessdata is None:
        parser.error("Cần --tessdata hoặc UTT_TESSDATA: thư mục chứa vie.traineddata")
    if args.output_dir.resolve().is_relative_to(args.data_dir.resolve()):
        parser.error("Không ghi vào trong Data/")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    tesseract = Tesseract(args.tesseract, args.tessdata, PAPER if args.papers else LETTER)
    try:
        engine = tesseract.engine()
    except (OSError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"Không chạy được Tesseract hoặc thiếu dữ liệu ngôn ngữ: {exc}") from exc

    print(engine)
    folders = (REGULATIONS,)
    if args.papers:
        folders = tuple(name for name in all_folders(args.data_dir) if nfc(name) != REGULATIONS)
    for key in list_candidates(args.data_dir, tuple(args.folder or folders)):
        if not key.lower().endswith(".pdf"):  # Tệp Word luôn có chữ thật.
            continue
        try:
            pages = ocr_document(
                args.data_dir / key,
                args.output_dir / "pages",
                tesseract,
                engine,
                args.workers,
                only_scans=args.papers,
            )
        except (OSError, ExtractionError) as exc:
            print(f"  LỖI {type(exc).__name__}  {key}")
            continue
        if pages:
            words = sum(page.words for page in pages)
            low = sum(len(page.doubtful) for page in pages)
            # Trang có tỷ lệ từ kém tin cậy cao nhất là nơi người duyệt nên xem trước.
            worst = sorted(pages, key=lambda p: -p.uncertain)[:5]
            print(f"  {len(pages)} trang, {words} từ, {low} từ kém tin cậy; xem trước trang", end=" ")
            print(", ".join(str(page.number) for page in worst), f" {key}")


if __name__ == "__main__":
    main()
