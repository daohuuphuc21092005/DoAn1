"""Tìm đoạn bằng chứng cho một câu hỏi, trong phạm vi người dùng được xem."""

from collections import defaultdict
from collections.abc import Callable, Collection, Sequence, Set
from dataclasses import dataclass
from itertools import islice
from typing import Literal

import numpy as np

from retrieval.access import User, can_view
from retrieval.bm25 import BM25Index
from retrieval.corpus import Chunk, Corpus, Document
from retrieval.dense import DenseIndex
from retrieval.fusion import interleave, reciprocal_rank_fusion
from retrieval.language import guess_language
from retrieval.relevance import is_table, mentions

Mode = Literal["hybrid", "bm25"]
CANDIDATES = 30  # Số đoạn mỗi nhánh đưa vào RRF (doc/architecture.md mục 5); chọn lại trên bộ dev.


@dataclass(frozen=True)
class Hit:
    document: Document
    chunk: Chunk
    # Chữ cuối trang trước nếu đoạn đứng đầu trang: bảng sang trang thì tên mục nằm ở đó.
    before: str = ""


class Retriever:
    def __init__(
        self,
        corpus: Corpus,
        dense: DenseIndex | None = None,
        resolve: Callable[[Document], Document] = lambda document: document,
    ):
        """Không có dense thì chỉ tìm theo từ khóa.

        resolve đổi tài liệu trong kho thành trạng thái quyền hiện tại; được gọi lại ở mỗi lần hỏi.
        """
        self.corpus = corpus
        self.resolve = resolve
        self.mode: Mode = "bm25" if dense is None else "hybrid"
        self.bm25 = BM25Index({key: chunk.text for key, chunk in corpus.chunks.items()})
        self.dense = dense
        # Đoạn đứng ngay trước mỗi đoạn, theo thứ tự trong kho.
        self._previous = dict(zip(islice(corpus.chunks, 1, None), corpus.chunks, strict=False))

    def visible_documents(self, user: User) -> dict[str, Document]:
        documents = {key: self.resolve(doc) for key, doc in self.corpus.documents.items()}
        return {key: doc for key, doc in documents.items() if can_view(user, doc)}

    def can_open(self, user: User, document_id: str) -> bool:
        """Quyền ngay lúc này, tính lại từ bản ghi trong kho chứ không từ kết quả tìm kiếm trước đó."""
        document = self.corpus.documents.get(document_id)
        return document is not None and can_view(user, self.resolve(document))

    def search(
        self, question: str, user: User, limit: int, document_ids: Collection[str] | None = None
    ) -> list[Hit]:
        """document_ids thu hẹp phạm vi; mã lạ và mã ngoài quyền bị bỏ qua như nhau."""
        documents = self.visible_documents(user)
        if document_ids is not None:
            documents = {key: doc for key, doc in documents.items() if key in document_ids}
        allowed = {key for key, chunk in self.corpus.chunks.items() if chunk.document_id in documents}
        chunks = [self.corpus.chunks[key] for key in self.rank(question, allowed, limit)]
        return [Hit(documents[chunk.document_id], chunk, self._end_of_page_before(chunk)) for chunk in chunks]

    def _end_of_page_before(self, chunk: Chunk) -> str:
        """Rỗng khi đoạn không đứng đầu trang, là trang đầu, hoặc trang trước không có chữ."""
        previous = self.corpus.chunks.get(self._previous.get(chunk.chunk_id, ""))
        if previous is None or (previous.document_id, previous.page + 1) != (chunk.document_id, chunk.page):
            return ""
        return previous.text

    def rank(self, question: str, allowed: Set[str], limit: int) -> list[str]:
        """Xếp hạng các đoạn trong allowed. Không tự kiểm tra quyền: nơi gọi phải lọc trước.

        Xếp riêng từng ngôn ngữ rồi xen kẽ. Để chung thì đoạn cùng ngôn ngữ với câu hỏi luôn được ưu tiên
        ở cả hai nhánh, và nguồn tiếng Anh gần như không hiện ra khi hỏi bằng tiếng Việt (FR-10).

        Hỏi bằng tiếng Việt thì nguồn tiếng Anh chỉ xếp theo nghĩa: từ khóa ở đó thường trùng chữ tình cờ, như
        câu hỏi mẫu tiếng Việt trong một bài tiếng Anh. Câu không có dấu (mã hiệu, thuật ngữ) vẫn khớp từ ở
        mọi nguồn.
        """
        if self.dense is None:
            return [key for key, _ in self.bm25.search(question, allowed, limit)]
        by_language: dict[str, set[str]] = defaultdict(set)
        for key in allowed:
            by_language[self.corpus.documents[self.corpus.chunks[key].document_id].language].add(key)

        in_vietnamese = guess_language(question) == "vi"
        vector = self.dense.encode(question)
        depth = max(limit, CANDIDATES)
        groups, best_by_word = [], set()
        for language, keys in sorted(by_language.items()):
            match_words = language == "vi" or not in_vietnamese
            by_word = self.bm25.search(question, keys, depth) if match_words else []
            best_by_word.update(key for key, _ in by_word[:1])
            by_meaning = self.dense.search(vector, keys, depth)
            fused = reciprocal_rank_fusion([[key for key, _ in by_word], [key for key, _ in by_meaning]])
            groups.append((-by_meaning[0][1], language, fused))
        # Ngôn ngữ có đoạn gần nghĩa nhất đứng trước.
        ranked = interleave([fused for _, _, fused in sorted(groups)])
        return self._relevant(question, vector, ranked, best_by_word)[:limit]

    def _relevant(
        self, question: str, vector: np.ndarray, ranked: Sequence[str], best_by_word: Set[str]
    ) -> list[str]:
        """Bỏ đoạn xa nghĩa câu hỏi, vì dense luôn trả về đoạn gần nhất kể cả khi kho không có gì liên quan.

        Không còn đoạn nào nghĩa là kho không có nội dung về câu hỏi. Còn đoạn thì chưa chắc đã trả lời được.
        Bảng đứng đầu nhánh từ khóa được giữ, miễn là câu hỏi đã có đoạn khác đạt.
        """
        closeness = self.dense.similarities(vector, ranked)
        kept = {
            key
            for key in ranked
            if closeness[key] >= self.dense.encoder.min_similarity
            or mentions(question, self.corpus.chunks[key].text)
        }
        if kept:
            kept.update(key for key in best_by_word if is_table(self.corpus.chunks[key].text))
        return [key for key in ranked if key in kept]
