"""Crossref works search."""
import html
import re

from ...models import Paper
from .base import AcademicSearchProvider, ProviderError
from ..dedup import normalise_doi

API_URL = "https://api.crossref.org/works"


def _plain_text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = re.sub(r"<[^>]*>", " ", html.unescape(value))
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    return re.sub(r"\s+", " ", text).strip() or None


def _year(work: dict) -> int | None:
    for field in ("published-print", "published-online", "issued", "created"):
        date = work.get(field) or {}
        if not isinstance(date, dict):
            continue
        parts = date.get("date-parts") or []
        if isinstance(parts, list) and parts and isinstance(parts[0], list) and parts[0] \
                and isinstance(parts[0][0], int) and not isinstance(parts[0][0], bool):
            year = parts[0][0]
            if 1000 <= year <= 9999:
                return year
    return None


class CrossrefProvider(AcademicSearchProvider):
    name = "crossref"

    def __init__(self, mailto: str | None = None, **kwargs):
        super().__init__(**kwargs)
        if mailto:
            self.session.headers["User-Agent"] = (
                f"{self.session.headers['User-Agent']} (mailto:{mailto})"
            )
        self.mailto = mailto

    def search(self, query: str, limit: int) -> list[Paper]:
        params = {"query": query, "rows": limit}
        if self.mailto:
            params["mailto"] = self.mailto
        try:
            body = self._get(API_URL, params).json()
        except ValueError as exc:
            raise ProviderError("crossref returned invalid JSON") from exc
        message = body.get("message") if isinstance(body, dict) else None
        items = message.get("items") if isinstance(message, dict) else None
        if not isinstance(items, list):
            raise ProviderError("crossref returned an invalid works response")
        return [paper for paper in (self.parse_work(item) for item in items) if paper]

    @staticmethod
    def parse_work(work: object) -> Paper | None:
        if not isinstance(work, dict):
            return None
        title_values = work.get("title") or []
        title = _plain_text(title_values[0]) if isinstance(title_values, list) and title_values else None
        doi = normalise_doi(work.get("DOI"))
        if not title:
            return None

        authors = []
        for author in work.get("author") or []:
            if not isinstance(author, dict):
                continue
            name = " ".join(part for part in (author.get("given"), author.get("family")) if isinstance(part, str))
            if name.strip():
                authors.append(name.strip())

        links = work.get("link") or []
        pdf_url = next(
            (link.get("URL") for link in links
             if isinstance(link, dict) and "pdf" in str(link.get("content-type", "")).lower()
             and isinstance(link.get("URL"), str)),
            None,
        )
        container = work.get("container-title") or []
        venue = container[0] if isinstance(container, list) and container else None
        return Paper(
            title=title,
            source="crossref",
            source_id=str(work.get("DOI") or doi or title),
            authors=authors,
            year=_year(work),
            venue=venue if isinstance(venue, str) else None,
            abstract=_plain_text(work.get("abstract")),
            doi=doi,
            url=f"https://doi.org/{doi}" if doi else None,
            pdf_url=pdf_url,
        )
