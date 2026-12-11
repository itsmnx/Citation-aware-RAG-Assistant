from .feature_status import FEATURES
from .query_service import QueryService


class DashboardService:
    def __init__(self, queries: QueryService, llm_provider: str, credential_status, semantic_available=lambda: False):
        self.queries = queries
        self._semantic_available = semantic_available
        self.llm_provider = llm_provider
        self._credential_status = credential_status  # callable -> dict[str, bool]

    def summary(self) -> dict:
        return {
            "query_count": self.queries.total(),
            "recent_queries": [q.to_dict() for q in self.queries.recent(5)],
        }

    def status(self) -> dict:
        return {
            "features": FEATURES,
            "llm_provider": self.llm_provider,
            "credentials": self._credential_status(),
            "semantic_search_installed": self._semantic_available(),
        }
