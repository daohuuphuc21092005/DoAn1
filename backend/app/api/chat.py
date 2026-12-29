"""Hỏi đáp: tìm nguồn, nhờ mô hình cục bộ viết câu trả lời, trả từng ý đã kiểm tra trích dẫn.

POST /api/v1/chat trả một lần khi xong. POST /api/v1/chat/stream trả dần, mỗi dòng một JSON.
"""

import asyncio
import contextlib
import logging
import threading
import uuid
from collections.abc import AsyncIterator, Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from backend.app.api.deps import RetrieverDep, SettingsDep, UserDep
from backend.app.schemas import (
    ChatRequest,
    ChatResponse,
    ClaimOut,
    Evidence,
    StreamClaim,
    StreamDone,
    StreamEvent,
    StreamReading,
    StreamSources,
)
from generation.answer import Answer, Claim, write_answer
from generation.llm import Cancelled, Reading, StopSignal
from generation.prompt import MAX_CLAIMS, PROMPT_VERSION
from retrieval.service import Hit

router = APIRouter(prefix="/api/v1")
logger = logging.getLogger("utt.chat")

REGULATIONS = "Quy định & Biểu mẫu"

_FOUND_BY = {
    "bm25": "Đây là các đoạn có từ khóa khớp với câu hỏi.",
    "hybrid": "Đây là các đoạn gần câu hỏi nhất theo từ khóa và nghĩa.",
}
NOTICE_FOUND = (
    " Hệ thống chưa kiểm tra chúng có trả lời được câu hỏi hay không và chưa sinh câu trả lời. "
    "Hãy mở trang nguồn để đọc."
)
NOTICE_EMPTY = (
    "Không tìm thấy nội dung liên quan trong phần kho bạn được xem. Điều này không có nghĩa là chưa có ai "
    "nghiên cứu vấn đề. Hãy hỏi cụ thể hơn, gõ đủ dấu tiếng Việt, hoặc thử thuật ngữ khác."
)
NOTICE_ANSWERED = (
    "Mô hình AI viết câu trả lời từ các nguồn được đánh số. Mô hình có thể hiểu sai nguồn; "
    "hãy mở trang nguồn để đối chiếu trước khi dùng."
)
NOTICE_UNVERIFIED_LAW = (
    " Nội dung quy định là theo văn bản trong kho; hệ thống chưa xác minh văn bản còn hiệu lực hay không."
)
NOTICE_LIMITED = f" Câu trả lời gồm tối đa {MAX_CLAIMS} ý ngắn nên nguồn có thể còn ý khác."
NOTICE_NOT_IN_SOURCES = (
    "Mô hình AI không tìm thấy câu trả lời trong các đoạn gần câu hỏi nhất. Điều này không có nghĩa là chưa "
    "có ai nghiên cứu vấn đề, và mô hình cũng có thể bỏ sót. Hãy xem các đoạn bên dưới, hỏi cụ thể hơn hoặc "
    "thử thuật ngữ khác."
)
NOTICE_ALL_DROPPED = (
    "Mô hình AI có viết câu trả lời nhưng trích dẫn hoặc số liệu không khớp nguồn nên hệ thống không "
    "hiển thị. Hãy xem các đoạn bên dưới hoặc hỏi cụ thể hơn."
)
NOTICE_BUSY = "Mô hình AI đang bận trả lời nhiều câu khác. Hãy gửi lại sau ít phút. "
_NOTICE_ERROR = {
    "MODEL_TIMEOUT": "Mô hình AI chạy quá lâu nên đã dừng. ",
    "SERVICE_UNAVAILABLE": "Mô hình AI chưa chạy hoặc đang lỗi. ",
}


class _Reply:
    """Một lần hỏi. Tìm nguồn ngay khi tạo, chưa đợi mô hình, để lỗi kho vẫn trả đúng mã HTTP."""

    def __init__(
        self,
        body: ChatRequest,
        request: Request,
        retriever: RetrieverDep,
        user: UserDep,
        settings: SettingsDep,
    ):
        self._question = body.question
        self._retriever = retriever
        self._user = user
        self._model = request.app.state.model
        self._places = request.app.state.model_places
        self._answer_id = str(uuid.uuid4())
        self._request_id = request.state.request_id
        self._hits = retriever.search(body.question, user, settings.evidence_limit, body.document_ids)
        self.stop = StopSignal()

    def events(self) -> Iterator[StreamEvent]:
        found = _FOUND_BY[self._retriever.mode]
        if not self._hits or self._model is None:
            notice = found + NOTICE_FOUND if self._hits else NOTICE_EMPTY
            yield StreamDone(response=self._response(notice))
            return
        yield StreamSources(response=self._response(found))
        if not self._places.acquire(blocking=False):
            yield self._done(Answer(status=None, error="SERVICE_UNAVAILABLE"), NOTICE_BUSY)
            return
        try:
            events = write_answer(self._model, self._question, self._hits, self._still_visible, self.stop)
            for event in events:
                if isinstance(event, Reading):
                    yield StreamReading(done=event.done, total=event.total)
                elif isinstance(event, Claim):
                    yield StreamClaim(claim=_to_claim(event))
                else:
                    yield self._done(event, _NOTICE_ERROR.get(event.error))
        except Cancelled:
            logger.info("request_id=%s người hỏi đã dừng", self._request_id)
        finally:
            self._places.release()

    def _done(self, answer: Answer, problem: str | None) -> StreamDone:
        _log(self._request_id, self._retriever.corpus.version, answer)
        if problem:
            return StreamDone(
                response=self._response(problem + _FOUND_BY[self._retriever.mode] + NOTICE_FOUND, answer)
            )
        return StreamDone(response=self._response(_notice(answer, self._hits), answer))

    def _still_visible(self, hit: Hit) -> bool:
        return self._retriever.can_open(self._user, hit.document.document_id)

    def _response(self, notice: str, answer: Answer | None = None) -> ChatResponse:
        return ChatResponse(
            answer_id=self._answer_id,
            status=(answer.status if answer else None) if self._hits else "INSUFFICIENT",
            answer=[_to_claim(claim) for claim in answer.claims] if answer and answer.claims else None,
            missing=answer.missing if answer else None,
            notice=notice,
            evidence=[_to_evidence(hit) for hit in self._hits if self._still_visible(hit)],
            generation_error=answer.error if answer else None,
            corpus_version=self._retriever.corpus.version,
            retrieval_mode=self._retriever.mode,
            llm_version=answer.llm_version if answer else None,
            prompt_version=PROMPT_VERSION if answer else None,
        )


