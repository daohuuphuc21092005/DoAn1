import hashlib
import json
import os
import unicodedata

import pytest

from ingestion import build as build_module
from ingestion.build import build, load_pages, process_file
from ingestion.chunk import TokenCounter, split_page
from ingestion.extract import ExtractionError, clean_text, extract_pages
from ingestion.paths import long_path
from retrieval.corpus import CorpusNotReady, load_corpus
from retrieval.language import guess_language
from tests.conftest import FILLER, FOLDER
from tests.pdf_factory import make_pdf


def test_extract_keeps_physical_page_numbers_around_a_blank_page():
    pages = extract_pages(make_pdf([f"Trang đầu. {FILLER}", "", f"Trang ba. {FILLER}"]))
    assert [(p.number, p.status) for p in pages] == [(1, "ok"), (2, "ocr_required"), (3, "ok")]
    assert "Trang ba." in pages[2].text


@pytest.mark.parametrize("data", [b"", b"khong phai pdf", b"%PDF-1.4\nbi cat ngang"])
def test_extract_rejects_broken_files(data):
    with pytest.raises(ExtractionError):
        extract_pages(data)


def test_clean_text_normalizes_and_joins_hyphenated_words():
    decomposed = unicodedata.normalize("NFD", "nghiên cứu")
    assert clean_text(f"{decomposed}  \x00khoa\r\n\r\ncon-\ncrete \ud800 ﬁ") == "nghiên cứu khoa\nconcrete fi"


@pytest.mark.parametrize("break_", ["-\n", "-\r\n", "\ufffe", "\ufffe\r\n"])
def test_clean_text_keeps_hyphens_that_belong_to_the_word(break_):
    assert clean_text(f"con{break_}crete") == "concrete"
    assert clean_text(f"Grad{break_}CAM và Covid{break_}19") == "Grad-CAM và Covid-19"


def test_vietnamese_words_stay_whole_when_the_font_changes_inside_a_word():
    """Kiểu đặt chữ của các PDF từng bị đọc thành "nhu c ầu".

    PDF tự tạo này không tái hiện được lỗi của pypdf; số đo trên tệp thật nằm ở doc/adr/0001.
    """
    line = "nhu cầu du lịch trong bài viết này được hiểu theo cách tiếp cận thứ hai"
    [page] = extract_pages(make_pdf([line]))
    assert page.text == line


def one_token_each(words):
    return [1] * len(words)


def test_split_page_overlaps_and_covers_every_word():
    words = [f"w{i}" for i in range(25)]
    chunks = split_page(" ".join(words), one_token_each, size=10, overlap=3)
    assert [c.split()[0] for c in chunks] == ["w0", "w7", "w14", "w21"][: len(chunks)]
    assert all(len(c.split()) <= 10 for c in chunks)
    assert {w for c in chunks for w in c.split()} == set(words)
    assert chunks[-1].split()[-1] == "w24"


def test_split_page_edge_cases():
    assert split_page("", one_token_each) == []
    assert split_page("một hai", one_token_each, size=10, overlap=3) == ["một hai"]
    with pytest.raises(ValueError):
        split_page("một", one_token_each, size=5, overlap=5)


def test_split_page_keeps_token_heavy_text_within_the_encoder_limit():
    """Bảng số từng tạo ra đoạn dài hơn 512 token và bị encoder cắt cụt."""
    words = [f"{i:04d}" for i in range(60)]
    chunks = split_page(" ".join(words), lambda w: [4] * len(w), size=50, overlap=10, max_tokens=40)
    assert max(len(c.split()) for c in chunks) == 10
    assert list(dict.fromkeys(w for c in chunks for w in c.split())) == words
    # Đoạn bị thu còn 1/5 thì phần chồng cũng còn 1/5.
    assert chunks[1].split()[0] == words[8]


def test_split_page_still_advances_when_one_word_exceeds_the_limit():
    assert split_page("a dài b", lambda w: [900 if x == "dài" else 1 for x in w]) == ["a", "dài", "b"]


def test_token_counter_counts_repeated_and_new_words(tokenizer):
    count = TokenCounter(str(tokenizer))
    assert count(["ab", "abc", "ab"]) == [2, 3, 2]
    assert count(["abc", "a"]) == [3, 1]
    assert count([]) == []


def test_build_reports_every_file(built):
    _, corpus_dir, report = built
    status = {item["storage_key"].split("/")[1]: item["status"] for item in report["files"]}
    assert len(status) == 8
    assert status["Scan.pdf"] == "OCR_REVIEW_REQUIRED"
    assert status["Hỏng.pdf"] == "EXTRACTION_FAILED"
    # Hai tệp giống hệt nhau: đúng một tệp được lập chỉ mục, tệp kia ghi là trùng.
    assert sorted([status["Trùng 1.pdf"], status["Trùng 2.pdf"]]) == ["duplicate", "indexed"]
    assert report["documents"] == 5
    assert json.loads((corpus_dir / "report.json").read_text(encoding="utf-8")) == report


