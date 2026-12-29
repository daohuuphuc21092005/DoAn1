"""Hỏi đáp có mô hình viết câu trả lời, qua API, với mô hình giả."""

import asyncio
import json
import logging
import threading
import time

import pytest
from fastapi import Request
from pydantic import ValidationError

from backend.app.api import chat
from backend.app.config import Settings
from backend.app.schemas import ChatRequest
from generation.llm import Cancelled, ModelTimeout, ModelUnavailable, Reading
from generation.prompt import MAX_CLAIMS
from retrieval.access import POLICY_RESTRICTED, User
from retrieval.decisions import Decision
from tests.conftest import FakeModel, make_client

QUESTION = "Hồ sơ đăng ký gồm những gì?"
CLAIM = (
    '- [S1] "Hồ sơ đăng ký gồm thuyết minh và phiếu đề xuất kinh phí" => '
    "Hồ sơ gồm thuyết minh và phiếu đề xuất kinh phí.\n"
)
GOOD = CLAIM + "ĐỦ"


def ask(client, reply: str = GOOD, question: str = QUESTION, **options):
    client.app.state.model = FakeModel(reply, **options)
    return client.post("/api/v1/chat", json={"question": question})


def stream(client, reply: str = GOOD, question: str = QUESTION, **options) -> list[dict]:
    client.app.state.model = FakeModel(reply, **options)
    response = client.post("/api/v1/chat/stream", json={"question": question})
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/x-ndjson"
    return [json.loads(line) for line in response.text.splitlines()]


def test_answer_points_at_passages_the_reader_can_open(student):
    body = ask(student).json()
    assert body["status"] == "SUFFICIENT"
    [claim] = body["answer"]
    assert claim["text"] == "Hồ sơ gồm thuyết minh và phiếu đề xuất kinh phí."
    [source] = [item for item in body["evidence"] if item["chunk_id"] == claim["chunk_id"]]
    assert claim["quote"] in source["excerpt"]
    assert (source["source_name"], source["page"]) == ("Hướng dẫn đăng ký đề tài", 2)
    assert student.get(source["url"]).status_code == 200
    assert (body["llm_version"], body["generation_error"]) == ("mo-hinh-gia", None)
    assert body["prompt_version"]


def test_regulations_carry_a_warning_about_validity(student):
    assert "chưa xác minh văn bản còn hiệu lực" in ask(student).json()["notice"]


def test_stream_sends_sources_first_and_the_full_answer_last(student):
    events = stream(student)
    assert [event["type"] for event in events] == ["sources", "reading", "claim", "done"]
    first, last = events[0]["response"], events[-1]["response"]
    assert first["evidence"] and first["answer"] is None and first["status"] is None
    assert last["answer"] == [events[2]["claim"]]
    assert first["answer_id"] == last["answer_id"]
    whole = ask(student).json()
    assert {**whole, "answer_id": None} == {**last, "answer_id": None}


def test_nothing_found_does_not_wake_the_model(student):
    [event] = stream(student, question="xyzabc")
    assert (event["type"], event["response"]["status"]) == ("done", "INSUFFICIENT")
    assert student.app.state.model.prompts == []


def test_sources_without_an_answer(student):
    body = ask(student, "KHÔNG").json()
    assert (body["status"], body["answer"]) == ("INSUFFICIENT", None)
    assert body["evidence"]
    assert "không tìm thấy câu trả lời" in body["notice"]


def test_partial_answer_and_dropped_claims_are_announced(student):
    invented = '- [S1] "Hồ sơ đăng ký gồm thuyết minh" => Hồ sơ gồm 99 mục.\n'
    body = ask(student, CLAIM + invented + "THIẾU: thời hạn nộp").json()
    assert (body["status"], body["missing"]) == ("PARTIAL", "thời hạn nộp")
    assert "Đã bỏ 1 ý" in body["notice"]


@pytest.mark.parametrize(
    ("error", "code"),
    [(ModelTimeout("x"), "MODEL_TIMEOUT"), (ModelUnavailable("x"), "SERVICE_UNAVAILABLE")],
)
def test_model_failure_still_returns_sources(student, error, code):
    response = ask(student, error=error)
    body = response.json()
    assert (response.status_code, body["generation_error"], body["status"]) == (200, code, None)
    assert body["answer"] is None
    assert body["evidence"][0]["page"] == 2


def test_long_answer_warns_that_sources_may_hold_more(student):
    assert "có thể còn ý khác" in ask(student, CLAIM * MAX_CLAIMS + "ĐỦ").json()["notice"]
    assert "có thể còn ý khác" not in ask(student).json()["notice"]


