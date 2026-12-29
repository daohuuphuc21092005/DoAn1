"""Dấu Creative Commons: chỉ là gợi ý, và phải phân biệt giấy phép của bài với thứ bài nhắc tới."""

import dataclasses

import pytest

from ingestion.licenses import find_license
from retrieval.corpus import load_corpus, save_corpus
from tests.conftest import make_client

MARKED = "Bản chưa rõ quyền"
NOTICE = "© 2026 by the authors. This article is licensed under CC BY-NC 4.0 <b>x</b>."


@pytest.mark.parametrize(
    ("text", "code"),
    [
        (
            "This article is an open access article distributed under the terms and conditions of the "
            "Creative Commons Attribution (CC BY) license (https:// creativecommons.org/licenses/by/ 4.0/).",
            "CC BY 4.0",
        ),
        (
            "This is an open access article distributed under the terms of the\nCreative Commons "
            "Attribution-NonCommercial 4.0 International License which permits unrestricted use",
            "CC BY-NC 4.0",
        ),
        ("©The Authors 2024. This is an open access publication under CC BY NC license.", "CC BY-NC"),
        (
            "This is an open access article under the CC BY-NC-ND license "
            "(https://creativecommons.org/licenses/by-nc-nd/2.0/)",
            "CC BY-NC-ND 2.0",
        ),
        (
            "Journal of Management, 17(3), 601-617.\n"
            "Creative Commons Attribution-NonCommercial 4.0 International License.",
            "CC BY-NC 4.0",
        ),
        (
            "This work is licensed under a Creative Commons Attribution-ShareAlike 3.0 licence.",
            "CC BY-SA 3.0",
        ),
    ],
)
def test_a_licence_stated_for_the_document_itself(text, code):
    note = find_license([(1, text)])
    assert (note.code, note.page, note.about_itself) == (code, 1, True)


@pytest.mark.parametrize(
    "text",
    [
        "Images of broken windows used in this paper are licensed under CC BY 2.0 and available from Flickr.",
        "We are releasing our dataset under the CC BY-NC-SA License.",
        "Introduction to Sound Processing. Creative Commons, 2003.",
        "(Credits: Wikipedia, 'Skin Layers', CC By-SA License.)",
    ],
)
def test_a_licence_of_something_else_is_only_a_mention(text):
    assert find_license([(4, text)]).about_itself is False


@pytest.mark.parametrize("text", ["Gửi CC cho phòng khoa học.", "This article is copyrighted.", "ACCBYX", ""])
def test_no_mark_without_creative_commons(text):
    assert find_license([(1, text)]) is None


def test_terms_of_the_next_sentence_do_not_leak_in():
    note = find_license([(1, "This work is licensed under CC BY 4.0. FEVER is released under CC BY-SA 3.0.")])
    assert (note.code, note.text) == ("CC BY 4.0", "This work is licensed under CC BY 4.0.")


def test_a_long_sentence_is_cut_between_words():
    text = "This work is licensed under CC BY 4.0 " + "which permits reuse " * 20
    note = find_license([(1, text)])
    assert note.text.endswith(("which…", "permits…", "reuse…"))


def test_the_documents_own_licence_wins_over_an_earlier_mention():
    pages = [(2, "The dataset uses CC BY-SA 3.0."), (9, "© 2024. This article is published under CC BY 4.0.")]
    assert (find_license(pages).code, find_license(pages).page) == ("CC BY 4.0", 9)


@pytest.fixture
def client(workspace):
    corpus = load_corpus(workspace.corpus_dir)
    marked = next(d.document_id for d in corpus.documents.values() if d.title == MARKED)
    chunks = [
        dataclasses.replace(c, text=f"{c.text}\n{NOTICE}") if c.document_id == marked else c
        for c in corpus.chunks.values()
    ]
    save_corpus(
        workspace.corpus_dir, corpus.documents.values(), chunks, extraction_version="t", chunking_config="t"
    )
    return make_client(workspace)


def test_the_mark_is_a_hint_and_opens_nothing(client, workspace):
    items = {item["title"]: item for item in client.get("/api/v1/admin/access").json()["items"]}
    assert items[MARKED]["license"] == {
        "code": "CC BY-NC 4.0",
        "page": 1,
        "text": NOTICE,
        "about_itself": True,
    }
    assert [title for title, item in items.items() if item["license"]] == [MARKED]
    # Máy không tự ghi quyết định, căn cứ hay quyền xem.
    assert (items[MARKED]["access_policy"], items[MARKED]["basis"]) == ("unverified", "")
    assert items[MARKED]["open_to_members"] is False
    assert not (workspace.reviews_dir / "access.jsonl").exists()


def test_the_mark_stays_after_a_decision(client):
    items = client.get("/api/v1/admin/access").json()["items"]
    marked = next(item for item in items if item["title"] == MARKED)
    body = {"document_ids": [marked["document_id"]], "access_policy": "restricted"}
    [changed] = client.post("/api/v1/admin/access", json=body).json()["items"]
    assert changed["license"] == marked["license"]
