"""Tìm theo nghĩa và gộp hai nhánh. Encoder là bản giả; FAISS, bộ lọc quyền và RRF là bản thật."""

import dataclasses
import os
import subprocess
import sys

import numpy as np
import pytest

from backend.app import main
from ingestion.embed import check_gpu_shards, collect, encode_missing, text_key
from retrieval.corpus import Chunk, Corpus, load_corpus
from retrieval.dense import DenseIndex, DenseIndexNotReady, build_index, load_dense, save_dense
from retrieval.encoder import EncoderNotReady
from retrieval.fusion import interleave, reciprocal_rank_fusion
from retrieval.service import Retriever
from tests.conftest import FakeEncoder, make_client
from tests.test_retrieval import DOCUMENT


def random_unit_vectors(count: int, dimension: int = 16) -> np.ndarray:
    vectors = np.random.default_rng(5).standard_normal((count, dimension), dtype="float32")
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def test_rrf_matches_hand_calculation():
    # c=60. a: 1/61 + 1/63 = 0.03227; b: 1/62 + 1/61 = 0.03252; d chỉ có ở một nhánh: 1/62 = 0.01613
    assert reciprocal_rank_fusion([["a", "b", "x"], ["b", "d", "a"]]) == ["b", "a", "d", "x"]


def test_rrf_keeps_a_single_ranking_and_breaks_ties_by_key():
    assert reciprocal_rank_fusion([["c", "a", "b"]]) == ["c", "a", "b"]
    assert reciprocal_rank_fusion([["b"], ["a"]]) == ["a", "b"]
    assert reciprocal_rank_fusion([[], []]) == []


@pytest.mark.parametrize("allowed_count", [1, 3, 40, 300])
def test_dense_search_equals_brute_force_over_the_allowed_chunks(allowed_count):
    vectors = random_unit_vectors(300)
    keys = [f"k{i:03d}" for i in range(300)]
    rows = np.random.default_rng(9).choice(300, allowed_count, replace=False)
    query = random_unit_vectors(301)[-1]
    index = DenseIndex(build_index(vectors), keys, FakeEncoder())

    found = index.search(query.reshape(1, -1), {keys[row] for row in rows}, 10)

    expected = sorted(rows, key=lambda row: -float(vectors[row] @ query))[:10]
    assert [key for key, _ in found] == [keys[row] for row in expected]


def test_dense_search_with_nothing_allowed_returns_nothing():
    index = DenseIndex(build_index(random_unit_vectors(3)), ["a", "b", "c"], FakeEncoder())
    query = np.ones((1, 16), dtype="float32")
    assert index.search(query, set(), 5) == []
    assert index.search(query, {"khoa-la"}, 5) == []


def test_faiss_does_not_reserve_memory_for_threads_it_never_uses():
    """Mỗi lần chỉ tìm một câu, nên thêm luồng không nhanh hơn mà tốn gần 3 GB, đủ để máy 16 GB hết bộ nhớ."""
    code = """
import os, retrieval.dense, faiss
print(faiss.omp_get_max_threads(), os.environ["OPENBLAS_NUM_THREADS"])
"""
    environment = {key: value for key, value in os.environ.items() if not key.endswith("_NUM_THREADS")}
    result = subprocess.run([sys.executable, "-c", code], env=environment, capture_output=True, text=True)
    assert result.stdout.split() == ["1", "1"], result.stderr


def test_dense_index_is_rejected_when_it_belongs_to_another_corpus(tmp_path):
    save_dense(tmp_path, random_unit_vectors(2), "corpus-a", {})
    loaded = load_dense(tmp_path, "corpus-a", ["x", "y"], FakeEncoder())
    assert loaded.search(random_unit_vectors(2)[1:], {"x", "y"}, 1)[0][0] == "y"
    with pytest.raises(DenseIndexNotReady):
        load_dense(tmp_path, "corpus-b", ["x", "y"], FakeEncoder())
    with (tmp_path / "dense.faiss").open("ab") as file:
        file.write(b"\0")
    with pytest.raises(DenseIndexNotReady):
        load_dense(tmp_path, "corpus-a", ["x", "y"], FakeEncoder())
    with pytest.raises(DenseIndexNotReady):
        load_dense(tmp_path / "khong-co", "corpus-a", ["x", "y"], FakeEncoder())


