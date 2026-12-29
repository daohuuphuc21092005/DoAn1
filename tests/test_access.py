"""Xác nhận và thu hồi quyền dùng tài liệu, từ quyết định của quản trị viên tới thứ sinh viên thấy."""

import json
from pathlib import Path

import pytest

from ingestion.review import ReviewStore
from retrieval.corpus import load_corpus
from retrieval.decisions import Decision, DecisionStore
from tests.conftest import make_client
from tests.test_review import publish_and_wait, save

BASIS = "Công văn thử số 1 của nhóm"
URL = "/api/v1/admin/access"
SECRET = "Bản chưa rõ quyền"  # Tệp mẫu chứa mật mã OMEGA.


@pytest.fixture
def client(workspace):
    """Kho vừa dựng, chưa có quyết định nào: mọi tài liệu đều chưa rõ quyền và chưa duyệt."""
    return make_client(workspace)


@pytest.fixture
def ids(workspace) -> dict[str, str]:
    return {d.title: d.document_id for d in load_corpus(workspace.corpus_dir).documents.values()}


def as_role(client, role: str):
    """Đổi vai trò trên cùng một máy chủ đang chạy, để thấy quyết định có hiệu lực ngay hay không."""
    client.app.state.settings = client.app.state.settings.model_copy(update={"dev_role": role})
    return client


def decide(client, *document_ids: str, policy: str = "internal", **changes):
    body = {"document_ids": document_ids, "access_policy": policy, "basis": BASIS, "content_checked": True}
    return as_role(client, "admin").post(URL, json=body | changes)


def seen_by(client, role: str, question: str) -> list[str]:
    response = as_role(client, role).post("/api/v1/chat", json={"question": question})
    return [found["source_name"] for found in response.json()["evidence"]]


def decisions_file(settings) -> Path:
    return settings.reviews_dir / "access.jsonl"


@pytest.mark.parametrize("role", ["student", "lecturer"])
def test_only_admins_see_or_change_rights(client, ids, workspace, role):
    as_role(client, role)
    body = {"document_ids": [ids[SECRET]], "access_policy": "internal", "basis": BASIS}
    for response in (client.get(URL), client.post(URL, json=body)):
        assert (response.status_code, response.json()["error"]["code"]) == (403, "ACCESS_DENIED")
    assert not decisions_file(workspace).exists()


def test_other_websites_cannot_change_rights(client, ids, workspace):
    body = {"document_ids": [ids[SECRET]], "access_policy": "internal", "basis": BASIS}
    response = client.post(URL, json=body, headers={"Origin": "https://trang-la.example"})
    assert response.status_code == 403
    assert not decisions_file(workspace).exists()


def test_nothing_is_open_until_someone_decides(client):
    items = client.get(URL).json()["items"]
    assert {item["access_policy"] for item in items} == {"unverified"}
    assert not any(item["open_to_members"] for item in items)
    assert {item["title"]: item["content_status"] for item in items}["Scan"] == "needs_ocr_review"
    assert seen_by(client, "student", "OMEGA") == []


def test_granting_opens_exactly_the_chosen_document_at_once(client, ids):
    version = client.get("/health").json()["corpus_version"]
    [item] = decide(client, ids[SECRET]).json()["items"]
    assert (item["open_to_members"], item["content_status"], item["basis"]) == (True, "approved", BASIS)
    assert item["may_train"] is False
    for role in ("student", "lecturer"):
        assert seen_by(client, role, "OMEGA") == [SECRET]
        assert client.get("/api/v1/documents").json()["total"] == 1
        assert client.get(f"/api/v1/documents/{ids[SECRET]}/evidence").status_code == 200
    assert client.get("/health").json()["corpus_version"] == version  # Không phải dựng lại chỉ mục.


def test_revoking_hides_the_document_everywhere_at_once(client, ids, workspace):
    decide(client, ids[SECRET])
    decide(client, ids[SECRET], policy="restricted", basis="Tác giả rút lại")
    assert seen_by(client, "student", "OMEGA") == []
    assert client.get("/api/v1/documents").json()["total"] == 0
    revoked = client.get(f"/api/v1/documents/{ids[SECRET]}/evidence")
    missing = client.get("/api/v1/documents/doc_khong_co/evidence")
    assert revoked.status_code == missing.status_code == 404
    assert revoked.json()["error"]["message"] == missing.json()["error"]["message"]
    assert seen_by(client, "admin", "OMEGA") == [SECRET]
    # Lịch sử còn đủ hai quyết định, theo thứ tự.
    lines = decisions_file(workspace).read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["access_policy"] for line in lines] == ["internal", "restricted"]


