from pathlib import Path

from app import create_app
from app.config import TestingConfig
from app.database import DatabaseManager
from app.models import Paper
from app.repositories import PaperIndexRepository
from tests.test_retrieval import fake_encoder

MIGRATIONS = Path(__file__).parents[1] / "migrations"


def make_client():
    return create_app(TestingConfig(), providers=[], encoder=fake_encoder()).test_client()


def paper_payload(**updates):
    paper = {
        "title": "Abstract retrieval with citations",
        "source": "openalex",
        "source_id": "W123",
        "authors": ["A. Author"],
        "year": 2024,
        "venue": "Research Journal",
        "abstract": "Retrieval systems improve citation evidence.",
        "doi": "10.1234/Example",
        "url": "https://example.test/paper",
        "pdf_url": None,
        "sources": ["openalex"],
        "content_level": "abstract",
    }
    paper.update(updates)
    return paper


def test_reading_list_save_is_idempotent_and_index_is_searchable():
    client = make_client()
    first = client.post("/api/v1/reading-list", json={"paper": paper_payload()})
    second = client.post(
        "/api/v1/reading-list",
        json={"paper": paper_payload(
            doi="https://doi.org/10.1234/example",
            sources=["arxiv"],
            abstract="Retrieval systems improve citation evidence and merge complementary abstracts.",
        )},
    )
    assert first.status_code == second.status_code == 201
    first_saved, second_saved = first.get_json()["saved"], second.get_json()["saved"]
    assert first_saved["id"] == second_saved["id"]
    assert second_saved["paper"]["sources"] == ["arxiv", "openalex"]
    assert "merge complementary abstracts" in second_saved["paper"]["abstract"]

    listed = client.get("/api/v1/reading-list").get_json()["papers"]
    assert len(listed) == 1
    retrieved = client.post("/api/v1/retrieve", json={"query": "citation evidence"}).get_json()
    assert retrieved["corpus"] == {"papers": 1, "chunks": 1, "chunks_examined": 1, "truncated": False}
    assert retrieved["ranking"]["ranked"][0]["paper"]["title"] == "Abstract retrieval with citations"

    assert client.delete(f"/api/v1/reading-list/{first_saved['id']}").status_code == 204
    assert client.get("/api/v1/reading-list").get_json()["papers"] == []
    assert client.delete(f"/api/v1/reading-list/{first_saved['id']}").status_code == 404


def test_reading_list_rejects_invalid_papers_and_retrieval_limits():
    client = make_client()
    assert client.post("/api/v1/reading-list", json={"paper": {}}).status_code == 400
    assert client.post(
        "/api/v1/reading-list",
        json={"paper": paper_payload(url="javascript:alert(1)")},
    ).status_code == 400
    assert client.post(
        "/api/v1/reading-list",
        json={"paper": paper_payload(year=True)},
    ).status_code == 400
    assert client.post("/api/v1/retrieve", json={"query": "valid", "limit": True}).status_code == 400
    assert client.post("/api/v1/retrieve", json={"query": "valid", "limit": 101}).status_code == 400


def test_indexed_chunks_survive_database_reopen(tmp_path):
    path = tmp_path / "indexed.db"
    first = DatabaseManager(str(path), MIGRATIONS)
    first.initialize()
    PaperIndexRepository(first).index([
        Paper(title="Persistent abstract", source="test", source_id="1", abstract="evidence persists")
    ])
    first.close()

    reopened = DatabaseManager(str(path), MIGRATIONS)
    assert reopened.initialize() == []
    chunks = PaperIndexRepository(reopened).chunks()
    assert len(chunks) == 1
    assert chunks[0]["paper"]["title"] == "Persistent abstract"
    assert chunks[0]["text"] == "evidence persists"
    reopened.close()


def test_metadata_only_paper_is_saved_but_not_chunked():
    client = make_client()
    response = client.post(
        "/api/v1/reading-list",
        json={"paper": paper_payload(abstract=None, content_level="metadata")},
    )
    assert response.status_code == 201
    result = client.post("/api/v1/retrieve", json={"query": "citations"}).get_json()
    assert result["corpus"]["papers"] == 1
    assert result["corpus"]["chunks"] == 0
    assert result["ranking"]["ranked"] == []
