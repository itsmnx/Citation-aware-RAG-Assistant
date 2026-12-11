"""OpenAlex works search. Docs: https://docs.openalex.org (no key required;
a contact e-mail via `mailto` places requests in the faster "polite pool")."""
from ...models import Paper
from ...retrieval.text import keywords
from .base import AcademicSearchProvider, ProviderError
from ..dedup import normalise_doi

API_URL = "https://api.openalex.org/works"


def rebuild_abstract(inverted_index: dict | None) -> str | None:
    """OpenAlex stores abstracts as {word: [positions]}; rebuild the text."""
    if not isinstance(inverted_index, dict) or not inverted_index:
        return None
    positions = [
        (pos, word) for word, places in inverted_index.items()
        if isinstance(word, str) and isinstance(places, list)
        for pos in places if isinstance(pos, int) and not isinstance(pos, bool) and pos >= 0
    ]
    return " ".join(word for _, word in sorted(positions)) or None


def clean_doi(value: str | None) -> str | None:
    return normalise_doi(value)


class OpenAlexProvider(AcademicSearchProvider):
    name = "openalex"

    def __init__(self, mailto: str | None = None, **kwargs):
        super().__init__(**kwargs)
        self.mailto = mailto

    def search(self, query: str, limit: int) -> list[Paper]:
        terms = keywords(query)
        if not terms:
            raise ProviderError("openalex: query has no searchable words")
        papers = self._search_terms(terms[:10], limit)
        if not papers and len(terms) > 4:
            # A long question can match nothing; retry with its first few keywords.
            papers = self._search_terms(terms[:4], limit)
        return papers

    def _search_terms(self, terms: list[str], limit: int) -> list[Paper]:
        params = {"search": " ".join(terms), "per-page": limit}
        if self.mailto:
            params["mailto"] = self.mailto
        try:
            body = self._get(API_URL, params).json()
        except ValueError as exc:
            raise ProviderError("openalex returned invalid JSON") from exc
        results = body.get("results") if isinstance(body, dict) else None
        if not isinstance(results, list):
            raise ProviderError("openalex returned an invalid works response")
        return [p for p in (self.parse_work(w) for w in results) if p]

    @staticmethod
    def parse_work(work: object) -> Paper | None:
        if not isinstance(work, dict):
            return None
        raw_title = work.get("display_name") or work.get("title") or ""
        title = raw_title.strip() if isinstance(raw_title, str) else ""
        if not title:
            return None
        location = work.get("primary_location") or {}
        location = location if isinstance(location, dict) else {}
        source = location.get("source") or {}
        source = source if isinstance(source, dict) else {}
        best_oa = work.get("best_oa_location") or {}
        best_oa = best_oa if isinstance(best_oa, dict) else {}
        authorships = work.get("authorships") or []
        authorships = authorships if isinstance(authorships, list) else []
        authors = [
            author["display_name"] for item in authorships
            if isinstance(item, dict)
            and isinstance((author := item.get("author")), dict)
            and isinstance(author.get("display_name"), str)
        ]
        year = work.get("publication_year")
        if not isinstance(year, int) or isinstance(year, bool) or not 1000 <= year <= 9999:
            year = None
        work_id = work.get("id")
        return Paper(
            title=title,
            source="openalex",
            source_id=work_id.rsplit("/", 1)[-1] if isinstance(work_id, str) else "",
            authors=authors,
            year=year,
            venue=source.get("display_name"),
            abstract=rebuild_abstract(work.get("abstract_inverted_index")),
            doi=clean_doi(work.get("doi")),
            url=location.get("landing_page_url") or work.get("doi") or work.get("id"),
            pdf_url=best_oa.get("pdf_url") or location.get("pdf_url"),
        )
