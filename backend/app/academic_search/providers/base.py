"""Interface every academic source implements, plus a small HTTP helper."""
import logging
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import requests

from ...models import Paper

log = logging.getLogger(__name__)
USER_AGENT = "CitationAwareResearchAssistant/0.2 (academic final-year project)"


class ProviderError(Exception):
    """Raised when a source cannot be reached or returns an unusable response."""


class AcademicSearchProvider(ABC):
    name: str = "provider"
    min_retry_delay: float = 0.0

    def __init__(self, session: requests.Session | None = None, timeout: float = 12.0, retries: int = 1):
        self.session = session or requests.Session()
        self.session.headers.setdefault("User-Agent", USER_AGENT)
        self.timeout = timeout
        self.retries = retries

    @abstractmethod
    def search(self, query: str, limit: int) -> list[Paper]:
        """Return up to `limit` papers for a natural-language query."""

    def _get(self, url: str, params: dict) -> requests.Response:
        """GET with a timeout and one retry on rate limits or server errors."""
        last_error = None
        for attempt in range(self.retries + 1):
            response = None
            try:
                response = self.session.get(url, params=params, timeout=self.timeout)
            except requests.RequestException as exc:
                last_error = f"{self.name} unreachable: {exc.__class__.__name__}"
            else:
                if response.status_code == 200:
                    return response
                last_error = f"{self.name} returned HTTP {response.status_code}"
                if response.status_code not in (429, 500, 502, 503, 504):
                    break
            if attempt < self.retries:
                time.sleep(max(self._retry_delay(response, attempt), self.min_retry_delay))
        log.warning(last_error)
        raise ProviderError(last_error)

    @staticmethod
    def _retry_delay(response: requests.Response | None, attempt: int) -> float:
        retry_after = getattr(response, "headers", {}).get("Retry-After") if response is not None else None
        if retry_after:
            try:
                delay = float(retry_after)
            except ValueError:
                try:
                    retry_at = parsedate_to_datetime(retry_after)
                    if retry_at.tzinfo is None:
                        retry_at = retry_at.replace(tzinfo=timezone.utc)
                    delay = (retry_at - datetime.now(timezone.utc)).total_seconds()
                except (TypeError, ValueError, OverflowError):
                    delay = 1.5 * (attempt + 1)
            if delay >= 0:
                return min(delay, 30.0)
        return 1.5 * (attempt + 1)
