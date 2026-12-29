"""Duyệt và sửa chữ OCR: quyền, lưu bản sửa, và đường đi của bản sửa vào kho tìm kiếm."""

import dataclasses
import json
import struct
import time

import pytest

from ingestion import embed
from ingestion.build import add_reviewed_text, build
from ingestion.extract import PAGE_OCR_REQUIRED, PAGE_OK, Page
from ingestion.publish import PublishError, publish
from ingestion.review import PageReview, Review, ReviewStore
from retrieval.corpus import load_corpus
from retrieval.dense import load_dense, save_dense
from retrieval.service import Retriever
from tests.conftest import DOUBTFUL, FOLDER, SCANNED, FakeEncoder, make_client

FIXED = "Điều 28 quy định mức chi SIGMA cho bài báo quốc tế, áp dụng từ ngày ký ban hành."


@pytest.fixture
def scan_id(workspace) -> str:
    documents = load_corpus(workspace.corpus_dir).documents.values()
    return next(d.document_id for d in documents if d.title == "Scan")


@pytest.fixture
def client(workspace):
    return make_client(workspace)


def page_url(document_id: str, page: int) -> str:
    return f"/api/v1/admin/documents/{document_id}/ocr/{page}"


def save(client, document_id: str, page: int, text: str, status: str = "reviewed"):
    return client.put(page_url(document_id, page), json={"text": text, "status": status})


def publish_and_wait(client) -> dict:
    assert client.post("/api/v1/admin/corpus/publish").status_code == 202
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        state = client.get("/api/v1/admin/ocr").json()["publish"]
        if state["state"] != "running":
            return state
        time.sleep(0.02)
    raise AssertionError("Cập nhật kho không kết thúc")


def ask(client, question: str) -> list[dict]:
    return client.post("/api/v1/chat", json={"question": question}).json()["evidence"]


@pytest.mark.parametrize("role", ["student", "lecturer"])
def test_only_admins_reach_the_review_routes(workspace, scan_id, role):
    client = make_client(workspace.model_copy(update={"dev_role": role}))
    responses = [
        client.get("/api/v1/admin/ocr"),
        client.get(f"/api/v1/admin/documents/{scan_id}/ocr"),
        client.get(page_url(scan_id, 1)),
        client.get(page_url(scan_id, 1) + "/image"),
        save(client, scan_id, 1, FIXED),
        client.post(f"/api/v1/admin/documents/{scan_id}/approve", json={"approved": True}),
        client.post("/api/v1/admin/corpus/publish"),
        client.get("/api/v1/admin/documents/doc_khong_co/ocr"),
    ]
    assert {(r.status_code, r.json()["error"]["code"]) for r in responses} == {(403, "ACCESS_DENIED")}
    assert len({r.json()["error"]["message"] for r in responses}) == 1  # Không lộ tài liệu nào có thật.
    assert not workspace.reviews_dir.exists()
    assert client.get("/api/v1/me").json() == {"role": role}


def test_other_websites_cannot_trigger_changes(client, scan_id, workspace):
    url = f"/api/v1/admin/documents/{scan_id}/approve"
    foreign = {"Origin": "https://trang-la.example"}
    assert client.post("/api/v1/admin/corpus/publish", headers=foreign).status_code == 403
    assert client.post(url, json={"approved": False}, headers=foreign).status_code == 403
    assert client.post(url, json={"approved": False}, headers={"Origin": "null"}).status_code == 403
    assert not workspace.reviews_dir.exists()
    own = {"Origin": "http://127.0.0.1:8000"}
    assert client.post(url, json={"approved": False}, headers=own).status_code == 200


def test_queue_and_page_show_what_needs_review(client, scan_id):
    queue = client.get("/api/v1/admin/ocr").json()
    assert queue["publish"] == {"state": "idle", "message": ""}
    assert queue["items"] == [
        {
            "document_id": scan_id,
            "title": "Scan",
            "page_count": 2,
            "ocr_pages": 2,
            "reviewed_pages": 0,
            "approved": False,
            "unpublished": False,
        }
    ]
    detail = client.get(f"/api/v1/admin/documents/{scan_id}/ocr").json()
    # Trang 2 OCR gần như không ra chữ, vẫn phải hiện để người duyệt gõ tay.
    assert detail["pages"] == [
        {"page": 1, "status": "needs_review", "doubtful": 1},
        {"page": 2, "status": "needs_review", "doubtful": 0},
    ]
    page = client.get(page_url(scan_id, 1)).json()
    assert (page["text"], page["ocr_text"], page["doubtful"]) == (SCANNED, SCANNED, [DOUBTFUL])


