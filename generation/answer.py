"""Viết câu trả lời từ các đoạn đã tìm được: ghép ngữ cảnh, gọi mô hình, kiểm tra từng ý, xếp trạng thái."""

import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from typing import Literal

from generation.citations import (
    DraftClaim,
    Quote,
    find_quote,
    numbers_supported,
    parse_claim,
    same_case,
    same_level,
    same_section,
    units_supported,
)
from generation.llm import (
    LanguageModel,
    ModelTimeout,
    ModelUnavailable,
    Reading,
    Stopped,
    StopSignal,
    Text,
)
from generation.prompt import (
    ENOUGH,
    MAX_CLAIMS,
    MAX_TEXT,
    MISSING,
    NOTHING,
    SYSTEM,
    grammar,
    source_block,
    user_message,
)
from generation.rows import name_rows
from retrieval.service import Hit

Status = Literal["SUFFICIENT", "PARTIAL", "INSUFFICIENT"]
ErrorCode = Literal["MODEL_TIMEOUT", "SERVICE_UNAVAILABLE"]

# Giới hạn vì mô hình đọc prompt trên CPU rất chậm. Chọn tạm, đo ở doc/adr/0006; chọn lại trên bộ dev.
MAX_SOURCES = 4
MAX_SOURCE_TOKENS = 2200
MAX_OUTPUT_TOKENS = 500


@dataclass(frozen=True)
class Claim:
    text: str
    # Câu trong tài liệu làm căn cứ, đúng chữ của tài liệu.
    quote: str
    chunk_id: str


@dataclass(frozen=True)
class Answer:
    """status là None khi mô hình lỗi: đã có nguồn nhưng chưa biết chúng có trả lời được câu hỏi không."""

    status: Status | None
    claims: tuple[Claim, ...] = ()
    missing: str | None = None
    # Số ý bị bỏ vì không qua kiểm tra trích dẫn, số liệu hay quyền.
    dropped: int = 0
    # Dừng vì chạm giới hạn số ý hoặc độ dài, nên nguồn có thể còn ý khác.
    limited: bool = False
    error: ErrorCode | None = None
    llm_version: str | None = None
    sources_read: int = 0
    prompt_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0


def write_answer(
    model: LanguageModel,
    question: str,
    hits: Sequence[Hit],
    still_visible: Callable[[Hit], bool],
    stop: StopSignal | None = None,
) -> Iterator[Reading | Claim | Answer]:
    """Trả tiến độ đọc, rồi từng ý đã kiểm tra, cuối cùng là Answer.

    still_visible được gọi lại khi có ý mới và lúc kết thúc, vì quyền có thể bị thu hồi trong lúc chờ (BR-01).
    Bị stop thì ném Cancelled.
    """
    started = time.monotonic()
    draft = _Draft(question, still_visible)
    error: ErrorCode | None = None
    try:
        draft.llm_version = model.version()
        draft.hits, draft.passages, blocks = _fit(model, hits)
        events = model.stream(
            SYSTEM,
            user_message(question, blocks),
            grammar(len(blocks)),
            max_tokens=MAX_OUTPUT_TOKENS,
            stop=stop or StopSignal(),
        )
        for event in events:
            if isinstance(event, Reading):
                yield event
            elif isinstance(event, Text):
                yield from draft.add(event.piece)
            else:
                yield from draft.finish(event)
    except ModelTimeout:
        error = "MODEL_TIMEOUT"
    except ModelUnavailable:
        error = "SERVICE_UNAVAILABLE"
    yield draft.result(error, time.monotonic() - started)


def _fit(model: LanguageModel, hits: Sequence[Hit]) -> tuple[list[Hit], list[str], list[str]]:
    """Lấy các đoạn theo thứ hạng cho tới khi đủ số lượng; đoạn làm quá số token thì nhường đoạn sau.

    Trả về đoạn, chữ của đoạn như mô hình được đọc, và phần tương ứng trong prompt.
    """
    chosen: list[Hit] = []
    passages: list[str] = []
    blocks: list[str] = []
    room = MAX_SOURCE_TOKENS
    for hit in hits:
        if len(chosen) == MAX_SOURCES:
            break
        # Thêm tên mục vào các dòng của bảng mà không vừa thì đưa nguyên chữ của đoạn.
        for passage in dict.fromkeys((name_rows(hit.chunk.text, hit.before), hit.chunk.text)):
            block = source_block(len(chosen) + 1, hit.document.title, hit.chunk.page, passage)
            tokens = model.count_tokens(block)
            if tokens <= room:
                room -= tokens
                chosen.append(hit)
                passages.append(passage)
                blocks.append(block)
                break
    if not chosen:
        raise ModelUnavailable("Không đoạn nào vừa ngữ cảnh.")
    return chosen, passages, blocks


