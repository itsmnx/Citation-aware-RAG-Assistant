"""arXiv search via its Atom API. Docs: https://info.arxiv.org/help/api/user-manual.html
arXiv asks clients to keep to about one request every three seconds."""
import re
import threading
import time
import xml.etree.ElementTree as ET

from ...models import Paper
from ...retrieval.text import keywords
from .base import AcademicSearchProvider, ProviderError

API_URL = "https://export.arxiv.org/api/query"
NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


def _text(element, path: str) -> str | None:
    found = element.find(path, NS)
    if found is None or found.text is None:
        return None
    return re.sub(r"\s+", " ", found.text).strip() or None


def build_query(question: str, max_terms: int = 6) -> str:
    """arXiv matches terms, not sentences: keep the main keywords, any of which may match;
    results come back sorted by relevance, so papers matching more terms rank higher."""
    terms = keywords(question)[:max_terms]
    if not terms:
        raise ProviderError("arxiv: query has no searchable words")
    return " OR ".join(f"all:{t}" for t in terms)


class ArxivProvider(AcademicSearchProvider):
    name = "arxiv"
    min_retry_delay = 3.0

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._rate_limit_lock = threading.Lock()
        self._next_request_at = 0.0

    def search(self, query: str, limit: int) -> list[Paper]:
        params = {"search_query": build_query(query), "start": 0, "max_results": limit,
                  "sortBy": "relevance", "sortOrder": "descending"}
        with self._rate_limit_lock:
            wait = self._next_request_at - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            try:
                response = self._get(API_URL, params)
            finally:
                self._next_request_at = time.monotonic() + 3.0
        try:
            root = ET.fromstring(response.content)
        except ET.ParseError as exc:
            raise ProviderError("arxiv returned invalid XML") from exc
        return [p for p in (self.parse_entry(e) for e in root.findall("atom:entry", NS)) if p]

    @staticmethod
    def parse_entry(entry) -> Paper | None:
        title = _text(entry, "atom:title")
        abs_url = _text(entry, "atom:id")
        if not title or not abs_url or "/api/errors" in abs_url:
            return None
        published = _text(entry, "atom:published") or ""
        pdf_url = None
        for link in entry.findall("atom:link", NS):
            if link.get("title") == "pdf" or link.get("type") == "application/pdf":
                pdf_url = link.get("href")
        doi = _text(entry, "arxiv:doi")
        return Paper(
            title=title,
            source="arxiv",
            source_id=abs_url.rsplit("/abs/", 1)[-1],
            authors=[n for n in (_text(a, "atom:name") for a in entry.findall("atom:author", NS)) if n],
            year=int(published[:4]) if published[:4].isdigit() else None,
            venue=_text(entry, "arxiv:journal_ref") or "arXiv preprint",
            abstract=_text(entry, "atom:summary"),
            doi=doi.lower() if doi else None,
            url=abs_url,
            pdf_url=pdf_url,
        )
