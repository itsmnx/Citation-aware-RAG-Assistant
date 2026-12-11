"""Research query history. In Phase 1 a query is recorded only; executing it
against academic sources is Phase 2."""
from ..models import ResearchQuery
from ..repositories import QueryRepository
from ..utils.errors import NotFoundError


class QueryService:
    def __init__(self, queries: QueryRepository):
        self.queries = queries

    def record(self, text: str) -> ResearchQuery:
        return self.queries.create(text)

    def recent(self, limit: int) -> list[ResearchQuery]:
        return self.queries.recent(limit)

    def remove(self, query_id: int) -> None:
        if not self.queries.delete(query_id):
            raise NotFoundError("Query not found.")

    def total(self) -> int:
        return self.queries.count()
