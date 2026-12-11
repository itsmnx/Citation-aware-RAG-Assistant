import io

import pytest

from app import create_app
from app.config import TestingConfig
from app.generation import LLMClient, parse_answer
from tests.pdf_factory import make_pdf
from tests.test_documents import PAGE_1, PAGE_2
from tests.test_retrieval import fake_encoder


def test_parse_answer_normalises_and_checks_citations():
    raw = ("Hybrid retrieval improves recall [P1]. Reranking helps further. [P2, P3] "
           "NLI catches contradictions [P9]. This sentence has no citation.")
    parsed = parse_answer(raw, passage_count=3)
    texts = [s["text"] for s in parsed.sentences]
    assert texts[0] == "Hybrid retrieval improves recall."
    assert [s["citations"] for s in parsed.sentences] == [[1], [2, 3], [], []]
    assert parsed.invalid_citations == [9]
    assert parsed.cited_passages == [1, 2, 3]
    assert parsed.uncited_count == 2


def test_parse_answer_abstains():
    assert parse_answer("INSUFFICIENT_EVIDENCE", 3).abstained
    assert parse_answer("", 3).abstained


def make_client(reply, seen=None):
    def complete(messages):
        if seen is not None:
            seen.append(messages)
        return reply
    llm = LLMClient("groq", complete_fn=complete)
    app = create_app(TestingConfig(), providers=[], encoder=fake_encoder(), llm=llm)
    client = app.test_client()
    data = make_pdf([PAGE_1, PAGE_2], title="Hybrid retrieval study")
    client.post("/api/v1/documents", data={"file": (io.BytesIO(data), "study.pdf")},
                content_type="multipart/form-data")
    return client


def test_answer_cites_passages_from_uploaded_pdf():
    seen = []
    client = make_client("Hybrid retrieval combines BM25 and dense retrieval [P1]. "
                         "Inference detected most contradicting citations [P2].", seen)
    body = client.post("/api/v1/answer", json={"question": "How does hybrid retrieval help citation verification?",
                                               "scope": "documents"}).get_json()
    assert body["sufficiency"]["passed"] is True
    assert body["answer"]["abstained"] is False
    assert [s["citations"] for s in body["answer"]["sentences"]] == [[1], [2]]
    assert body["passages"][0]["id"] == "P1" and body["passages"][0]["page"] in (1, 2)
    assert body["passages"][0]["cited"] is True
    assert body["verification"]["status"] == "not_implemented"
    prompt = seen[0][1]["content"]
    assert "[P1]" in prompt and "full text" in prompt and "Question:" in prompt


def test_answer_abstains_without_relevant_evidence():
    client = make_client("should not be called")
    body = client.post("/api/v1/answer", json={"question": "volcano eruption lava", "scope": "documents"}).get_json()
    assert body["sufficiency"]["passed"] is False
    assert body["answer"]["abstained"] is True


def test_answer_with_empty_documents_scope():
    llm = LLMClient("groq", complete_fn=lambda m: "x [P1].")
    client = create_app(TestingConfig(), providers=[], encoder=fake_encoder(), llm=llm).test_client()
    body = client.post("/api/v1/answer", json={"question": "hybrid retrieval", "scope": "documents"}).get_json()
    assert body["answer"]["abstained"] is True and "No uploaded PDFs" in body["sufficiency"]["reason"]


def test_answer_reports_missing_api_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    app = create_app(TestingConfig(), providers=[], encoder=fake_encoder())
    client = app.test_client()
    data = make_pdf([PAGE_1, PAGE_2])
    client.post("/api/v1/documents", data={"file": (io.BytesIO(data), "s.pdf")}, content_type="multipart/form-data")
    response = client.post("/api/v1/answer", json={"question": "hybrid retrieval recall", "scope": "documents"})
    assert response.status_code == 503
    assert "GROQ_API_KEY" in response.get_json()["error"]["message"]


def test_answer_validation():
    client = make_client("x")
    assert client.post("/api/v1/answer", json={}).status_code == 400
    assert client.post("/api/v1/answer", json={"question": "q", "scope": "web"}).status_code == 400
    assert client.post("/api/v1/answer", json={"question": "q", "top_k": 50}).status_code == 400
    status = client.get("/api/v1/answer/status").get_json()
    assert status["provider"] == "groq" and status["configured"] is True


def test_answer_searches_sources_and_cites_abstracts():
    from app.models import Paper
    from tests.test_search_api import StaticProvider
    paper = Paper(title="Hybrid retrieval for claims", source="openalex", source_id="W1", year=2024,
                  abstract="Hybrid retrieval with reciprocal rank fusion improves evidence recall for citation claims.")
    llm = LLMClient("groq", complete_fn=lambda m: "Hybrid retrieval improves evidence recall [P1].")
    client = create_app(TestingConfig(), providers=[StaticProvider("openalex", [paper]), StaticProvider("arxiv")],
                        encoder=fake_encoder(), llm=llm).test_client()
    body = client.post("/api/v1/answer", json={"question": "Does hybrid retrieval improve evidence recall?"}).get_json()
    assert body["retrieval"]["searched_sources"]["unique"] == 1
    assert body["passages"][0]["title"] == "Hybrid retrieval for claims"
    assert body["passages"][0]["content_level"] == "abstract"
    assert body["answer"]["sentences"][0]["citations"] == [1]
    assert client.get("/api/v1/queries").get_json()["queries"][0]["text"].startswith("Does hybrid")
