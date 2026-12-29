"""OCR: ghép chữ, lưu đệm, và đường đi của chữ OCR tới câu trả lời.

Test dùng Tesseract thật chỉ chạy khi đặt UTT_TESSERACT và UTT_TESSDATA. Độ chính xác trên bản scan
thật được đo riêng, xem doc/adr/0003.
"""

import dataclasses
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import pypdfium2
import pytest

from ingestion import ocr
from ingestion.build import add_ocr_text, load_pages
from ingestion.ocr import LETTER, PAPER, OcrPage, Tesseract, ocr_document, read_tsv, recognize, render_page
from ingestion.review import ReviewStore
from retrieval.access import POLICY_INTERNAL, STATUS_APPROVED
from retrieval.corpus import load_corpus, save_corpus
from tests.conftest import FOLDER, SCANNED, make_client
from tests.pdf_factory import make_pdf

HEADER = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"


def word(line: int, number: int, confidence: float, text: str) -> str:
    return f"5\t1\t1\t1\t{line}\t{number}\t0\t0\t10\t10\t{confidence}\t{text}"


def test_read_tsv_joins_lines_and_counts_uncertain_words():
    rows = [
        HEADER,
        "4\t1\t1\t1\t1\t0\t0\t0\t10\t10\t-1\t",
        word(1, 1, 96.1, "Nghị"),
        word(1, 2, 91, "định"),
        word(1, 3, 90, "262/2025/NĐ-"),
        word(2, 1, 95, "CP"),
        word(2, 2, 31.5, '"về'),
        word(2, 3, 95, " "),
    ]
    page = read_tsv(7, "\r\n".join(rows))
    assert (page.number, page.text, page.words) == (7, 'Nghị định 262/2025/NĐ-CP "về', 5)
    assert [found["word"] for found in page.doubtful] == ['"về']


def test_doubtful_words_point_to_their_place_in_the_text_and_on_the_page():
    rows = [
        HEADER,
        "1\t1\t0\t0\t0\t0\t0\t0\t2000\t1000\t-1\t",
        word(1, 1, 95, "mức"),
        word(1, 2, 95, "5"),
        word(1, 3, 95, "nghiên-"),
        word(2, 1, 95, "cứu"),
        "5\t1\t1\t1\t2\t2\t500\t250\t100\t50\t20\t5",
        word(3, 1, 10, "ký"),
    ]
    page = read_tsv(1, "\n".join(rows))
    assert page.text == "mức 5 nghiêncứu 5\nký"
    five, sign = page.doubtful
    # Số 5 thứ hai, không phải số 5 đứng trước nó.
    assert five == {"word": "5", "start": page.text.rindex("5"), "box": [0.25, 0.25, 0.05, 0.05]}
    assert page.text[sign["start"] :] == "ký"


def test_read_tsv_of_a_blank_page():
    assert read_tsv(1, HEADER + "\n") == OcrPage(1, "", 0, [])
    assert read_tsv(1, "") == OcrPage(1, "", 0, [])


