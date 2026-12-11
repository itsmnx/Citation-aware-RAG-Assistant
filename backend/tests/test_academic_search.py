import json
from pathlib import Path

import pytest
import requests

from app.academic_search.dedup import deduplicate, normalise_doi, normalise_title
from app.academic_search.providers import (
    ArxivProvider, CrossrefProvider, OpenAlexProvider, ProviderError, SemanticScholarProvider,
)
from app.academic_search.providers.arxiv import build_query
from app.academic_search.providers.openalex import clean_doi, rebuild_abstract
from app.models import Paper

FIXTURES = Path(__file__).parent / "fixtures"


class FakeResponse:
    def __init__(self, status=200, body=b"", headers=None):
        self.status_code = status
        self.content = body if isinstance(body, bytes) else body.encode()
        self.headers = headers or {}

    def json(self):
        return json.loads(self.content)


class FakeSession:
    """Stands in for requests.Session; replays queued responses or exceptions."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.headers = {}
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def test_openalex_parses_documented_format():
    body = (FIXTURES / "openalex_works.json").read_bytes()
    session = FakeSession(FakeResponse(200, body))
    papers = OpenAlexProvider(mailto="me@example.org", session=session).search("hybrid retrieval", 5)
    assert len(papers) == 2  # the record without a title is dropped
    first = papers[0]
    assert first.title == "Example Study of Hybrid Retrieval"
    assert first.doi == "10.1234/example.1"
    assert first.abstract == "Hybrid retrieval combines sparse dense retrieval"
    assert first.authors == ["A. Author", "B. Author"]
    assert first.venue == "Example Journal" and first.pdf_url.endswith(".pdf")
    assert first.content_level == "abstract"
    assert papers[1].content_level == "metadata"
    url, params = session.calls[0]
    assert params == {"search": "hybrid retrieval", "per-page": 5, "mailto": "me@example.org"}


def test_arxiv_parses_documented_format():
    body = (FIXTURES / "arxiv_feed.xml").read_bytes()
    session = FakeSession(FakeResponse(200, body))
    papers = ArxivProvider(session=session).search("How does hybrid retrieval work?", 5)
    assert [p.source_id for p in papers] == ["0000.00001v1", "0000.00002v2"]
    assert papers[0].title == "Example Study of Hybrid Retrieval"
    assert papers[0].abstract.startswith("Hybrid retrieval combines")
    assert papers[0].year == 2023 and papers[0].doi == "10.1234/example.1"
    assert papers[0].pdf_url == "http://arxiv.org/pdf/0000.00001v1"
    assert session.calls[0][1]["search_query"] == "all:hybrid OR all:retrieval OR all:work"


def test_arxiv_respects_three_second_minimum_request_interval(monkeypatch):
    delays = []
    monkeypatch.setattr("app.academic_search.providers.arxiv.time.sleep", delays.append)
    body = (FIXTURES / "arxiv_feed.xml").read_bytes()
    provider = ArxivProvider(session=FakeSession(FakeResponse(200, body), FakeResponse(200, body)))
    provider.search("retrieval", 1)
    provider.search("retrieval", 1)
    assert len(delays) == 1 and delays[0] > 2.9


def test_openalex_retries_long_question_with_fewer_keywords():
    empty = json.dumps({"results": []}).encode()
    body = (FIXTURES / "openalex_works.json").read_bytes()
    session = FakeSession(FakeResponse(200, empty), FakeResponse(200, body))
    question = "How can hallucinations in large language models be reduced using retrieval augmented generation?"
    papers = OpenAlexProvider(session=session).search(question, 5)
    assert len(papers) == 2
    assert session.calls[0][1]["search"] == "hallucinations large language models reduced retrieval augmented generation"
    assert session.calls[1][1]["search"] == "hallucinations large language models"


def test_helpers():
    assert rebuild_abstract({"b": [1], "a": [0]}) == "a b"
    assert rebuild_abstract(None) is None
    assert clean_doi("https://doi.org/10.1/ABC") == "10.1/abc"
    assert normalise_title("Dense Passage-Retrieval!") == "densepassageretrieval"
    with pytest.raises(ProviderError):
        build_query("the of and")


def test_provider_retries_then_reports_error(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    ok_body = (FIXTURES / "openalex_works.json").read_bytes()
    session = FakeSession(FakeResponse(429), FakeResponse(200, ok_body))
    assert len(OpenAlexProvider(session=session).search("retrieval", 5)) == 2

    session = FakeSession(requests.ConnectionError(), requests.ConnectionError())
    with pytest.raises(ProviderError, match="openalex unreachable"):
        OpenAlexProvider(session=session).search("retrieval", 5)

    session = FakeSession(FakeResponse(400))
    with pytest.raises(ProviderError, match="HTTP 400"):
        OpenAlexProvider(session=session).search("retrieval", 5)
    assert len(session.calls) == 1  # client errors are not retried


def test_provider_respects_retry_after_without_unbounded_wait(monkeypatch):
    delays = []
    monkeypatch.setattr("time.sleep", delays.append)
    body = (FIXTURES / "openalex_works.json").read_bytes()
    session = FakeSession(FakeResponse(429, headers={"Retry-After": "45"}), FakeResponse(200, body))
    OpenAlexProvider(session=session).search("retrieval", 5)
    assert delays == [30.0]


def test_deduplicate_merges_by_doi_then_title():
    a = Paper(title="Hybrid Retrieval", source="openalex", source_id="W1", doi="10.1/x", year=2024, abstract="short")
    b = Paper(title="Hybrid retrieval.", source="arxiv", source_id="1", doi="10.1/x", year=2023,
              abstract="a much longer abstract", pdf_url="pdf")
    c = Paper(title="Citation Checking", source="openalex", source_id="W2", year=2022)
    d = Paper(title="Citation checking", source="arxiv", source_id="2", year=2022, abstract="text")
    e = Paper(title="Citation checking", source="arxiv", source_id="3", year=2010)
    unique, merged = deduplicate([a, b, c, d, e])
    assert merged == 2
    assert [p.source_id for p in unique] == ["W1", "W2", "3"]
    assert unique[0].abstract == "a much longer abstract" and unique[0].pdf_url == "pdf"
    assert unique[0].sources == ["arxiv", "openalex"]
    assert unique[1].abstract == "text"  # metadata-only record gained an abstract


def test_deduplicate_requires_exact_known_year_when_doi_is_missing():
    papers = [
        Paper(title="Dense Retrieval", source="a", source_id="1", year=2023),
        Paper(title="Dense-Retrieval!", source="b", source_id="2", year=2024),
        Paper(title="Dense Retrieval", source="c", source_id="3"),
        Paper(title="Dense Retrieval", source="d", source_id="4"),
    ]
    unique, merged = deduplicate(papers)
    assert merged == 0
    assert len(unique) == 4
    assert normalise_doi(" HTTPS://doi.org/10.1234/ABC%2FDEF ") == "10.1234/abc/def"


def test_deduplicate_does_not_merge_conflicting_dois_by_title():
    papers = [
        Paper(title="Same title", source="a", source_id="1", year=2024, doi="10.1/first"),
        Paper(title="Same title", source="b", source_id="2", year=2024, doi="10.1/second"),
    ]
    unique, merged = deduplicate(papers)
    assert len(unique) == 2 and merged == 0


def test_crossref_parses_documented_work_shape_and_malformed_items():
    body = {
        "message": {
            "items": [
                {
                    "DOI": "10.1234/ABC",
                    "title": ["<i>RAG &amp; citation</i>"],
                    "author": [{"given": "Ada", "family": "Lovelace"}, None],
                    "published-print": {"date-parts": [[2024, 4]]},
                    "container-title": ["Research Journal"],
                    "abstract": "<jats:p>Useful <b>abstract</b>.</jats:p>",
                    "link": [{"content-type": "application/pdf", "URL": "https://example.test/paper.pdf"}],
                },
                {"title": [""]},
                None,
            ]
        }
    }
    provider = CrossrefProvider(session=FakeSession(FakeResponse(200, json.dumps(body))))
    papers = provider.search("RAG citation", 5)
    assert len(papers) == 1
    assert papers[0].title == "RAG & citation"
    assert papers[0].abstract == "Useful abstract."
    assert papers[0].authors == ["Ada Lovelace"]
    assert papers[0].year == 2024
    assert papers[0].doi == "10.1234/abc"
    assert papers[0].pdf_url == "https://example.test/paper.pdf"


def test_semantic_scholar_parses_partial_records_and_uses_optional_key():
    body = {
        "data": [
            {
                "paperId": "paper-1",
                "title": "Citation aware retrieval",
                "authors": [{"name": "A. Author"}, {"name": ""}, None],
                "year": 2022,
                "venue": "Example Venue",
                "abstract": None,
                "externalIds": {"DOI": "https://doi.org/10.1234/X"},
                "openAccessPdf": {"url": "https://example.test/paper.pdf"},
                "url": "https://semanticscholar.org/paper/paper-1",
            },
            {"paperId": None, "title": "Missing stable id"},
            None,
        ]
    }
    session = FakeSession(FakeResponse(200, json.dumps(body)))
    paper = SemanticScholarProvider(api_key="test-key", session=session).search("citation retrieval", 5)[0]
    assert paper.source_id == "paper-1"
    assert paper.authors == ["A. Author"]
    assert paper.year == 2022 and paper.content_level == "metadata"
    assert paper.doi == "10.1234/x"
    assert session.headers["x-api-key"] == "test-key"


def test_providers_reject_invalid_json_shapes():
    response = FakeResponse(200, "{}")
    with pytest.raises(ProviderError, match="crossref returned an invalid"):
        CrossrefProvider(session=FakeSession(response)).search("query", 3)
    with pytest.raises(ProviderError, match="semantic_scholar returned an invalid"):
        SemanticScholarProvider(session=FakeSession(response)).search("query", 3)
