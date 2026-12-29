import dataclasses
import math
import unicodedata

import numpy as np
import pytest

from retrieval.access import User, can_view
from retrieval.bm25 import BM25Index, tokenize
from retrieval.corpus import Chunk, Corpus, Document
from retrieval.service import Retriever

DOCUMENT = Document(
    document_id="doc_1",
    version_id="ver_1",
    title="T",
    storage_key="a/T.pdf",
    file_hash="0",
    domain="a",
    language="vi",
    page_count=1,
    pages_without_text=[],
    access_policy="internal",
    verification_status="approved",
)


def test_bm25_matches_hand_calculation():
    # N=2, "c" có trong 1 đoạn: idf = ln(1 + 1.5/1.5) = ln 2 = 0.693147
    # tf=2, dài 3, trung bình 2.5: mẫu = 2 + 1.5 * (0.25 + 0.75 * 3/2.5) = 3.725
    # điểm = 0.693147 * 2 * 2.5 / 3.725 = 0.930399
    index = BM25Index({"x": "a b", "y": "a c c"})
    assert index.search("c", {"x", "y"}, 10) == [("y", pytest.approx(0.930399, abs=1e-6))]


def test_bm25_only_scores_allowed_keys():
    index = BM25Index({"cam": "bê tông bê tông bê tông", "duoc": "bê tông và nhiều chữ khác nữa"})
    # Đoạn bị cấm khớp hơn, nhưng không được chiếm vị trí duy nhất.
    assert [key for key, _ in index.search("bê tông", {"duoc"}, 1)] == ["duoc"]
    assert index.search("bê tông", set(), 10) == []


def test_bm25_ranks_like_the_plain_formula():
    """Đối chiếu bản dùng mảng với công thức viết thẳng, gồm cả đoạn bằng điểm và phạm vi được xem."""
    random = np.random.default_rng(0)
    words = ["bê", "tông", "cốt", "sợi", "đường", "của", "và", "2024"]
    texts = {f"c{n:02d}": " ".join(random.choice(words, random.integers(1, 9))) for n in range(60)}
    allowed = {key for key in texts if key != "c07" and not key.endswith("3")}
    average = sum(len(text.split()) for text in texts.values()) / len(texts)

    def score(text: str, term: str) -> float:
        tokens = text.split()
        holders = sum(term in other.split() for other in texts.values())
        norm = 1.5 * (0.25 + 0.75 * len(tokens) / average)
        weight = math.log(1 + (len(texts) - holders + 0.5) / (holders + 0.5))
        return weight * tokens.count(term) * 2.5 / (tokens.count(term) + norm)

    question = ["bê", "tông", "của", "đường"]
    expected = {key: sum(score(texts[key], term) for term in question) for key in allowed}
    ranked = sorted((-round(value, 9), key) for key, value in expected.items() if value)
    found = BM25Index(texts).search("Bê tông của đường?", allowed, 25)
    assert [(-round(value, 9), key) for key, value in found] == ranked[:25]


def test_bm25_without_matches_or_texts():
    assert BM25Index({"x": "a"}).search("không có", {"x"}, 5) == []
    assert BM25Index({"x": "a"}).search("?!", {"x"}, 5) == []
    assert BM25Index({}).search("a", set(), 5) == []


def test_tokenize_treats_composed_and_decomposed_vietnamese_alike():
    text = "Nghiệm thu ĐỀ TÀI"
    assert tokenize(unicodedata.normalize("NFD", text)) == ["nghiệm", "thu", "đề", "tài"]


@pytest.mark.parametrize("role", ["student", "lecturer"])
@pytest.mark.parametrize(
    ("policy", "status", "expected"),
    [
        ("internal", "approved", True),
        ("internal", "pending", False),
        ("unverified", "approved", False),
        ("unverified", "pending", False),
        ("gia-tri-la", "approved", False),
    ],
)
def test_non_admin_needs_both_rights_and_review(role, policy, status, expected):
    document = dataclasses.replace(DOCUMENT, access_policy=policy, verification_status=status)
    assert can_view(User("u", role), document) is expected


def test_admin_sees_documents_waiting_for_review():
    document = dataclasses.replace(DOCUMENT, access_policy="unverified", verification_status="pending")
    assert can_view(User("u", "admin"), document)


def test_first_passage_of_a_page_comes_with_the_end_of_the_page_before():
    """Bảng sang trang thì tên mục nằm ở trang trước; không lấy từ tài liệu khác hay qua một trang trống."""
    places = [
        ("doc_1", 1, 1),
        ("doc_1", 1, 2),
        ("doc_1", 2, 1),
        ("doc_1", 2, 2),
        ("doc_1", 4, 1),
        ("doc_2", 5, 1),
    ]
    chunks = {
        f"{document}-p{page}-{n}": Chunk(
            f"{document}-p{page}-{n}", document, "ver", f"mục {document} {page} {n}", page
        )
        for document, page, n in places
    }
    documents = {key: dataclasses.replace(DOCUMENT, document_id=key) for key in ("doc_1", "doc_2")}
    found = Retriever(Corpus("v", documents, chunks)).search("mục", User("u", "student"), 10)
    assert {hit.chunk.chunk_id: hit.before for hit in found if hit.before} == {"doc_1-p2-1": "mục doc_1 1 2"}
    assert len(found) == len(places)
