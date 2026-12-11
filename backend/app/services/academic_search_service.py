"""Searches every configured academic source, merges duplicates, and ranks
the evidence. One failing source does not stop the others."""
import logging
import time
from concurrent.futures import ThreadPoolExecutor

from ..academic_search.dedup import deduplicate
from ..academic_search.providers import AcademicSearchProvider, ProviderError
from .evidence_ranking_service import EvidenceRankingService
from .query_service import QueryService
from .reading_list_service import ReadingListService

log = logging.getLogger(__name__)


class AcademicSearchService:
    def __init__(self, providers: list[AcademicSearchProvider], ranking: EvidenceRankingService,
                 queries: QueryService, reading_list: ReadingListService, per_source_limit: int = 15):
        self.providers = providers
        self.ranking = ranking
        self.queries = queries
        self.reading_list = reading_list
        self.per_source_limit = per_source_limit

    def _call(self, provider: AcademicSearchProvider, query: str, limit: int):
        start = time.perf_counter()
        try:
            papers = provider.search(query, limit)
            return papers, {"name": provider.name, "ok": True, "count": len(papers), "error": None,
                            "seconds": round(time.perf_counter() - start, 2)}
        except ProviderError as exc:
            return [], {"name": provider.name, "ok": False, "count": 0, "error": str(exc),
                        "seconds": round(time.perf_counter() - start, 2)}
        except Exception:  # a parsing bug in one provider must not break the search
            log.exception("Provider %s failed", provider.name)
            return [], {"name": provider.name, "ok": False, "count": 0, "error": f"{provider.name}: unexpected error",
                        "seconds": round(time.perf_counter() - start, 2)}

    def discover(self, query: str, limit: int | None = None) -> dict:
        """Query every source, merge duplicates and add the papers to the persistent index."""
        limit = limit or self.per_source_limit
        recorded = self.queries.record(query)
        with ThreadPoolExecutor(max_workers=max(1, len(self.providers))) as pool:
            outcomes = list(pool.map(lambda p: self._call(p, query, limit), self.providers))

        all_papers = [paper for papers, _ in outcomes for paper in papers]
        sources = [status for _, status in outcomes]
        unique, merged = deduplicate(all_papers)
        self.reading_list.index(unique)
        return {"recorded": recorded, "sources": sources, "all_papers": all_papers,
                "unique": unique, "merged": merged}

    def search(self, query: str, limit: int | None = None) -> dict:
        found = self.discover(query, limit)
        recorded, sources, all_papers = found["recorded"], found["sources"], found["all_papers"]
        unique, merged = found["unique"], found["merged"]
        start = time.perf_counter()
        ranking = self.ranking.rank(query, unique)
        ranking["seconds"] = round(time.perf_counter() - start, 2)

        return {
            "query": recorded.to_dict(),
            "sources": sources,
            "total_retrieved": len(all_papers),
            "duplicates_merged": merged,
            "papers": [p.to_dict() for p in unique],
            "ranking": ranking,
        }
