"""Hệ thống có báo "không có trong kho" đúng lúc không, trên bộ câu thử tự soạn.

    python -m evaluation.scope

Phép thử nhanh, KHÔNG phải bộ dev hay test: câu hỏi do AI viết, chưa có người kiểm duyệt.
- tune: các câu đã dùng để chọn MIN_SIMILARITY. check: soạn sau khi chọn, không dùng để chỉnh.
- in_scope: kho có tài liệu. offtopic: chuyện đời thường. near: nghe gần lĩnh vực nhưng kho có lẽ không có
  câu trả lời; ra vài đoạn liên quan chưa hẳn là sai.
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from evaluation.pilot import TOP
from retrieval.corpus import load_corpus
from retrieval.dense import load_dense
from retrieval.encoder import MIN_SIMILARITY, BgeM3Encoder
from retrieval.service import Retriever

QUESTIONS = Path(__file__).with_name("pilot_scope.jsonl")


def main() -> None:
    parser = argparse.ArgumentParser(description="Đo việc nhận ra câu ngoài phạm vi kho.")
    parser.add_argument("--corpus-dir", type=Path, default=Path("artifacts/corpus"))
    args = parser.parse_args()
    corpus = load_corpus(args.corpus_dir)
    dense = load_dense(args.corpus_dir, corpus.version, list(corpus.chunks), BgeM3Encoder())
    retriever = Retriever(corpus, dense)
    groups = defaultdict(list)
    for line in QUESTIONS.read_text(encoding="utf-8").splitlines():
        item = json.loads(line)
        keys = retriever.rank(item["question"], corpus.chunks.keys(), TOP)
        groups[item["split"], item["kind"]].append((item, [corpus.chunks[key].document_id for key in keys]))

    print(f"{corpus.version}, ngưỡng {MIN_SIMILARITY}")
    for (split, kind), rows in groups.items():
        # Câu trong phạm vi mà không ra gì, hoặc câu ngoài phạm vi mà vẫn ra, đều là sai.
        wrong = [item["question"] for item, found in rows if bool(found) != (kind == "in_scope")]
        print(f"{split:<6}{kind:<9} đúng {len(rows) - len(wrong)}/{len(rows)}")
        print("".join(f"{'':<8}sai: {question}\n" for question in wrong), end="")
        expected = [(item["document_id"], found) for item, found in rows if "document_id" in item]
        if expected:
            hits = sum(document in found for document, found in expected)
            print(f"{'':<8}có đúng tài liệu trong {TOP} đoạn đầu: {hits}/{len(expected)}")


if __name__ == "__main__":
    main()
