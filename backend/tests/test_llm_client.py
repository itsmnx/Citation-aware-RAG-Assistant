import pytest

from app.generation import llm as llm_module
from app.generation.llm import LLMClient, LLMError, LLMNotConfigured


class FakeResponse:
    def __init__(self, status, body):
        self.status_code, self._body, self.text = status, body, str(body)

    def json(self):
        return self._body


def test_requests_openai_compatible_endpoint(monkeypatch):
    seen = {}

    def fake_post(url, headers, json, timeout):
        seen.update(url=url, headers=headers, json=json, timeout=timeout)
        return FakeResponse(200, {"choices": [{"message": {"content": "Answer [P1]."}}], "usage": {"total_tokens": 9}})

    monkeypatch.setenv("GEMINI_API_KEY", "k-123")
    monkeypatch.setattr(llm_module.requests, "post", fake_post)
    client = LLMClient("gemini", timeout=30)
    out = client.complete([{"role": "user", "content": "hi"}])
    assert out["text"] == "Answer [P1]."
    assert seen["url"] == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    assert seen["headers"]["Authorization"] == "Bearer k-123"
    assert seen["json"]["model"] == client.model and seen["timeout"] == 30
    assert "k-123" not in str(client.describe())


def test_missing_key_and_http_errors(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(LLMNotConfigured, match="GROQ_API_KEY"):
        LLMClient("groq").complete([])
    monkeypatch.setenv("GROQ_API_KEY", "bad")
    monkeypatch.setattr(llm_module.requests, "post",
                        lambda *a, **k: FakeResponse(401, {"error": {"message": "Invalid API Key"}}))
    with pytest.raises(LLMError, match="401: the API key was rejected"):
        LLMClient("groq").complete([])
    monkeypatch.setattr(llm_module.requests, "post",
                        lambda *a, **k: FakeResponse(404, {"error": {"message": "model not found"}}))
    with pytest.raises(LLMError, match="LLM_MODEL"):
        LLMClient("groq", model="nope").complete([])


def test_reasoning_models_get_room_to_answer(monkeypatch):
    seen = {}

    def fake_post(url, headers, json, timeout):
        seen.update(json)
        return FakeResponse(200, {"choices": [{"message": {"content": "ok"}}]})

    monkeypatch.setenv("GROQ_API_KEY", "k")
    monkeypatch.setattr(llm_module.requests, "post", fake_post)
    LLMClient("groq", model="openai/gpt-oss-120b").complete([])
    assert seen["reasoning_effort"] == "low" and seen["max_tokens"] >= 4000
    seen.clear()
    LLMClient("groq", model="llama-3.1-8b-instant").complete([])
    assert "reasoning_effort" not in seen and seen["max_tokens"] == 1200


def test_thinking_text_is_removed():
    from app.generation import parse_answer
    parsed = parse_answer("<think>let me plan</think>Attention weighs tokens [P1].", 2)
    assert parsed.sentences[0]["text"] == "Attention weighs tokens."