def test_rights_alone_do_not_open_an_unchecked_document(client, ids):
    [item] = decide(client, ids[SECRET], content_checked=False).json()["items"]
    assert (item["access_policy"], item["content_status"]) == ("internal", "needs_check")
    assert item["open_to_members"] is False
    assert seen_by(client, "student", "OMEGA") == []


def test_a_scan_opens_only_with_both_rights_and_reviewed_text(client, ids):
    # Tích "đã xem nội dung" không thay được việc duyệt từng trang OCR.
    [item] = decide(client, ids["Scan"]).json()["items"]
    assert (item["open_to_members"], item["content_status"]) == (False, "needs_ocr_review")
    assert seen_by(client, "student", "KAPPA") == []

    as_role(client, "admin")
    approve = f"/api/v1/admin/documents/{ids['Scan']}/approve"
    save(client, ids["Scan"], 1, "Mức chi KAPPA đã được đối chiếu với trang gốc.")
    save(client, ids["Scan"], 2, "")
    assert client.post(approve, json={"approved": True}).status_code == 200
    assert seen_by(client, "student", "KAPPA") == []  # Chữ đã sửa chưa vào kho.
    publish_and_wait(as_role(client, "admin"))
    assert seen_by(client, "student", "KAPPA") == ["Scan"]

    # Rút xác nhận chữ thì ẩn ngay, không chờ cập nhật kho.
    as_role(client, "admin").post(approve, json={"approved": False})
    assert seen_by(client, "student", "KAPPA") == []


def test_decisions_survive_a_restart(client, ids, workspace):
    decide(client, ids[SECRET])
    assert seen_by(make_client(workspace), "student", "OMEGA") == [SECRET]


def test_publishing_new_text_keeps_the_decisions(client, ids):
    decide(client, ids[SECRET])
    decide(client, ids["Bê tông cốt sợi"], policy="restricted")
    save(client, ids["Scan"], 1, "Trang này vừa được sửa.")
    publish_and_wait(client)
    assert seen_by(client, "student", "OMEGA") == [SECRET]
    assert client.get("/api/v1/documents").json()["total"] == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"basis": "   "},
        {"policy": "restricted", "may_train": True},
        {"policy": "public"},
        {"basis": "x" * 501},
        {"role": "admin"},
    ],
)
def test_incomplete_decisions_are_rejected(client, ids, workspace, changes):
    assert decide(client, ids[SECRET], **changes).status_code == 422
    assert not decisions_file(workspace).exists()


def test_one_unknown_document_cancels_the_whole_request(client, ids, workspace):
    assert decide(client, ids[SECRET], "doc_khong_co").status_code == 404
    assert decide(client).status_code == 422
    assert not decisions_file(workspace).exists()


def test_training_right_is_recorded_separately(client, ids):
    assert decide(client, ids[SECRET], may_train=True).json()["items"][0]["may_train"] is True
    assert decide(client, ids[SECRET]).json()["items"][0]["may_train"] is False


def test_a_damaged_decision_file_stops_the_service(workspace, client, ids):
    decide(client, ids[SECRET])
    decide(client, ids[SECRET], policy="restricted")
    path = decisions_file(workspace)
    path.write_text(path.read_text(encoding="utf-8")[:-40], encoding="utf-8")
    restarted = make_client(workspace)
    for role in ("student", "admin"):
        response = as_role(restarted, role).post("/api/v1/chat", json={"question": "OMEGA"})
        assert (response.status_code, response.json()["error"]["code"]) == (503, "INDEX_NOT_READY")
    assert restarted.get(URL).status_code == 503


def test_a_failed_write_changes_nothing(tmp_path, monkeypatch):
    store = DecisionStore(tmp_path / "access.jsonl")
    first = Decision("a" * 64, "a.pdf", "internal", BASIS, False, True, "dev", "2026-12-28")
    store.record([first])

    def refuse(self, target):
        raise PermissionError

    monkeypatch.setattr(Path, "replace", refuse)
    with pytest.raises(PermissionError):
        store.record([Decision("a" * 64, "a.pdf", "restricted", "", False, True, "dev", "2026-12-29")])
    assert store.get("a" * 64) == first
    assert DecisionStore(tmp_path / "access.jsonl").get("a" * 64) == first


def test_a_replaced_file_needs_a_new_decision(tmp_path):
    store = DecisionStore(tmp_path / "access.jsonl")
    store.record([Decision("a" * 64, "a.pdf", "internal", BASIS, False, True, "dev", "2026-12-28")])
    assert store.get("b" * 64) is None


def test_reviews_and_decisions_do_not_collide(tmp_path):
    ReviewStore(tmp_path).set_approved("a" * 64, "dev")
    assert DecisionStore(tmp_path / "access.jsonl").get("a" * 64) is None
