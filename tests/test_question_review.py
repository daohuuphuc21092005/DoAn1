"""Phiếu duyệt câu hỏi: chỉ ghi tên người thật cho đúng câu họ đã xem."""

import json

import pytest

from evaluation.review import apply_review, fingerprint, make_sheet, source_link
from ingestion.paths import rendered_file
from retrieval.files import file_sha256


def question(question_id: str, **changes) -> dict:
    row = {
        "question_id": question_id,
        "question": "Hạn nộp là ngày nào?",
        "reference_answer": "Ngày 5 tháng 3.",
        "gold_evidence": [],
        "reviewed_by": "",
    }
    return {**row, **changes}


def result(*decisions: tuple[dict, str], reviewer: str = "Nguyễn Văn A") -> dict:
    return {
        "split": "dev",
        "reviewer": reviewer,
        "decisions": [
            {"question_id": row["question_id"], "fingerprint": fingerprint(row), "verdict": verdict}
            for row, verdict in decisions
        ],
    }


def test_only_approved_questions_get_the_reviewer_name():
    right, wrong, unseen = question("q1"), question("q2", reviewed_by="Người cũ"), question("q3")
    rows, outcome = apply_review([right, wrong, unseen], result((right, "approved"), (wrong, "needs_fix")))
    assert [row["reviewed_by"] for row in rows] == ["Nguyễn Văn A", "", ""]
    assert outcome == {"approved": ["q1"], "needs_fix": ["q2"], "changed": []}


def test_question_edited_after_the_review_must_be_reviewed_again():
    seen = question("q1")
    edited = question("q1", reference_answer="Ngày 6 tháng 3.")
    rows, outcome = apply_review([edited], result((seen, "approved"), (question("da-xoa"), "approved")))
    assert rows == [edited]
    assert outcome["changed"] == ["q1", "da-xoa"]


def test_second_reviewer_can_judge_an_already_approved_question():
    assert fingerprint(question("q1")) == fingerprint(question("q1", reviewed_by="Nguyễn Văn A"))


@pytest.mark.parametrize(("verdict", "reviewer"), [("approved", "  "), ("", "Nguyễn Văn A")])
def test_rejects_result_without_a_name_or_a_verdict(verdict, reviewer):
    row = question("q1")
    with pytest.raises(ValueError):
        apply_review([row], result((row, verdict), reviewer=reviewer))


def test_link_opens_the_cited_page_and_word_files_use_their_pdf(tmp_path):
    data, cache = tmp_path / "Data", tmp_path / "pages"
    data.mkdir()
    (data / "Quy định #1.pdf").write_bytes(b"pdf")
    (data / "mau.DOC").write_bytes(b"word")
    link = source_link("Quy định #1.pdf", 4, data, cache)
    assert link.startswith("file:///") and link.endswith("%231.pdf#page=4")
    assert source_link("mau.DOC", 1, data, cache) is None
    converted = rendered_file(cache, file_sha256(data / "mau.DOC"))
    converted.parent.mkdir(parents=True)
    converted.write_bytes(b"pdf")
    assert source_link("mau.DOC", 2, data, cache) == converted.resolve().as_uri() + "#page=2"
    assert source_link("khong-co.pdf", 1, data, cache) is None


def test_question_text_cannot_break_out_of_the_data_block(tmp_path):
    row = question("q1", question="</script><script>alert(1)</script>")
    sheet = make_sheet([row], "dev", tmp_path, tmp_path)
    assert "<script>alert(1)" not in sheet
    data = sheet.split('id="data">', 1)[1].split("</script>", 1)[0]
    item = json.loads(data)["items"][0]
    assert item["question"] == row["question"] and item["fingerprint"] == fingerprint(row)
