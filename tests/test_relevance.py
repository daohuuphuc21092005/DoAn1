"""Câu ngoài phạm vi kho phải ra "không có", và không vì thế mà mất câu tra mã hiệu."""

import dataclasses

import pytest

from backend.app import main
from retrieval.corpus import Chunk, Corpus, load_corpus
from retrieval.dense import DenseIndex, build_index, save_dense
from retrieval.relevance import is_table, mentions
from retrieval.service import Retriever
from tests.conftest import FakeEncoder, make_client
from tests.test_dense import FixedEncoder
from tests.test_retrieval import DOCUMENT

TEXTS = {
    "gan": "Phát hiện vết nứt trên mặt đường bằng mạng nơ-ron.",
    "vua": "Khảo sát độ lún nền đường.",
    "ma": "Thiết kế theo TCVN 4054:2005 về đường ô tô.",
}
# Cosine với câu hỏi [1, 0]: 0,8; 0,6; 0,28.
VECTORS = {TEXTS["gan"]: [0.8, 0.6], TEXTS["vua"]: [0.6, 0.8], TEXTS["ma"]: [0.28, 0.96]}


def rank(question: str, floor: float, limit: int = 8) -> list[str]:
    encoder = FixedEncoder(VECTORS, floor)
    chunks = {key: Chunk(key, "doc_1", "ver_1", text, 1) for key, text in TEXTS.items()}
    dense = DenseIndex(build_index(encoder.encode_passages(list(TEXTS.values()))), list(TEXTS), encoder)
    return Retriever(Corpus("c", {"doc_1": DOCUMENT}, chunks), dense).rank(question, chunks.keys(), limit)


def test_passages_below_the_floor_are_dropped():
    assert rank("cách nấu phở bò", 0.5) == ["gan", "vua"]
    assert rank("cách nấu phở bò", 0.7) == ["gan"]
    assert rank("cách nấu phở bò", 0.9) == []


def test_sharing_common_words_does_not_rescue_a_passage():
    # BM25 khớp "đường", "trên", "về" nhưng điểm gần nghĩa không đạt.
    assert rank("cách làm đường phèn trên bếp", 0.9) == []


def test_dropped_passages_do_not_use_up_places():
    assert rank("TCVN 4054", 0.7, limit=2) == ["ma", "gan"]


@pytest.mark.parametrize(
    "question", ["TCVN 4054", "tcvn 4054:2005", "Độ dốc lớn nhất trong TCVN 4054 là mấy?"]
)
def test_a_code_found_word_for_word_is_kept(question):
    assert rank(question, 0.9) == ["ma"]


@pytest.mark.parametrize(
    ("question", "text", "expected"),
    [
        ("CBR", "Chỉ số CBR của đất", True),
        ("Điều 28", "Theo Điều 28 của Quy định", True),
        ("Điều 28", "Theo Điều 2, 8 người", False),
        ("Nền theo ASTM D4694 có đạt không", "Thí nghiệm ASTM D4694-09", True),
        ("Nền theo ASTM D4694 có đạt không", "Thí nghiệm ASTM D1883", False),
        ("Đội nào vô địch World Cup 2022?", "Số liệu năm 2022 của World Bank", False),
        ("Quán phở ngon ở TP HCM", "Khảo sát tại TP HCM", False),
        ("hôm nay ăn gì", "Hôm nay, người dùng ăn gì cũng được", False),
        ("?!", "bất kỳ", False),
    ],
)
def test_mentions(question, text, expected):
    assert mentions(question, text) is expected


@pytest.fixture
def strict(settings, monkeypatch):
    """Máy chủ hybrid với ngưỡng cao: chỉ đoạn chung nhiều từ với câu hỏi mới đạt."""

    class StrictEncoder(FakeEncoder):
        min_similarity = 0.5

    corpus = load_corpus(settings.corpus_dir)
    vectors = StrictEncoder().encode_passages([chunk.text for chunk in corpus.chunks.values()])
    save_dense(settings.corpus_dir, vectors, corpus.version, {})
    monkeypatch.setattr(main, "BgeM3Encoder", StrictEncoder)
    return settings.model_copy(update={"retrieval_mode": "hybrid"})