ReplyDep = Annotated[_Reply, Depends()]


@router.post("/chat")
def chat(reply: ReplyDep) -> ChatResponse:
    last = None
    for event in reply.events():
        last = event
    assert isinstance(last, StreamDone)
    return last.response


@router.post("/chat/stream", response_class=StreamingResponse)
async def chat_stream(reply: ReplyDep) -> StreamingResponse:
    return StreamingResponse(
        _lines(reply), media_type="application/x-ndjson", headers={"Cache-Control": "no-store"}
    )


async def _lines(reply: _Reply) -> AsyncIterator[str]:
    """Chạy mô hình ở luồng riêng. Người hỏi rời đi thì hàm này bị hủy ngay và báo cho luồng kia dừng."""
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[StreamEvent | None] = asyncio.Queue()

    def send(event: StreamEvent | None) -> None:
        with contextlib.suppress(RuntimeError):  # Máy chủ đang tắt, không còn ai nhận.
            loop.call_soon_threadsafe(queue.put_nowait, event)

    def work() -> None:
        try:
            for event in reply.events():
                send(event)
        except Exception:
            # Mã HTTP đã gửi rồi; giao diện tự báo lỗi khi luồng kết thúc mà chưa có bản cuối.
            logger.exception("lỗi chưa xử lý khi viết câu trả lời")
        finally:
            send(None)

    threading.Thread(target=work, daemon=True).start()
    try:
        while (event := await queue.get()) is not None:
            yield event.model_dump_json() + "\n"
    finally:
        reply.stop.set()


def _notice(answer: Answer, hits: list[Hit]) -> str:
    if not answer.claims:
        return NOTICE_ALL_DROPPED if answer.dropped else NOTICE_NOT_IN_SOURCES
    cited = {claim.chunk_id for claim in answer.claims}
    notice = NOTICE_ANSWERED
    if answer.dropped:
        notice += f" Đã bỏ {answer.dropped} ý vì trích dẫn hoặc số liệu không khớp nguồn."
    if answer.limited:
        notice += NOTICE_LIMITED
    if any(hit.document.domain == REGULATIONS for hit in hits if hit.chunk.chunk_id in cited):
        notice += NOTICE_UNVERIFIED_LAW
    return notice


def _log(request_id: str, corpus_version: str, answer: Answer) -> None:
    # Không ghi câu hỏi, câu trả lời hay tên tài liệu (NFR-03).
    logger.info(
        "request_id=%s kho=%s llm=%s prompt=%s doc=%d y=%d bo=%d token=%d+%d %.1fs status=%s loi=%s",
        request_id,
        corpus_version,
        answer.llm_version,
        PROMPT_VERSION,
        answer.sources_read,
        len(answer.claims),
        answer.dropped,
        answer.prompt_tokens,
        answer.output_tokens,
        answer.seconds,
        answer.status,
        answer.error,
    )


def _to_claim(claim: Claim) -> ClaimOut:
    return ClaimOut(text=claim.text, quote=claim.quote, chunk_id=claim.chunk_id)


def _to_evidence(hit: Hit) -> Evidence:
    return Evidence(
        document_id=hit.document.document_id,
        version_id=hit.document.version_id,
        chunk_id=hit.chunk.chunk_id,
        source_name=hit.document.title,
        page=hit.chunk.page,
        excerpt=hit.chunk.text,
        url=f"/api/v1/documents/{hit.document.document_id}/evidence#page={hit.chunk.page}",
        verification_status=hit.document.verification_status,
        extraction_method="ocr" if hit.chunk.page in hit.document.ocr_pages else "text_layer",
        quality_status=_quality(hit),
    )


def _quality(hit: Hit) -> str:
    if hit.chunk.page not in hit.document.ocr_pages:
        return "ok"
    return "reviewed" if hit.chunk.page in hit.document.reviewed_pages else "needs_review"