def test_built_documents_are_never_public_by_default(built):
    documents = load_corpus(built[1]).documents.values()
    assert {(d.access_policy, d.verification_status) for d in documents} == {("unverified", "pending")}
    assert {(d.authors, d.year) for d in documents} == {(None, None)}


def test_every_chunk_is_traceable(built):
    corpus = load_corpus(built[1])
    assert corpus.chunks
    for chunk in corpus.chunks.values():
        document = corpus.documents[chunk.document_id]
        assert chunk.version_id == document.version_id
        assert 1 <= chunk.page <= document.page_count
        assert chunk.page not in document.pages_without_text


def test_build_is_repeatable_and_leaves_sources_untouched(built, tmp_path, tokenizer):
    data_dir, corpus_dir, report = built

    def snapshot():
        return {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in data_dir.rglob("*") if p.is_file()}

    before = snapshot()
    again = build(data_dir, tmp_path / "corpus", (FOLDER,), limit=20, workers=1, tokenizer=tokenizer)
    assert again == report
    assert snapshot() == before


def test_build_all_takes_every_file_of_every_folder(tmp_path, tokenizer, monkeypatch, caplog):
    data_dir = tmp_path / "Data"
    paths = ("Lĩnh vực mới/Bài 1.pdf", "Lĩnh vực mới/Nhóm con/Bài 2.pdf", f"{FOLDER}/Quy định.pdf", "Lạc.pdf")
    for path in paths:
        (data_dir / path).parent.mkdir(parents=True, exist_ok=True)
        (data_dir / path).write_bytes(make_pdf([f"Nội dung riêng của {path}. {FILLER}"]))
    monkeypatch.setattr(build_module, "tokenizer_file", lambda: tokenizer)
    options = [
        "--data-dir",
        data_dir,
        "--output-dir",
        tmp_path / "corpus",
        "--reviews-dir",
        tmp_path / "reviews",
    ]
    monkeypatch.setattr("sys.argv", ["build", *map(str, options), "--all", "--limit", "1", "--workers", "1"])
    build_module.main()
    report = json.loads((tmp_path / "corpus" / "report.json").read_text(encoding="utf-8"))
    assert {item["storage_key"]: item["status"] for item in report["files"]} == dict.fromkeys(
        paths[:3], "indexed"
    )
    # Tệp nằm ngoài các thư mục lĩnh vực không được bỏ qua im lặng.
    assert "Lạc.pdf" in caplog.text


def test_extracted_pages_are_reused_until_the_file_changes(tmp_path, monkeypatch):
    data = make_pdf([f"Trang một. {FILLER}", ""])
    first = load_pages(data, "hash-a", tmp_path)
    calls = []
    monkeypatch.setattr(build_module, "extract_pages", lambda data: calls.append(data) or [])
    assert load_pages(data, "hash-a", tmp_path) == first
    assert calls == []
    assert load_pages(data, "hash-b", tmp_path) == []
    assert len(calls) == 1


def test_load_corpus_rejects_missing_or_mixed_files(built, tmp_path):
    with pytest.raises(CorpusNotReady):
        load_corpus(tmp_path / "khong-co")
    for name in ("documents.jsonl", "chunks.jsonl", "manifest.json"):
        (tmp_path / name).write_bytes((built[1] / name).read_bytes())
    load_corpus(tmp_path)
    with (tmp_path / "chunks.jsonl").open("ab") as file:
        file.write(b"\n")
    with pytest.raises(CorpusNotReady):
        load_corpus(tmp_path)


@pytest.mark.skipif(os.name != "nt", reason="Giới hạn 260 ký tự chỉ có trên Windows")
def test_process_file_opens_paths_over_260_characters(tmp_path, tokenizer):
    name = "a" * 200 + ".pdf"
    folder = tmp_path / ("b" * 100)
    os.makedirs(long_path(folder))
    with open(long_path(folder / name), "wb") as file:
        file.write(make_pdf([FILLER]))
    assert len(str(folder / name)) > 260
    result = process_file(str(tmp_path), f"{folder.name}/{name}", str(tmp_path / "cache"), str(tokenizer))
    assert (result.status, len(result.chunks)) == ("indexed", 1)


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("Nghiên cứu ảnh hưởng của độ ẩm đến nền đường", "vi"),
        (unicodedata.normalize("NFD", "Nghiên cứu ảnh hưởng của độ ẩm"), "vi"),
        ("Geopolymer là gì?", "vi"),
        ("Ứng dụng LSTM, CNN và Random Forest trong dự báo traffic flow", "vi"),
        ("Effects of moisture on the subgrade, by Nguyễn", "en"),
        ("Papers by Nguyễn Văn A on asphalt", "en"),
        ("QCVN 41:2019/BGTVT", "en"),
        ("", "en"),
    ],
)
def test_guess_language(text, language):
    assert guess_language(text) == language