def test_off_topic_question_is_insufficient(strict):
    body = make_client(strict).post("/api/v1/chat", json={"question": "Cách nấu phở bò tái chín"}).json()
    assert (body["status"], body["evidence"], body["answer"]) == ("INSUFFICIENT", [], None)
    assert "Không tìm thấy nội dung liên quan" in body["notice"]


def test_a_hidden_match_looks_like_an_off_topic_question(strict):
    """Báo "không có" không được tiết lộ rằng có tài liệu mà người hỏi chưa được xem."""
    student = make_client(strict)
    replies = [
        student.post("/api/v1/chat", json={"question": question}).json()
        for question in ("OMEGA", "Cách nấu phở bò tái chín")
    ]
    assert [reply.pop("answer_id") != "" for reply in replies] == [True, True]
    assert replies[0] == replies[1]
    admin = make_client(strict.model_copy(update={"dev_role": "admin"}))
    found = admin.post("/api/v1/chat", json={"question": "OMEGA"}).json()["evidence"]
    assert [item["source_name"] for item in found] == ["Bản chưa rõ quyền"]


def test_languages_without_relevant_passages_give_way():
    """Xen kẽ hai ngôn ngữ không được chen đoạn lạc đề của ngôn ngữ kia vào."""
    documents = {
        name: dataclasses.replace(DOCUMENT, document_id=name, language=name) for name in ("vi", "en")
    }
    texts = {"v": "Độ sâu hằn lún.", "e1": "Crack detection.", "e2": "Crack survey."}
    encoder = FixedEncoder({texts["v"]: [0.3, 0.95], texts["e1"]: [0.9, 0.4], texts["e2"]: [0.8, 0.6]}, 0.5)
    chunks = {key: Chunk(key, "vi" if key == "v" else "en", "ver_1", text, 1) for key, text in texts.items()}
    dense = DenseIndex(build_index(encoder.encode_passages(list(texts.values()))), list(texts), encoder)
    retriever = Retriever(Corpus("c", documents, chunks), dense)
    assert retriever.rank("Phát hiện vết nứt", chunks.keys(), 8) == ["e1", "e2"]


TABLE = "Biên soạn sách chuyên khảo Quyển 500\nBiên soạn giáo trình Tín chỉ 150\nTái bản giáo trình Tín chỉ 5"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (TABLE, True),
        ("Điều 5\nBiên soạn sách theo Quyết định 1200\ndo Trường ban hành.", False),
        ("1.5\n2.7\n3.9", False),  # Chỉ có số thì không biết là số của cái gì.
    ],
)
def test_is_table(text, expected):
    assert is_table(text) is expected


@pytest.mark.parametrize(
    ("question", "table", "expected"),
    [
        ("Viết sách chuyên khảo được mấy giờ?", TABLE, ["gan", "bang"]),
        # Cùng những chữ đó nhưng là văn xuôi thì điểm gần nghĩa đáng tin, nên vẫn bỏ.
        ("Viết sách chuyên khảo được mấy giờ?", TABLE.replace("\n", "; "), ["gan"]),
        # Đoạn khác khớp từ khóa hơn.
        ("Khảo sát vết nứt mặt đường, biên soạn", TABLE, ["gan"]),
    ],
)
def test_the_best_word_match_is_kept_when_it_is_a_table(question, table, expected):
    """Encoder chấm bảng thấp vì các dòng rời nhau, dù bảng có đúng thứ được hỏi."""
    texts = {"gan": TEXTS["gan"], "bang": table}
    encoder = FixedEncoder({texts["gan"]: [0.8, 0.6], table: [0.4, 0.92]}, 0.5)
    chunks = {key: Chunk(key, "doc_1", "ver_1", text, 1) for key, text in texts.items()}
    dense = DenseIndex(build_index(encoder.encode_passages(list(texts.values()))), list(texts), encoder)
    retriever = Retriever(Corpus("c", {"doc_1": DOCUMENT}, chunks), dense)
    assert sorted(retriever.rank(question, chunks.keys(), 8)) == sorted(expected)
    # Không đoạn nào gần nghĩa thì câu hỏi ngoài phạm vi, bảng trùng chữ cũng không cứu được.
    encoder.min_similarity = 0.9
    assert retriever.rank(question, chunks.keys(), 8) == []