def test_interleave_takes_turns_and_keeps_leftovers():
    assert interleave([["a", "b", "c"], ["x"]]) == ["a", "x", "b", "c"]
    assert interleave([]) == []


def test_english_sources_are_not_crowded_out_by_vietnamese_ones():
    """Hồi quy: gộp chung thì mọi vị trí đầu đều là đoạn cùng ngôn ngữ với câu hỏi."""
    documents = {
        name: dataclasses.replace(DOCUMENT, document_id=name, language=language)
        for name, language in (("viet", "vi"), ("anh", "en"))
    }
    texts = {f"v{i}": f"vết nứt mặt đường mẫu {i}" for i in range(9)} | {"e0": "crack", "e1": "bridge"}
    chunks = {
        key: Chunk(key, "viet" if key[0] == "v" else "anh", "ver_1", text, 1) for key, text in texts.items()
    }
    vectors = FakeEncoder().encode_passages(list(texts.values()))
    dense = DenseIndex(build_index(vectors), list(texts), FakeEncoder())
    ranked = Retriever(Corpus("c", documents, chunks), dense).rank("vết nứt mặt đường", chunks.keys(), 4)
    assert [key[0] for key in ranked] == ["v", "e", "v", "e"]


def test_embedding_resumes_and_returns_vectors_in_corpus_order(tmp_path):
    texts = {text_key(text): text for text in ("một hai ba", "bốn", "năm sáu")}
    first = dict(list(texts.items())[:1])
    encode_missing(first, tmp_path, FakeEncoder(), checked=True)

    class CountingEncoder(FakeEncoder):
        seen = []

        def encode_passages(self, batch):
            self.seen.extend(batch)
            return super().encode_passages(batch)

    encode_missing(texts, tmp_path, CountingEncoder(), checked=True)
    assert sorted(CountingEncoder.seen) == ["bốn", "năm sáu"]
    keys = [*reversed(texts), text_key("bốn")]  # Hai đoạn trùng chữ dùng chung một vector.
    assert np.array_equal(
        collect(keys, tmp_path), FakeEncoder().encode_passages([texts[key] for key in keys])
    )


@pytest.mark.parametrize("damage", [lambda v: -v, lambda v: v * np.nan, lambda v: v * 1.5])
def test_wrong_gpu_results_are_discarded(tmp_path, damage):
    texts = {text_key(text): text for text in ("một", "hai")}

    class FaultyGpu(FakeEncoder):
        def encode_passages(self, batch):
            return damage(super().encode_passages(batch))

    encode_missing(texts, tmp_path, FaultyGpu(), checked=False)
    assert check_gpu_shards(texts, tmp_path, FakeEncoder()) == 1
    with pytest.raises(KeyError):  # Không có vector nào được dùng khi chưa tính lại.
        collect(list(texts), tmp_path)
    encode_missing(texts, tmp_path, FakeEncoder(), checked=True)
    assert len(collect(list(texts), tmp_path)) == 2


def test_correct_gpu_results_are_accepted_only_after_the_check(tmp_path):
    texts = {text_key("một"): "một"}
    encode_missing(texts, tmp_path, FakeEncoder(), checked=False)
    with pytest.raises(KeyError):
        collect(list(texts), tmp_path)
    assert check_gpu_shards(texts, tmp_path, FakeEncoder()) == 0
    assert len(collect(list(texts), tmp_path)) == 1


@pytest.fixture
def hybrid(settings, monkeypatch):
    corpus = load_corpus(settings.corpus_dir)
    vectors = FakeEncoder().encode_passages([chunk.text for chunk in corpus.chunks.values()])
    save_dense(settings.corpus_dir, vectors, corpus.version, {})
    monkeypatch.setattr(main, "BgeM3Encoder", FakeEncoder)
    return settings.model_copy(update={"retrieval_mode": "hybrid"})


def names(client, question, **extra) -> list[str]:
    response = client.post("/api/v1/chat", json={"question": question, **extra})
    assert response.status_code == 200
    return [item["source_name"] for item in response.json()["evidence"]]


@pytest.mark.parametrize("question", ["mật mã ZETA chưa được duyệt", "mật mã OMEGA chưa rõ quyền dùng"])
def test_hybrid_never_returns_hidden_documents(hybrid, question):
    """Nhánh dense luôn trả về thứ gần nhất, nên đây là chỗ dễ lộ tài liệu nhất."""
    visible = names(make_client(hybrid), question)
    assert visible and set(visible) <= {"Hướng dẫn đăng ký đề tài", "Bê tông cốt sợi"}
    admin = make_client(hybrid.model_copy(update={"dev_role": "admin"}))
    assert names(admin, question)[0].startswith("Bản chưa")


