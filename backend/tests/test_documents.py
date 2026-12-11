import io

import pytest

from app import create_app
from app.config import TestingConfig
from app.documents import PdfExtractionError, extract_pdf
from tests.pdf_factory import make_pdf
from tests.test_retrieval import fake_encoder

PAGE_1 = [
    "Hybrid retrieval for citation verification",
    "Hybrid retrieval combines BM25 with dense retrieval using reciprocal rank fusion.",
    "In our experiments hybrid retrieval improved recall of supporting evidence for claims.",
    "Citation verification checks whether each cited passage supports the claim it is attached to.",
]
PAGE_2 = [
    "Cross-encoder reranking of the top twenty candidates further improved nDCG at ten.",
    "Dense retrieval alone failed on rare technical terms such as gene names.",
    "Natural language inference detected most contradicting citations in our study.",
]


def pdf_bytes(title="Hybrid retrieval study"):
    return make_pdf([PAGE_1, PAGE_2], title=title)


@pytest.fixture()
def client():
    return create_app(TestingConfig(), providers=[], encoder=fake_encoder()).test_client()


def upload(client, data, name="study.pdf", title=None):
    form = {"file": (io.BytesIO(data), name)}
    if title:
        form["title"] = title
    return client.post("/api/v1/documents", data=form, content_type="multipart/form-data")


def test_extract_pdf_reads_pages_and_title():
    doc = extract_pdf(pdf_bytes(), "study.pdf")
    assert doc.page_count == 2
    assert doc.title == "Hybrid retrieval study"
    assert "reciprocal rank fusion" in doc.pages[0]
    assert "gene names" in doc.pages[1]


def test_extract_pdf_rejects_non_pdf_and_empty_text():
    with pytest.raises(PdfExtractionError, match="not a PDF"):
        extract_pdf(b"hello", "x.pdf")
    with pytest.raises(PdfExtractionError, match="No text could be extracted"):
        extract_pdf(make_pdf([["Hi"]]), "scan.pdf")


def test_upload_list_index_and_delete(client):
    response = upload(client, pdf_bytes())
    assert response.status_code == 201
    doc = response.get_json()["document"]
    assert doc["page_count"] == 2 and doc["chunk_count"] >= 2
    assert doc["content_level"] == "full_text"

    again = upload(client, pdf_bytes())  # same bytes -> same document, not a duplicate
    assert again.status_code == 200 and again.get_json()["created"] is False
    assert len(client.get("/api/v1/documents").get_json()["documents"]) == 1

    found = client.post("/api/v1/retrieve", json={"query": "contradicting citations inference"}).get_json()
    top = found["ranking"]["ranked"][0]
    assert top["page"] == 2 and top["paper"]["content_level"] == "full_text"

    assert client.delete(f"/api/v1/documents/{doc['id']}").status_code == 204
    assert client.get("/api/v1/documents").get_json()["documents"] == []
    assert client.post("/api/v1/retrieve", json={"query": "citations"}).get_json()["ranking"]["ranked"] == []
    assert client.delete(f"/api/v1/documents/{doc['id']}").status_code == 404


def test_upload_validation(client):
    assert upload(client, b"not a pdf", name="notes.txt").status_code == 400
    bad = upload(client, b"not a pdf", name="fake.pdf")
    assert bad.status_code == 400 and "not a PDF" in bad.get_json()["error"]["message"]
    assert client.post("/api/v1/documents", data={}, content_type="multipart/form-data").status_code == 400


def test_custom_title_is_used(client):
    doc = upload(client, pdf_bytes(title=None), title="My lecture notes").get_json()["document"]
    assert doc["title"] == "My lecture notes"
