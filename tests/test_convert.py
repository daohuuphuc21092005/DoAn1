"""Tệp Word: chuyển sang PDF một lần, trích dẫn và mở nguồn đều theo đúng bản PDF đó."""

import hashlib
import os
import zipfile
from io import BytesIO
from pathlib import Path

import pytest

from ingestion import convert
from ingestion.build import build
from ingestion.convert import ConversionError, Converter
from ingestion.paths import rendered_file
from retrieval.corpus import load_corpus
from tests.conftest import FILLER, FOLDER, make_client
from tests.pdf_factory import make_pdf

WORD = b"\xd0\xcf\x11\xe0 noi dung tep Word"
RENDERED = make_pdf(
    [f"Mẫu 01. Đề cương nghiên cứu khoa học cấp trường.\n{FILLER}", "Ghi chú: tối đa 4 trang."]
)


class FakeConverter:
    def __init__(self, error: Exception | None = None):
        self.calls, self.error = [], error

    def to_pdf(self, data: bytes, suffix: str) -> bytes:
        self.calls.append((data, suffix))
        if self.error:
            raise self.error
        return RENDERED


@pytest.fixture
def word_dir(tmp_path) -> Path:
    folder = tmp_path / "word" / "Data" / FOLDER  # Fixture settings đã dùng tmp_path/Data.
    folder.mkdir(parents=True)
    (folder / "Mẫu 01.doc").write_bytes(WORD)
    (folder / "Bảng.xlsx").write_bytes(b"PK")
    return tmp_path / "word" / "Data"


def run(word_dir: Path, tokenizer: Path) -> tuple[Path, dict]:
    corpus_dir = word_dir.parent / "corpus-word"
    report = build(word_dir, corpus_dir, (FOLDER,), limit=20, workers=1, tokenizer=tokenizer)
    return corpus_dir, {item["storage_key"].split("/")[1]: item for item in report["files"]}


def test_word_file_is_converted_once_and_cited_by_the_pages_of_that_pdf(word_dir, tokenizer, settings):
    cache = word_dir.parent / "corpus-word" / "pages"
    converter = FakeConverter()
    assert convert.convert_all(word_dir, cache, converter) == {f"{FOLDER}/Mẫu 01.doc": "converted"}
    assert convert.convert_all(word_dir, cache, converter) == {f"{FOLDER}/Mẫu 01.doc": "kept"}
    assert converter.calls == [(WORD, ".doc")]

    corpus_dir, files = run(word_dir, tokenizer)
    assert files["Mẫu 01.doc"]["status"] == "indexed"
    [document] = load_corpus(corpus_dir).documents.values()
    assert document.file_hash == hashlib.sha256(WORD).hexdigest()
    # Trang ít chữ của tệp Word không phải bản scan, nên vẫn tìm được và không cần OCR.
    assert (document.page_count, document.pages_without_text) == (2, [])

    admin = make_client(
        settings.model_copy(update={"data_dir": word_dir, "corpus_dir": corpus_dir, "dev_role": "admin"})
    )
    [found, *_] = admin.post("/api/v1/chat", json={"question": "đề cương cấp trường"}).json()["evidence"]
    assert found["page"] == 1
    opened = admin.get(f"/api/v1/documents/{document.document_id}/evidence")
    assert (opened.status_code, opened.content) == (200, RENDERED)


def test_word_file_without_a_pdf_and_unknown_formats_are_reported(word_dir, tokenizer):
    (word_dir / FOLDER / "Có chữ.pdf").write_bytes(make_pdf([FILLER]))
    _, files = run(word_dir, tokenizer)
    assert (files["Mẫu 01.doc"]["status"], files["Bảng.xlsx"]["status"]) == ("FILE_UNSUPPORTED",) * 2
    assert "ingestion.convert" in files["Mẫu 01.doc"]["reason"]


@pytest.mark.parametrize("changed", ["source", "rendered"])
def test_changed_word_file_or_pdf_is_not_opened(word_dir, tokenizer, settings, changed):
    """Số trang trong trích dẫn chỉ đúng với cặp tệp đã lập chỉ mục."""
    corpus_dir = word_dir.parent / "corpus-word"
    convert.convert_all(word_dir, corpus_dir / "pages", FakeConverter())
    run(word_dir, tokenizer)
    [document] = load_corpus(corpus_dir).documents.values()
    source, rendered = (
        word_dir / document.storage_key,
        rendered_file(corpus_dir / "pages", document.file_hash),
    )
    (source if changed == "source" else rendered).write_bytes(b"ban khac")
    admin = make_client(
        settings.model_copy(update={"data_dir": word_dir, "corpus_dir": corpus_dir, "dev_role": "admin"})
    )
    assert admin.get(f"/api/v1/documents/{document.document_id}/evidence").status_code == 503


def test_failed_conversion_is_reported_and_leaves_nothing_behind(word_dir):
    cache = word_dir.parent / "pages"
    result = convert.convert_all(word_dir, cache, FakeConverter(ConversionError("mã lỗi 80")))
    assert result == {f"{FOLDER}/Mẫu 01.doc": "failed: mã lỗi 80"}
    assert not list(cache.rglob("*.pdf"))


def test_command_stops_clearly_without_the_converter(word_dir, tmp_path, monkeypatch):
    monkeypatch.setattr(
        "sys.argv", ["convert", "--data-dir", str(word_dir), "--output-dir", str(tmp_path / "out")]
    )
    monkeypatch.delenv("UTT_X2T", raising=False)
    with pytest.raises(SystemExit, match="ONLYOFFICE"):
        convert.main()


@pytest.mark.skipif(not os.environ.get("UTT_X2T"), reason="Cần ONLYOFFICE: đặt UTT_X2T")
def test_real_converter_keeps_the_words():
    from ingestion.extract import extract_pages

    sentence = "Hồ sơ đăng ký đề tài gồm thuyết minh và phiếu đề xuất, nộp trước ngày 15 tháng 9 năm 2026."
    pdf = Converter(Path(os.environ["UTT_X2T"]), convert.default_fonts()).to_pdf(_docx(sentence), ".docx")
    [page] = extract_pages(pdf)
    assert " ".join(page.text.split()) == sentence


def _docx(sentence: str) -> bytes:
    """Tệp DOCX tối thiểu: một đoạn văn."""
    package = "http://schemas.openxmlformats.org/package/2006"
    office = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
    main = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
    parts = {
        "[Content_Types].xml": f'<Types xmlns="{package}/content-types"><Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        f'<Override PartName="/word/document.xml" ContentType="{main}"/></Types>',
        "_rels/.rels": f'<Relationships xmlns="{package}/relationships"><Relationship Id="rId1" '
        f'Type="{office}" Target="word/document.xml"/></Relationships>',
        "word/document.xml": '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body><w:p><w:r><w:t>{sentence}</w:t></w:r></w:p></w:body></w:document>",
    }
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in parts.items():
            archive.writestr(name, '<?xml version="1.0" encoding="UTF-8"?>' + content)
    return buffer.getvalue()
