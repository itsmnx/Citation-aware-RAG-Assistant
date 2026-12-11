from app import create_app
from app.academic_search.providers import AcademicSearchProvider, ProviderError
from app.config import TestingConfig
from app.models import Paper
from tests.test_retrieval import fake_encoder


class StaticProvider(AcademicSearchProvider):
    def __init__(self, name, papers=None, error=None):
        super().__init__()
        self.name, self.papers, self.error = name, papers or [], error

    def search(self, query, limit):
        if self.error:
            raise ProviderError(self.error)
        return self.papers[:limit]


def make_client(*providers):
    return create_app(TestingConfig(), providers=list(providers), encoder=fake_encoder()).test_client()


def test_search_combines_sources_dedups_and_ranks():
    a = StaticProvider("one", [Paper(title="Hybrid retrieval", source="one", source_id="1", doi="10.1/x",
                                     abstract="hybrid retrieval"),
                               Paper(title="Cooking", source="one", source_id="2", abstract="cooking")])
    b = StaticProvider("two", [Paper(title="Hybrid Retrieval", source="two", source_id="9", doi="10.1/X".lower(),
                                     abstract="hybrid retrieval longer abstract")])
    client = make_client(a, b)
    res = client.post("/api/v1/search", json={"query": "hybrid retrieval"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["total_retrieved"] == 3 and body["duplicates_merged"] == 1
    assert len(body["papers"]) == 2
    assert body["papers"][0]["sources"] == ["one", "two"]
    assert body["papers"][0]["content_level"] == "abstract"
    assert body["ranking"]["methods"] == ["bm25", "semantic", "hybrid_rrf"]
    assert body["papers"][body["ranking"]["ranked"][0]["paper_index"]]["title"] == "Hybrid retrieval"
    assert client.get("/api/v1/queries").get_json()["queries"][0]["text"] == "hybrid retrieval"


def test_one_failing_source_does_not_stop_search():
    ok = StaticProvider("ok", [Paper(title="T", source="ok", source_id="1", abstract="text")])
    bad = StaticProvider("bad", error="bad returned HTTP 503")
    body = make_client(ok, bad).post("/api/v1/search", json={"query": "text"}).get_json()
    status = {s["name"]: s for s in body["sources"]}
    assert status["ok"]["ok"] is True and status["ok"]["count"] == 1
    assert status["bad"]["ok"] is False and "503" in status["bad"]["error"]
    assert len(body["papers"]) == 1


def test_search_validation():
    client = make_client(StaticProvider("x"))
    assert client.post("/api/v1/search", json={"query": ""}).status_code == 400
    assert client.post("/api/v1/search", json={"query": "ok", "limit": 0}).status_code == 400
    assert client.post("/api/v1/search", json={"query": "ok", "limit": "5"}).status_code == 400
    res = client.post("/api/v1/search", json={"query": "ok"})
    assert res.status_code == 200 and res.get_json()["papers"] == []
