import json

import pytest

from evaluation import scope
from evaluation.answers import cites_expected, has_expected_number, questions
from evaluation.pilot import QUESTIONS, TOP, score


def test_score_matches_hand_calculation():
    # Câu 1 đúng ở hạng 1, câu 2 ở hạng 4, câu 3 không có: hit = 2/3; MRR = (1 + 1/4) / 3 = 0.416667
    result = score([["a", "b"], ["x", "x", "x", "b"], ["x", "y"]], ["a", "b", "c"])
    assert (result.hit, result.mrr) == (pytest.approx(2 / 3), pytest.approx(0.416667, abs=1e-6))


def test_score_ignores_results_beyond_the_displayed_ones():
    result = score([["x"] * TOP + ["a"]], ["a"])
    assert (result.hit, result.mrr) == (0, 0)


def test_pilot_questions_are_complete_and_distinct():
    items = [json.loads(line) for line in QUESTIONS.read_text(encoding="utf-8").splitlines()]
    assert len(items) == 48
    assert len({item["question"] for item in items}) == len({item["document_id"] for item in items}) == 48
    assert {item["source_language"] for item in items} == {"vi", "en"}


def test_scope_questions_are_distinct_and_the_check_set_is_separate():
    items = [json.loads(line) for line in scope.QUESTIONS.read_text(encoding="utf-8").splitlines()]
    assert len({item["question"].casefold() for item in items}) == len(items)
    kinds = {(item["split"], item["kind"]) for item in items}
    assert kinds == {
        (split, kind) for split in ("tune", "check") for kind in ("in_scope", "offtopic", "near")
    }
    pilot = {json.loads(line)["document_id"] for line in QUESTIONS.read_text(encoding="utf-8").splitlines()}
    assert pilot.isdisjoint(item["document_id"] for item in items if "document_id" in item)


def test_answer_questions_say_where_the_answer_is():
    assert all(row["title"] and row["pages"] for row in questions("regulation", None))
    assert all(row["title"] and row["pages"] and row["expect"] for row in questions("table", None))
    assert (len(questions("table", "tune")), len(questions("table", "check"))) == (16, 10)
    assert {row["split"] for row in questions("near", "check")} == {"check"}
    assert len(questions("near", None)) > len(questions("near", "check"))


@pytest.mark.parametrize(
    ("row", "expected"),
    [
        ({"title": "Quy định A", "pages": [3]}, True),
        ({"title": "Quy định A", "pages": [4]}, False),  # đúng văn bản, sai trang
        ({"title": "Quy định B", "pages": [7]}, False),  # có trong danh sách nguồn nhưng không ý nào dẫn tới
        ({"document_id": "doc_a"}, True),
        ({"document_id": "doc_b"}, False),
        ({"kind": "near"}, None),
    ],
)
def test_cites_expected_counts_only_cited_sources(row, expected):
    reply = {
        "answer": [{"text": "Ý", "quote": "câu", "chunk_id": "a3"}],
        "evidence": [
            {"chunk_id": "a3", "document_id": "doc_a", "source_name": "Quy định A", "page": 3},
            {"chunk_id": "b7", "document_id": "doc_b", "source_name": "Quy định B", "page": 7},
        ],
    }
    assert cites_expected(row, reply) is expected
    assert cites_expected(row, {**reply, "answer": None}) in (False, None)


@pytest.mark.parametrize(
    ("number", "text", "expected"),
    [
        ("1200", "được tính 1.200 giờ chuẩn", True),
        ("200", "được tính 1.200 giờ chuẩn", False),
        ("70", "được tính 750 giờ chuẩn", False),
        ("70", "Mức tính là 70.", True),
        ("1/3", "hưởng 1/2, phần còn lại chia đều", False),
    ],
)
def test_expected_number_must_be_the_whole_number(number, text, expected):
    assert has_expected_number({"expect": number}, {"answer": [{"text": text}]}) is expected
    assert has_expected_number({"expect": number}, {"answer": None}) is False
    assert has_expected_number({}, {"answer": [{"text": text}]}) is None