def test_documents_with_a_real_text_layer_cannot_be_rewritten(client, workspace):
    documents = load_corpus(workspace.corpus_dir).documents.values()
    normal = next(d.document_id for d in documents if d.title == "Bê tông cốt sợi")
    blocked, unknown = save(client, normal, 1, "x"), save(client, "doc_khong_co", 1, "x")
    assert blocked.status_code == unknown.status_code == 404
    assert blocked.json()["error"]["message"] == unknown.json()["error"]["message"]
    page = Page(1, "Lớp chữ thật", PAGE_OK)
    review = Review({1: PageReview(1, "bị thay", "reviewed", "dev", "")})
    assert add_reviewed_text([page], review) == [page]


def test_bad_input_is_rejected(client, scan_id):
    assert save(client, scan_id, 3, "x").status_code == 404
    assert save(client, scan_id, 1, "x" * 20001).status_code == 422
    assert save(client, scan_id, 1, "x", status="approved").status_code == 422
    assert client.get(page_url(scan_id, 1) + "/image?turns=4").status_code == 422


def test_reviewed_text_replaces_ocr_text_in_search(client, scan_id):
    assert ask(client, "KAPPA")[0]["quality_status"] == "needs_review"
    saved = save(client, scan_id, 1, FIXED.replace("quy định", "quy  định\x00")).json()
    assert (saved["text"], saved["ocr_text"], saved["status"]) == (FIXED, SCANNED, "reviewed")
    # Chưa cập nhật kho thì kết quả tìm kiếm chưa đổi, và danh sách nói rõ điều đó.
    assert ask(client, "SIGMA") == []
    assert client.get("/api/v1/admin/ocr").json()["items"][0]["unpublished"] is True

    before = client.get("/health").json()["corpus_version"]
    assert publish_and_wait(client)["state"] == "done"
    assert client.get("/health").json()["corpus_version"] != before
    [found] = ask(client, "SIGMA")
    assert (found["extraction_method"], found["quality_status"]) == ("ocr", "reviewed")
    assert found["verification_status"] == "pending"
    assert ask(client, "KAPPA") == []
    assert client.get("/api/v1/admin/ocr").json()["items"][0]["unpublished"] is False


def test_publishing_gives_the_same_corpus_as_a_full_rebuild(client, scan_id, workspace, tmp_path, tokenizer):
    save(client, scan_id, 1, FIXED)
    save(client, scan_id, 2, "Trang hai gõ tay: phụ lục mức chi OMICRON.")
    publish_and_wait(client)
    published = load_corpus(workspace.corpus_dir)
    # Dựng lại từ đầu, dùng chung kết quả OCR và bản duyệt.
    report = build(
        workspace.data_dir,
        workspace.corpus_dir,
        (FOLDER,),
        limit=20,
        workers=1,
        tokenizer=tokenizer,
        reviews_dir=workspace.reviews_dir,
    )
    assert report["corpus_version"] == published.version
    assert "0/2 trang có lớp chữ, 2 trang OCR (2 đã duyệt)" in {f["reason"] for f in report["files"]}


def test_drafts_stay_out_of_search(client, scan_id):
    assert save(client, scan_id, 1, FIXED, status="draft").json()["status"] == "draft"
    assert client.get(page_url(scan_id, 1)).json()["text"] == FIXED
    publish_and_wait(client)
    assert ask(client, "SIGMA") == []
    assert len(ask(client, "KAPPA")) == 1


def test_returning_a_page_to_draft_removes_it_from_search(client, scan_id):
    save(client, scan_id, 1, FIXED)
    publish_and_wait(client)
    save(client, scan_id, 1, FIXED, status="draft")
    publish_and_wait(client)
    assert ask(client, "SIGMA") == []


def test_a_document_is_approved_only_after_every_page(client, scan_id, workspace):
    url = f"/api/v1/admin/documents/{scan_id}/approve"
    save(client, scan_id, 1, FIXED)
    early = client.post(url, json={"approved": True})
    assert (early.status_code, early.json()["error"]["code"]) == (409, "OCR_REVIEW_REQUIRED")
    save(client, scan_id, 2, "")  # Người duyệt xác nhận trang trống.
    assert client.post(url, json={"approved": True}).json()["approved"] is True
    publish_and_wait(client)
    [found] = ask(client, "SIGMA")
    assert found["verification_status"] == "approved"

    # Duyệt chữ không phải xác nhận quyền: sinh viên vẫn không thấy.
    document = load_corpus(workspace.corpus_dir).documents[scan_id]
    assert document.access_policy == "unverified"
    assert ask(make_client(workspace.model_copy(update={"dev_role": "student"})), "SIGMA") == []

    # Mở lại một trang để sửa thì tài liệu không còn là đã duyệt.
    save(client, scan_id, 2, "sửa dở", status="draft")
    assert client.get("/api/v1/admin/ocr").json()["items"][0]["approved"] is False


