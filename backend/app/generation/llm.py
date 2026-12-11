"""Switchable LLM provider (Groq, Gemini or OpenAI).

All three expose an OpenAI-compatible chat-completions endpoint, so one small
HTTP client serves them. The API key is read from the server environment and
never sent to the browser.
"""
import logging
import os
import time

import requests

log = logging.getLogger(__name__)

PROVIDERS = {
    "groq": {"base_url": "https://api.groq.com/openai/v1", "key_env": "GROQ_API_KEY",
             "default_model": "llama-3.3-70b-versatile"},
    "gemini": {"base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "key_env": "GEMINI_API_KEY",
               "default_model": "gemini-flash-latest"},
    "openai": {"base_url": "https://api.openai.com/v1", "key_env": "OPENAI_API_KEY",
               "default_model": "gpt-4o-mini"},
}


class LLMNotConfigured(RuntimeError):
    """No API key for the selected provider."""


class LLMError(RuntimeError):
    """The provider returned an error or an unusable response."""


class LLMClient:
    def __init__(self, provider: str, model: str | None = None, timeout: int = 60, complete_fn=None):
        if provider not in PROVIDERS:
            raise ValueError(f"Unknown LLM provider '{provider}'.")
        self.provider = provider
        self.spec = PROVIDERS[provider]
        self.model = model or self.spec["default_model"]
        self.timeout = timeout
        self._complete_fn = complete_fn  # injectable for tests: messages -> str

    def _key(self) -> str | None:
        return os.getenv(self.spec["key_env"], "").strip() or None

    def configured(self) -> bool:
        return self._complete_fn is not None or self._key() is not None

    def describe(self) -> dict:
        return {"provider": self.provider, "model": self.model, "configured": self.configured(),
                "key_variable": self.spec["key_env"]}

    def _payload(self, messages: list[dict], max_tokens: int, temperature: float) -> dict:
        payload = {"model": self.model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
        if "gpt-oss" in self.model:
            # Reasoning models spend tokens thinking before they answer: keep the thinking short and
            # leave enough room for the answer itself.
            payload["reasoning_effort"] = "low"
            payload["max_tokens"] = max(max_tokens, 4000)
        elif "qwen3" in self.model:
            payload["max_tokens"] = max(max_tokens, 4000)
        return payload

    def complete(self, messages: list[dict], max_tokens: int = 1200, temperature: float = 0.1) -> dict:
        started = time.perf_counter()
        if self._complete_fn is not None:
            text = self._complete_fn(messages)
            return {"text": text, "seconds": round(time.perf_counter() - started, 2), "usage": None}
        key = self._key()
        if not key:
            raise LLMNotConfigured(
                f"Answer generation needs an API key: set {self.spec['key_env']} in the project's .env "
                f"(LLM_PROVIDER={self.provider}) and restart the backend."
            )
        try:
            response = requests.post(
                f"{self.spec['base_url']}/chat/completions",
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json=self._payload(messages, max_tokens, temperature),
                timeout=self.timeout,
            )
        except requests.Timeout as exc:
            raise LLMError(f"{self.provider} did not answer within {self.timeout} s.") from exc
        except requests.RequestException as exc:
            raise LLMError(f"Could not reach {self.provider}: {exc.__class__.__name__}.") from exc

        if response.status_code != 200:
            detail = ""
            try:
                body = response.json()
                err = body[0] if isinstance(body, list) and body else body
                detail = (err.get("error") or {}).get("message", "") if isinstance(err, dict) else ""
            except ValueError:
                detail = response.text[:200]
            hints = {401: "the API key was rejected", 403: "the API key is not allowed to use this model",
                     404: f"model '{self.model}' was not found (set LLM_MODEL in .env)",
                     429: "rate limit reached; wait a minute and try again"}
            hint = hints.get(response.status_code, "provider error")
            raise LLMError(f"{self.provider} returned HTTP {response.status_code}: {hint}. {detail}".strip())
        try:
            body = response.json()
            text = body["choices"][0]["message"]["content"] or ""
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"{self.provider} returned an unexpected response.") from exc
        return {"text": text, "seconds": round(time.perf_counter() - started, 2), "usage": body.get("usage")}