class _Draft:
    """Gom chữ mô hình đang viết thành từng dòng; dòng nào trọn vẹn mới kiểm tra và đưa ra."""

    def __init__(self, question: str, still_visible: Callable[[Hit], bool]):
        self._question = question
        self.hits: list[Hit] = []
        self.passages: list[str] = []
        self.llm_version: str | None = None
        self._still_visible = still_visible
        self._buffer = ""
        self._enough = False
        self._claims: list[tuple[Claim, Hit]] = []
        self._missing: str | None = None
        self._dropped = 0
        self._stopped: Stopped | None = None

    def add(self, piece: str) -> Iterator[Claim]:
        self._buffer += piece
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            yield from self._line(line.strip())

    def finish(self, stopped: Stopped) -> Iterator[Claim]:
        self._stopped = stopped
        # Hết token giữa dòng thì dòng đó dở dang, có thể sai nghĩa.
        if not stopped.truncated:
            yield from self._line(self._buffer.strip())

    def _line(self, line: str) -> Iterator[Claim]:
        if not line or line == NOTHING:
            return
        if line == ENOUGH:
            self._enough = True
        elif line.startswith(MISSING):
            self._missing = line.removeprefix(MISSING).strip() or None
        elif claim := self._check(line):
            yield claim
        else:
            self._dropped += 1

    def _check(self, line: str) -> Claim | None:
        draft = parse_claim(line)
        # Dài tới mức này là bị khuôn trả lời cắt ngang, có thể sai nghĩa.
        if draft is None or len(draft.text) >= MAX_TEXT:
            return None
        found = self._find_source(draft)
        if found is None:
            return None
        hit, passage, quote = found
        if not same_case(self._question, quote.sentence):
            return None
        if not same_level(self._question, quote.sentence):
            return None
        if not numbers_supported(draft.text, quote, self._question, passage):
            return None
        if not units_supported(draft.text, quote.sentence):
            return None
        if not same_section(self._question, draft.text, quote.sentence):
            return None
        claim = Claim(draft.text, quote.sentence, hit.chunk.chunk_id)
        self._claims.append((claim, hit))
        return claim

    def _find_source(self, draft: DraftClaim) -> tuple[Hit, str, Quote] | None:
        """Đoạn thật sự có câu chép. Xem đoạn mô hình ghi trước; có khi mô hình chép đúng mà ghi nhầm mã."""
        if not 1 <= draft.source <= len(self.hits):
            return None
        sources = list(zip(self.hits, self.passages, strict=True))
        sources.insert(0, sources.pop(draft.source - 1))
        for hit, passage in sources:
            quote = find_quote(draft.quote, passage)
            if quote and self._still_visible(hit):
                return hit, passage, quote
        return None

    def result(self, error: ErrorCode | None, seconds: float) -> Answer:
        kept = [claim for claim, hit in self._claims if self._still_visible(hit)]
        stopped = self._stopped or Stopped(True, 0, 0)
        limited = stopped.truncated or self._dropped + len(self._claims) >= MAX_CLAIMS
        dropped = self._dropped + len(self._claims) - len(kept)
        status: Status | None
        if error:
            # Phần đã viết là dở dang nên không giữ lại.
            kept, status, self._missing = [], None, None
        elif not kept:
            status = "INSUFFICIENT"
        elif self._enough and not dropped:
            status = "SUFFICIENT"
        else:
            status = "PARTIAL"
        return Answer(
            status=status,
            claims=tuple(kept),
            missing=self._missing if status == "PARTIAL" else None,
            dropped=dropped,
            limited=limited and not error,
            error=error,
            llm_version=self.llm_version,
            sources_read=len(self.hits),
            prompt_tokens=stopped.prompt_tokens,
            output_tokens=stopped.output_tokens,
            seconds=seconds,
        )