def test_hybrid_respects_the_selected_documents(hybrid):
    client = make_client(hybrid)
    items = client.get("/api/v1/documents").json()["items"]
    chosen = next(item["document_id"] for item in items if item["title"] == "Bê tông cốt sợi")
    assert set(names(client, "hồ sơ đăng ký", document_ids=[chosen])) == {"Bê tông cốt sợi"}
    assert names(client, "hồ sơ đăng ký", document_ids=["doc_khong_co"]) == []


def test_hybrid_ranks_the_right_page_first(hybrid):
    body = make_client(hybrid).post("/api/v1/chat", json={"question": "nộp báo cáo tổng kết"}).json()
    assert (body["evidence"][0]["source_name"], body["evidence"][0]["page"]) == (
        "Hướng dẫn đăng ký đề tài",
        4,
    )
    assert (body["retrieval_mode"], body["status"], body["answer"]) == ("hybrid", None, None)


def test_hybrid_without_its_index_or_model_is_not_ready(settings, monkeypatch):
    """Không lặng lẽ hạ xuống chỉ tìm từ khóa."""
    settings = settings.model_copy(update={"retrieval_mode": "hybrid"})
    monkeypatch.setattr(main, "BgeM3Encoder", FakeEncoder)
    response = make_client(settings).post("/api/v1/chat", json={"question": "đề tài"})
    assert (response.status_code, response.json()["error"]["code"]) == (503, "INDEX_NOT_READY")

    def missing_model():
        raise EncoderNotReady("chưa tải")

    monkeypatch.setattr(main, "BgeM3Encoder", missing_model)
    assert make_client(settings).get("/health").json()["index_ready"] is False


class FixedEncoder:
    """Trả vector định sẵn theo văn bản, để tách nghĩa khỏi chữ."""

    def __init__(self, vectors: dict[str, list[float]], min_similarity: float = -1.0):
        self.min_similarity = min_similarity
        self.vectors = {text: np.array(v, dtype="float32") for text, v in vectors.items()}

    def encode_query(self, text: str) -> np.ndarray:
        return self.vectors.get(text, np.array([1.0, 0.0], dtype="float32"))

    def encode_passages(self, texts: list[str]) -> np.ndarray:
        return np.stack([self.encode_query(text) for text in texts])


STRAY = "Question: Xử lý triệu chứng trên mặt thế nào? CBR"
ON_TOPIC = "Automated pavement crack detection with neural networks"


def rank_english_sources(question: str) -> list[str]:
    """Hai đoạn trong một bài tiếng Anh: STRAY chỉ trùng chữ với câu hỏi, ON_TOPIC mới đúng nghĩa."""
    texts = {"stray": STRAY, "on_topic": ON_TOPIC}
    documents = {"anh": dataclasses.replace(DOCUMENT, document_id="anh", language="en")}
    chunks = {key: Chunk(key, "anh", "ver_1", text, 1) for key, text in texts.items()}
    encoder = FixedEncoder({STRAY: [0.0, 1.0], ON_TOPIC: [0.8, 0.6]})
    dense = DenseIndex(build_index(encoder.encode_passages(list(texts.values()))), list(texts), encoder)
    return Retriever(Corpus("c", documents, chunks), dense).rank(question, chunks.keys(), 2)


@pytest.mark.parametrize("question", ["Phát hiện vết nứt mặt đường thế nào?", "Vết nứt mặt là gì"])
def test_shared_words_do_not_lift_stray_passages_in_english_sources(question):
    """Hồi quy: hỏi về vết nứt mặt đường mà đoạn đầu là câu hỏi mẫu tiếng Việt trong bài về COVID-19."""
    assert rank_english_sources(question) == ["on_topic", "stray"]


@pytest.mark.parametrize("question", ["CBR", "CBR question"])
def test_questions_without_vietnamese_still_match_words_everywhere(question):
    """Mã hiệu và thuật ngữ cần khớp đúng từng chữ, ở mọi ngôn ngữ."""
    assert rank_english_sources(question) == ["stray", "on_topic"]