def test_page_image_is_a_png_that_can_be_turned(client, scan_id):
    def size(query: str) -> tuple[int, int]:
        response = client.get(page_url(scan_id, 1) + "/image" + query)
        assert response.headers["content-type"] == "image/png"
        assert response.headers["cache-control"] == "no-store"
        assert response.content.startswith(b"\x89PNG\r\n\x1a\n")
        return struct.unpack(">II", response.content[16:24])

    assert size("") == size("?turns=1")[::-1]


def test_publish_refuses_when_the_corpus_on_disk_changed(client, scan_id, workspace):
    save(client, scan_id, 1, FIXED)
    manifest = workspace.corpus_dir / "manifest.json"
    changed = json.loads(manifest.read_text(encoding="utf-8")) | {"corpus_version": "corpus-khac"}
    manifest.write_text(json.dumps(changed), encoding="utf-8")
    state = publish_and_wait(client)
    assert state["state"] == "failed"
    assert "khởi động lại" in state["message"]
    assert len(ask(client, "KAPPA")) == 1  # Kho cũ vẫn phục vụ.


@pytest.fixture
def hybrid(workspace) -> Retriever:
    """Kho có cả chỉ mục vector, dựng bằng encoder giả."""
    corpus = load_corpus(workspace.corpus_dir)
    texts = [chunk.text for chunk in corpus.chunks.values()]
    vectors = embed.update_vectors(workspace.corpus_dir, texts, FakeEncoder())
    save_dense(workspace.corpus_dir, vectors, corpus.version, {})
    dense = load_dense(workspace.corpus_dir, corpus.version, list(corpus.chunks), FakeEncoder())
    return Retriever(corpus, dense)


def test_publish_updates_the_vector_index_too(hybrid, workspace, scan_id, tokenizer):
    file_hash = hybrid.corpus.documents[scan_id].file_hash
    ReviewStore(workspace.reviews_dir).save_page(file_hash, 1, FIXED, "reviewed", "dev")
    arguments = (workspace.data_dir, workspace.corpus_dir, workspace.reviews_dir, hybrid, tokenizer)
    updated = publish(*arguments)
    assert updated.mode == "hybrid"
    [(chunk_id, score)] = updated.dense.search(updated.dense.encode(FIXED), set(updated.corpus.chunks), 1)
    assert updated.corpus.chunks[chunk_id].text == FIXED
    assert score == pytest.approx(1, abs=1e-5)
    # Khởi động lại máy chủ cũng nạp được đúng cặp kho và chỉ mục này.
    stored = load_corpus(workspace.corpus_dir)
    assert stored.version == updated.corpus.version
    load_dense(workspace.corpus_dir, stored.version, list(stored.chunks), FakeEncoder())


def test_publish_leaves_the_disk_untouched_when_vectors_cannot_be_made(
    hybrid, workspace, scan_id, tokenizer, monkeypatch
):
    file_hash = hybrid.corpus.documents[scan_id].file_hash
    ReviewStore(workspace.reviews_dir).save_page(file_hash, 1, FIXED, "reviewed", "dev")
    monkeypatch.setattr(embed, "MAX_NEW", 0)
    before = {p.name: p.read_bytes() for p in workspace.corpus_dir.iterdir() if p.is_file()}
    with pytest.raises(PublishError, match="ingestion.embed"):
        publish(workspace.data_dir, workspace.corpus_dir, workspace.reviews_dir, hybrid, tokenizer)
    assert {p.name: p.read_bytes() for p in workspace.corpus_dir.iterdir() if p.is_file()} == before


def test_a_damaged_review_file_is_reported_not_ignored(tmp_path):
    store = ReviewStore(tmp_path)
    store.save_page("a" * 64, 1, FIXED, "reviewed", "dev")
    (tmp_path / "ocr" / ("a" * 64 + ".json")).write_text("{hỏng", encoding="utf-8")
    with pytest.raises(ValueError):
        store.load("a" * 64)
    with pytest.raises(ValueError):
        store.load("../../ngoai")


def test_review_version_ignores_time_and_drafts():
    page = PageReview(1, FIXED, "reviewed", "dev", "2026-01-01")
    later = dataclasses.replace(page, updated_at="2026-02-02", updated_by="khac")
    draft = PageReview(2, "nháp", "draft", "dev", "")
    assert Review({1: page}).version == Review({1: later, 2: draft}).version
    assert Review({1: page}).version != Review({1: page}, approved_by="dev").version
    assert Review({2: draft}).version is None


def test_unread_pages_accept_typed_text():
    review = Review({1: PageReview(1, "gõ tay", "reviewed", "dev", "")})
    [page] = add_reviewed_text([Page(1, "", PAGE_OCR_REQUIRED)], review)
    assert (page.text, page.status) == ("gõ tay", "reviewed")
