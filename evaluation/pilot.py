"""So các cách tìm trên 48 câu hỏi thử, chấm theo tài liệu.

    python -m evaluation.pilot

Đây là phép thử nhanh, KHÔNG phải bộ dev hay test của doc/requirements.md: câu hỏi do AI viết từ tiêu đề
lấy ngẫu nhiên, mỗi câu chỉ ghi một tài liệu đúng, và chưa có người kiểm duyệt. Không đưa các câu
và tài liệu này vào bộ test.
"""

import argparse
import json
from collections.abc import Sequence, Set
from dataclasses import dataclass
from pathlib import Path

from retrieval.corpus import load_corpus
from retrieval.dense import load_dense
from retrieval.encoder import BgeM3Encoder
from retrieval.fusion import reciprocal_rank_fusion
from retrieval.service import CANDIDATES, Retriever

QUESTIONS = Path(__file__).with_name("pilot_questions.jsonl")
TOP = 8  # Bằng số đoạn mà giao diện hiển thị.


@dataclass(frozen=True)
class Score:
    hit: float  # Tỷ lệ câu có tài liệu đúng trong TOP đoạn đầu
    mrr: float  # Trung bình nghịch đảo thứ hạng của đoạn đầu tiên thuộc tài liệu đúng


def score(rankings: Sequence[Sequence[str]], expected: Sequence[str]) -> Score:
    """Mỗi bảng xếp hạng là mã tài liệu của từng đoạn, theo thứ tự trả về."""
    ranks = [
        ranking[:TOP].index(document) + 1 if document in ranking[:TOP] else None
        for ranking, document in zip(rankings, expected, strict=True)
    ]
    found = [rank for rank in ranks if rank is not None]
    return Score(len(found) / len(ranks), sum(1 / rank for rank in found) / len(ranks))


def rank_documents(retriever: Retriever, question: str, allowed: Set[str]) -> dict[str, list[str]]:
    vector = retriever.dense.encode(question)
    by_word = [key for key, _ in retriever.bm25.search(question, allowed, CANDIDATES)]
    by_meaning = [key for key, _ in retriever.dense.search(vector, allowed, CANDIDATES)]
    ranked = {
        "BM25": by_word,
        "Dense": by_meaning,
        "RRF gộp chung": reciprocal_rank_fusion([by_word, by_meaning]),
        "RRF từng ngôn ngữ (đang dùng)": retriever.rank(question, allowed, CANDIDATES),
    }
    chunks = retriever.corpus.chunks
    return {name: [chunks[key].document_id for key in keys] for name, keys in ranked.items()}


def evaluate(retriever: Retriever, allowed: Set[str]) -> dict[str, dict[str, Score]]:
    questions = [json.loads(line) for line in QUESTIONS.read_text(encoding="utf-8").splitlines()]
    missing = {item["document_id"] for item in questions} - retriever.corpus.documents.keys()
    if missing:
        raise SystemExit(f"Kho hiện tại thiếu {len(missing)} tài liệu của bộ câu hỏi thử")
    results = [rank_documents(retriever, item["question"], allowed) for item in questions]
    table = {}
    for label, language in (("Nguồn tiếng Anh", "en"), ("Nguồn tiếng Việt", "vi")):
        rows = [i for i, item in enumerate(questions) if item["source_language"] == language]
        expected = [questions[i]["document_id"] for i in rows]
        table[f"{label} ({len(rows)} câu)"] = {
            name: score([results[i][name] for i in rows], expected) for name in results[0]
        }
    return table


def print_table(table: dict[str, dict[str, Score]]) -> None:
    for group, scores in table.items():
        print(group)
        for name, item in scores.items():
            print(f"  {name:<30} trúng trong {TOP} đoạn đầu {item.hit:6.1%}   MRR {item.mrr:.3f}")


def main() -> None:
    parser = argparse.ArgumentParser(description="So các cách tìm trên bộ câu hỏi thử.")
    parser.add_argument("--corpus-dir", type=Path, default=Path("artifacts/corpus"))
    args = parser.parse_args()
    corpus = load_corpus(args.corpus_dir)
    dense = load_dense(args.corpus_dir, corpus.version, list(corpus.chunks), BgeM3Encoder())
    print(f"{corpus.version}: {len(corpus.documents)} tài liệu, {len(corpus.chunks)} đoạn")
    print_table(evaluate(Retriever(corpus, dense), corpus.chunks.keys()))


if __name__ == "__main__":
    main()