def test_answer_that_fails_every_check_is_not_called_missing(student):
    """Mô hình có viết nhưng không ý nào khớp nguồn: nói đúng như vậy, không nói là không tìm thấy."""
    body = ask(student, '- [S1] "Hồ sơ đăng ký gồm thuyết minh" => Hồ sơ gồm 99 mục.\nĐỦ').json()
    assert (body["status"], body["answer"]) == ("INSUFFICIENT", None)
    assert "không khớp nguồn" in body["notice"] and "99 mục" not in str(body)


def test_too_many_waiting_questions_are_told_so(student):
    places = student.app.state.model_places
    while places.acquire(blocking=False):
        pass
    body = ask(student).json()
    assert (body["generation_error"], body["answer"]) == ("SERVICE_UNAVAILABLE", None)
    assert "đang bận" in body["notice"] and body["evidence"]
    places.release()
    assert ask(student).json()["answer"]
    assert ask(student).json()["answer"]  # Chỗ được trả lại sau mỗi câu.


def test_leaving_the_page_stops_the_model(student):
    """Đóng luồng trả lời khi mô hình đang chạy thì mô hình nhận tín hiệu dừng và chỗ được trả lại."""
    stopped = threading.Event()

    class Waiting(FakeModel):
        def stream(self, *args, stop, **options):
            yield Reading(1, 9)
            for _ in range(100):
                time.sleep(0.05)
                if stop.is_set:
                    stopped.set()
                    raise Cancelled

    async def leave_early():
        app = student.app
        app.state.model = Waiting("")
        scope = {"type": "http", "app": app, "state": {"request_id": "r"}, "headers": []}
        reply = chat._Reply(
            ChatRequest(question=QUESTION),
            Request(scope),
            app.state.retriever,
            User("dev", "student"),
            app.state.settings,
        )
        lines = chat._lines(reply)
        await anext(lines)
        await lines.aclose()

    asyncio.run(leave_early())
    assert stopped.wait(3)
    assert ask(student).json()["answer"]


def test_model_not_running_still_returns_sources(settings):
    client = make_client(settings.model_copy(update={"llm_url": "http://127.0.0.1:9"}))
    body = client.post("/api/v1/chat", json={"question": QUESTION}).json()
    assert body["generation_error"] == "SERVICE_UNAVAILABLE"
    assert body["evidence"]


@pytest.mark.parametrize("secret", ["ZETA", "OMEGA"])
def test_hidden_documents_never_reach_the_model(student, admin, secret):
    question = f"Tài liệu mật mã {secret} nói gì về đề tài?"
    hidden = "chưa được duyệt" if secret == "ZETA" else "chưa rõ quyền dùng"
    ask(student, question=question)
    for prompt in student.app.state.model.prompts:
        assert hidden not in prompt
        assert "Bản chưa" not in prompt
    ask(admin, question=question)
    assert hidden in admin.app.state.model.prompts[0]


def test_access_withdrawn_while_the_model_writes(student):
    """Người duyệt đóng tài liệu trong lúc mô hình đang viết: bản cuối không còn chữ hay tên nguồn nào."""
    documents = student.app.state.retriever.corpus.documents.values()
    document = next(doc for doc in documents if doc.title == "Hướng dẫn đăng ký đề tài")
    closed = Decision(
        document.file_hash, "", POLICY_RESTRICTED, "thu hồi", False, False, "nguoi-duyet", "2026-12-28"
    )

    class Withdrawing(FakeModel):
        def stream(self, *args, **options):
            yield from super().stream(*args, **options)
            student.app.state.catalog.decisions.record([closed])

    student.app.state.model = Withdrawing(GOOD)
    body = student.post("/api/v1/chat", json={"question": QUESTION}).json()
    assert body["answer"] is None
    assert "Hướng dẫn đăng ký đề tài" not in json.dumps(body, ensure_ascii=False)


def test_logs_hold_versions_and_counts_but_no_content(student, caplog):
    with caplog.at_level(logging.INFO):
        ask(student)
    text = caplog.text
    assert "llm=mo-hinh-gia" in text and "token=20+9" in text
    for content in ("Hồ sơ", "thuyết minh", "Hướng dẫn"):
        assert content not in text


@pytest.mark.parametrize(
    "url", ["https://api.example.com/v1", "http://192.168.1.5:8081", "http://127.0.0.1.example.com:80"]
)
def test_model_address_outside_this_machine_is_refused(url):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, llm_url=url)
