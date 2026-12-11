"""Semantic Scholar paper search."""
from ...models import Paper
from .base import AcademicSearchProvider, ProviderError
from ..dedup import normalise_doi

API_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
FIELDS = "paperId,title,authors,year,venue,abstract,externalIds,openAccessPdf,url"


class SemanticScholarProvider(AcademicSearchProvider):
    name = "semantic_scholar"

    def __init__(self, api_key: str | None = None, **kwargs):
        super().__init__(**kwargs)
        if api_key and api_key.strip():
            self.session.headers["x-api-key"] = api_key.strip()

    def search(self, query: str, limit: int) -> list[Paper]:
        try:
            body = self._get(API_URL, {"query": query, "limit": limit, "fields": FIELDS}).json()
        except ValueError as exc:
            raise ProviderError("semantic_scholar returned invalid JSON") from exc
        items = body.get("data") if isinstance(body, dict) else None
        if not isinstance(items, list):
            raise ProviderError("semantic_scholar returned an invalid papers response")
        return [paper for paper in (self.parse_paper(item) for item in items) if paper]

    @staticmethod
    def parse_paper(item: object) -> Paper | None:
        if not isinstance(item, dict):
            return None
        title = item.get("title")
        paper_id = item.get("paperId")
        if not isinstance(title, str) or not title.strip() or not isinstance(paper_id, str) or not paper_id:
            return None

        authors = [
            author["name"] for author in item.get("authors") or []
            if isinstance(author, dict) and isinstance(author.get("name"), str) and author["name"].strip()
        ]
        external_ids = item.get("externalIds") or {}
        external_ids = external_ids if isinstance(external_ids, dict) else {}
        open_access = item.get("openAccessPdf") or {}
        open_access = open_access if isinstance(open_access, dict) else {}
        year = item.get("year")
        if not isinstance(year, int) or isinstance(year, bool) or not 1000 <= year <= 9999:
            year = None
        return Paper(
            title=title.strip(),
            source="semantic_scholar",
            source_id=paper_id,
            authors=authors,
            year=year,
            venue=item.get("venue") if isinstance(item.get("venue"), str) else None,
            abstract=item.get("abstract") if isinstance(item.get("abstract"), str) and item["abstract"].strip() else None,
            doi=normalise_doi(external_ids.get("DOI")),
            url=item.get("url") if isinstance(item.get("url"), str) else None,
            pdf_url=open_access.get("url") if isinstance(open_access.get("url"), str) else None,
        )
