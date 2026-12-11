def test_query_lifecycle(client):
    res = client.post("/api/v1/queries", json={"text": "  How does   RRF work? "})
    assert res.status_code == 201
    query = res.get_json()["query"]
    assert query["text"] == "How does RRF work?"

    listed = client.get("/api/v1/queries").get_json()["queries"]
    assert [q["text"] for q in listed] == ["How does RRF work?"]

    summary = client.get("/api/v1/dashboard").get_json()
    assert summary["query_count"] == 1
    assert summary["recent_queries"][0]["id"] == query["id"]

    assert client.delete(f"/api/v1/queries/{query['id']}").status_code == 204
    assert client.get("/api/v1/queries").get_json()["queries"] == []


def test_delete_unknown_query_is_404(client):
    res = client.delete("/api/v1/queries/999")
    assert res.status_code == 404
    assert res.get_json()["error"]["code"] == "not_found"


def test_input_validation(client):
    for payload in ({"text": "   "}, {"text": 5}, {"text": "x" * 1001}, {}):
        res = client.post("/api/v1/queries", json=payload)
        assert res.status_code == 400
        assert res.get_json()["error"]["code"] == "validation_error"
    assert client.post("/api/v1/queries", data="not json").status_code == 400
    assert client.get("/api/v1/queries?limit=abc").status_code == 400
    assert client.get("/api/v1/queries?limit=0").status_code == 400


def test_status_lists_phases_and_never_leaks_keys(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "secret-value")
    body = client.get("/api/v1/status").get_json()
    assert [f["status"] for f in body["features"]] == ["implemented"] * 5 + ["pending"] * 4
    assert body["credentials"]["GROQ_API_KEY"] is True
    assert "secret-value" not in str(body)


def test_errors_are_json(client):
    res = client.get("/api/v1/nope")
    assert res.status_code == 404
    assert res.get_json()["error"]["code"] == "not_found"
    res = client.put("/api/v1/health")
    assert res.status_code == 405 and "error" in res.get_json()
