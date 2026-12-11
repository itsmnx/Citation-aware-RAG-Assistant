"""Reading-list operations and retrieval over the persistent abstract index."""

from ..models import Paper
from ..repositories import PaperIndexRepository
from ..utils.errors import NotFoundError
from .evidence_ranking_service import EvidenceRankingService


class ReadingListService:
    MAX_INDEX_CHUNKS = 5000

    def __init__(self, papers: PaperIndexRepository, ranking: EvidenceRankingService):
        self.papers = papers
        self.ranking = ranking

    def index(self, papers: list[Paper]) -> int:
        return self.papers.index(papers)

    def save(self, paper: Paper) -> dict:
        return self.papers.save(paper)

    def list_saved(self) -> list[dict]:
        return self.papers.saved()

    def remove(self, paper_id: int) -> None:
        if not self.papers.unsave(paper_id):
            raise NotFoundError("Saved paper not found.")

    def retrieve(self, query: str, limit: int = 20) -> dict:
        chunks = self.papers.chunks(self.MAX_INDEX_CHUNKS + 1)
        truncated = len(chunks) > self.MAX_INDEX_CHUNKS
        chunks = chunks[:self.MAX_INDEX_CHUNKS]
        ranking = self.ranking.rank_chunks(query, chunks, result_limit=limit)
        return {
            "query": query,
            "corpus": {**self.papers.index_stats(), "chunks_examined": len(chunks),
                       "truncated": truncated},
            "ranking": ranking,
        }