def test_render_page_drops_red_ink_and_keeps_black_ink():
    # Hai ô vuông cùng cỡ ở trang trống: bên trái màu đỏ (dấu mộc), bên phải màu đen (chữ).
    squares = b"1 0 0 rg 0 0 400 842 re f 0 0 0 rg 442 0 400 842 re f"
    blank = b"<< /Length 0 >>\nstream\n\nendstream"
    data = make_pdf([""]).replace(blank, b"<< /Length %d >>\nstream\n%s\nendstream" % (len(squares), squares))
    image = render_page(pypdfium2.PdfDocument(data), 1)
    header, pixels = image.split(b"\n", 1)
    width, height = (int(value) for value in header.split()[1:3])
    assert len(pixels) == width * height
    middle = pixels[width * (height // 2) :][:width]
    assert (middle[width // 4], middle[width // 2], middle[3 * width // 4]) == (255, 255, 0)


class FakeTesseract:
    """Chỉ thay chương trình ngoài; đếm số lần gọi và báo lỗi ở những lần được chỉ định."""

    recipe = LETTER

    def __init__(self, *failures: int):
        self.calls = 0
        self.failures = failures

    def read(self, image: bytes) -> str:
        self.calls += 1
        if self.calls in self.failures:
            raise subprocess.TimeoutExpired("tesseract", 1)
        return "\n".join([HEADER, *(word(1, i, 90, text) for i, text in enumerate(SCANNED.split()))])


def test_ocr_document_only_reads_pages_without_text_and_retries_failed_ones(tmp_path):
    path = tmp_path / "a.pdf"
    path.write_bytes(make_pdf(["", f"Trang này có lớp chữ thật. {SCANNED}", ""]))

    first = FakeTesseract(2)
    assert [p.number for p in ocr_document(path, tmp_path / "cache", first, "v1", workers=1)] == [1]
    assert first.calls == 2

    second = FakeTesseract()
    assert [p.number for p in ocr_document(path, tmp_path / "cache", second, "v1", workers=1)] == [1, 3]
    assert second.calls == 1  # Trang 1 đã có, chỉ làm lại trang 3.

    changed = FakeTesseract()
    ocr_document(path, tmp_path / "cache", changed, "v2", workers=1)
    assert changed.calls == 2


def test_papers_are_only_read_when_the_whole_file_is_a_scan(tmp_path):
    """Trang không chữ nằm giữa một bài báo là trang hình; đọc nó chỉ thêm chữ vụn và việc cho người duyệt."""
    figure, scan = tmp_path / "hinh.pdf", tmp_path / "scan.pdf"
    figure.write_bytes(make_pdf(["", f"Trang này có lớp chữ thật. {SCANNED}"]))
    scan.write_bytes(make_pdf(["", ""]))
    cache = tmp_path / "cache"
    tesseract = FakeTesseract()
    assert ocr_document(figure, cache, tesseract, "v1", workers=1, only_scans=True) == []
    assert tesseract.calls == 0
    assert [p.number for p in ocr_document(scan, cache, tesseract, "v1", workers=1, only_scans=True)] == [
        1,
        2,
    ]


def test_engine_names_every_language_file_and_only_letters_read_cells(tmp_path, monkeypatch):
    """Tên đổi thì mọi trang bị đọc lại, và người duyệt phải soát lại từ đầu."""
    for name, data in (("vie", b"x"), ("eng", b"y")):
        (tmp_path / f"{name}.traineddata").write_bytes(data)
    shown = subprocess.CompletedProcess([], 0, stdout=b"tesseract 5.5.6")
    monkeypatch.setattr(ocr.subprocess, "run", lambda *args, **kwargs: shown)
    vie, eng = (hashlib.sha256(data).hexdigest()[:8] for data in (b"x", b"y"))
    assert Tesseract("t", tmp_path, LETTER).engine() == f"tesseract-5.5.6-{vie}-vie-psm4-300dpi-red-4-cells-1"
    assert (
        Tesseract("t", tmp_path, PAPER).engine() == f"tesseract-5.5.6-{vie}-{eng}-vie+eng-psm3-300dpi-red-4"
    )


class SidewaysTesseract:
    """Chỉ đọc được khi ảnh đã xoay thành khổ ngang có góc đen ở trên bên trái; còn lại ra chữ rác."""

    recipe = LETTER

    def __init__(self, readable: bool = True):
        self.readable = readable

    def read(self, image: bytes) -> str:
        header, pixels = image.split(b"\n", 1)
        width, height = (int(value) for value in header.split()[1:3])
        upright = self.readable and width > height and pixels[0] == 0
        confidence = 95 if upright else 12
        text = SCANNED if upright else "Ưu [E TH uyo #J"
        return "\n".join([HEADER, *(word(1, i, confidence, t) for i, t in enumerate(text.split()))])


def sideways_page() -> bytes:
    """Trang dọc có ô đen ở góc dưới bên trái: xoay phải 90 độ thì ô đen lên góc trên bên trái."""
    square, blank = b"0 0 0 rg 0 0 60 60 re f", b"<< /Length 0 >>\nstream\n\nendstream"
    data = make_pdf([""]).replace(b"[0 0 842 842]", b"[0 0 595 842]")
    return data.replace(blank, b"<< /Length %d >>\nstream\n%s\nendstream" % (len(square), square))


def test_sideways_pages_are_turned_until_readable():
    [page] = recognize(sideways_page(), [1], SidewaysTesseract(), workers=1)
    assert (page.text, page.doubtful, page.turns) == (SCANNED, [], 3)


def test_garbage_is_not_kept_when_no_direction_is_readable():
    [page] = recognize(sideways_page(), [1], SidewaysTesseract(readable=False), workers=1)
    assert (page.text, page.uncertain, page.turns) == ("", 1, 0)


def test_build_marks_ocr_pages_and_keeps_them_unapproved(built, with_ocr):
    _, output, report = with_ocr
    status = {item["storage_key"]: item for item in report["files"]}
    assert status[f"{FOLDER}/Scan.pdf"] == {
        "storage_key": f"{FOLDER}/Scan.pdf",
        "status": "indexed",
        "reason": "0/2 trang có lớp chữ, 1 trang OCR",
    }
    corpus = load_corpus(output)
    assert corpus.version != load_corpus(built[1]).version
    scan = next(d for d in corpus.documents.values() if d.title == "Scan")
    assert (scan.ocr_pages, scan.pages_without_text, scan.ocr_engine) == ([1], [2], "tesseract-thu")
    assert (scan.access_policy, scan.verification_status) == ("unverified", "pending")
    assert {(d.ocr_pages == [], d.ocr_engine) for d in corpus.documents.values() if d != scan} == {
        (True, None)
    }


def test_ocr_text_never_replaces_a_real_text_layer(tmp_path):
    pages = load_pages(make_pdf([f"Lớp chữ thật của trang. {SCANNED}"]), "hash", tmp_path)
    saved = tmp_path / "ocr.json"
    saved.write_text(json.dumps({"engine": "v", "pages": [{"number": 1, "text": SCANNED}]}), encoding="utf-8")
    assert add_ocr_text(pages, saved)[0] == pages


def test_answers_say_when_the_text_came_from_ocr(with_ocr, settings):
    changed = settings.model_copy(update={"corpus_dir": with_ocr[1], "dev_role": "admin"})
    evidence = (
        make_client(changed).post("/api/v1/chat", json={"question": "mức chi KAPPA"}).json()["evidence"]
    )
    assert (evidence[0]["source_name"], evidence[0]["page"]) == ("Scan", 1)
    assert evidence[0]["extraction_method"] == "ocr"
    assert {e["extraction_method"] for e in evidence if e["source_name"] != "Scan"} <= {"text_layer"}


def test_unapproved_ocr_text_is_hidden_from_students(with_ocr, settings):
    student = make_client(settings.model_copy(update={"corpus_dir": with_ocr[1]}))
    assert student.post("/api/v1/chat", json={"question": "KAPPA"}).json()["evidence"] == []

    corpus = load_corpus(with_ocr[1])
    approved = [
        dataclasses.replace(d, access_policy=POLICY_INTERNAL, verification_status=STATUS_APPROVED)
        for d in corpus.documents.values()
    ]
    save_corpus(with_ocr[1], approved, corpus.chunks.values(), extraction_version="t", chunking_config="t")
    [scan] = [d for d in approved if d.ocr_pages]
    ReviewStore(settings.reviews_dir).set_approved(scan.file_hash, "dev")
    student = make_client(settings.model_copy(update={"corpus_dir": with_ocr[1]}))
    [found] = student.post("/api/v1/chat", json={"question": "KAPPA"}).json()["evidence"]
    assert (found["extraction_method"], found["verification_status"]) == ("ocr", "approved")


def test_command_stops_clearly_when_tesseract_is_missing(tmp_path, monkeypatch):
    (tmp_path / "vie.traineddata").write_bytes(b"x")
    arguments = ["ocr", "--data-dir", str(tmp_path / "Data"), "--output-dir", str(tmp_path / "out")]
    monkeypatch.setattr("sys.argv", [*arguments, "--tesseract", "khong-co", "--tessdata", str(tmp_path)])
    with pytest.raises(SystemExit, match="Tesseract"):
        ocr.main()


@pytest.mark.skipif(
    not (os.environ.get("UTT_TESSERACT") and os.environ.get("UTT_TESSDATA")),
    reason="Cần Tesseract: đặt UTT_TESSERACT và UTT_TESSDATA",
)
def test_real_tesseract_reads_a_rendered_page():
    # Phông của PDF tự tạo không vẽ được chữ có dấu, nên chỉ thử chữ không dấu.
    # Phông đó cũng làm chữ chạm nhau, nên so các con số chứ không so khoảng trắng.
    line = "Quyet dinh 1835 ban hanh ngay 27 thang 4 nam 2022"
    tesseract = Tesseract(os.environ["UTT_TESSERACT"], Path(os.environ["UTT_TESSDATA"]))
    assert tesseract.engine().startswith("tesseract-")
    page = read_tsv(1, tesseract.read(render_page(pypdfium2.PdfDocument(make_pdf([line])), 1)))
    assert re.findall(r"\d+", page.text) == ["1835", "27", "4", "2022"]
