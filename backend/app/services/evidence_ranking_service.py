"""Ranks paper-abstract chunks with BM25, dense retrieval, RRF and an optional reranker."""
import logging
import math

from ..models import Paper
from ..retrieval import BM25Index, DenseEncoder, SemanticUnavailable, reciprocal_rank_fusion
from ..retrieval.chunking import chunk_text
from ..retrieval.fusion import ranks_from_scores
from ..retrieval.reranker import CrossEncoderReranker, RerankerUnavailable

log = logging.getLogger(__name__)


class EvidenceRankingService:
    def __init__(
        self,
        encoder: DenseEncoder,
        rrf_k: int = 60,
        reranker: CrossEncoderReranker | None = None,
        max_rerank_candidates: int = 50,
    ):
        self.encoder = encoder
        self.rrf_k = rrf_k
        self.reranker = reranker or CrossEncoderReranker("cross-encoder/ms-marco-MiniLM-L-6-v2")
        self.max_rerank_candidates = max_rerank_candidates

    def _rank_documents(self, query: str, documents: list[str], metadata: list[dict]) -> dict:
        result = {
            "methods": ["bm25"],
            "semantic": {"used": False, "reason": None},
            "reranker": {"used": False, "reason": None, "candidate_count": 0},
            "rrf_k": self.rrf_k,
            "ranked": [],
        }
        if not documents:
            return result

        bm25_scores = BM25Index(documents).scores(query)
        if len(bm25_scores) != len(documents):
            raise RuntimeError("BM25 returned an unexpected number of scores.")
        bm25_ranks = ranks_from_scores(bm25_scores)

        dense_scores = dense_ranks = None
        if self.encoder.available():
            try:
                dense_scores = self.encoder.similarities(query, documents)
                if len(dense_scores) != len(documents):
                    raise SemanticUnavailable("encoder returned an unexpected number of scores")
                dense_ranks = ranks_from_scores(dense_scores)
                result["semantic"]["used"] = True
                result["methods"] += ["semantic", "hybrid_rrf"]
            except SemanticUnavailable as exc:
                log.warning("Semantic ranking skipped: %s", exc)
                result["semantic"]["reason"] = str(exc)
        else:
            result["semantic"]["reason"] = "sentence-transformers is not installed (see requirements-semantic.txt)"

        rankings = [bm25_ranks]
        if dense_ranks is not None:
            rankings.append(dense_ranks)
        fused = reciprocal_rank_fusion(rankings, k=self.rrf_k)
        fusion_order = sorted(range(len(documents)), key=lambda index: (-fused[index], index))
        final_order = list(fusion_order)
        reranker_scores = {}
        reranker_positions = {}

        if self.reranker.available():
            candidates = fusion_order[:self.max_rerank_candidates]
            result["reranker"]["candidate_count"] = len(candidates)
            try:
                scores = self.reranker.scores(query, [documents[index] for index in candidates])
                if len(scores) != len(candidates):
                    raise RerankerUnavailable("reranker returned an unexpected number of scores")
                if not all(math.isfinite(score) for score in scores):
                    raise RerankerUnavailable("reranker returned a non-finite score")
                reranker_scores = dict(zip(candidates, scores))
                fusion_positions = {index: position for position, index in enumerate(fusion_order)}
                reranked = sorted(candidates, key=lambda index: (-reranker_scores[index], fusion_positions[index]))
                final_order = reranked + fusion_order[len(candidates):]
                reranker_positions = {index: position for position, index in enumerate(reranked, start=1)}
                result["reranker"]["used"] = True
                result["methods"].append("cross_encoder")
            except RerankerUnavailable as exc:
                log.warning("Cross-encoder reranking skipped: %s", exc)
                result["reranker"]["reason"] = str(exc)
        else:
            result["reranker"]["reason"] = "sentence-transformers is not installed (see requirements-semantic.txt)"

        for final_rank, index in enumerate(final_order, start=1):
            row = dict(metadata[index])
            row.update({
                "final_rank": final_rank,
                "bm25_rank": bm25_ranks[index],
                "bm25_score": round(bm25_scores[index], 4),
                "semantic_rank": dense_ranks[index] if dense_ranks is not None else None,
                "semantic_score": round(dense_scores[index], 4) if dense_scores is not None else None,
                "rrf_score": round(fused[index], 5) if dense_ranks is not None else None,
                "reranker_rank": reranker_positions.get(index),
                "reranker_score": round(reranker_scores[index], 5) if index in reranker_scores else None,
            })
            result["ranked"].append(row)
        return result

    def rank(self, query: str, papers: list[Paper]) -> dict:
        documents, metadata = [], []
        for paper_index, paper in enumerate(papers):
            for chunk in chunk_text(paper.abstract or ""):
                documents.append(chunk.text)
                metadata.append({
                    "paper_index": paper_index,
                    "chunk_index": chunk.index,
                    "text": chunk.text,
                    "start_offset": chunk.start_offset,
                    "end_offset": chunk.end_offset,
                })

        ranked_chunks = self._rank_documents(query, documents, metadata)
        best_by_paper = {}
        for row in ranked_chunks["ranked"]:
            best_by_paper.setdefault(row["paper_index"], row)
        ranked_papers = []
        for final_rank, row in enumerate(best_by_paper.values(), start=1):
            ranked_papers.append({**row, "final_rank": final_rank})
        ranked_chunks["ranked_chunks"] = ranked_chunks["ranked"]
        ranked_chunks["ranked"] = ranked_papers
        ranked_chunks["skipped_without_abstract"] = sum(not paper.abstract for paper in papers)
        return ranked_chunks

    def rank_chunks(self, query: str, chunks: list[dict], result_limit: int = 20) -> dict:
        documents = [chunk["text"] for chunk in chunks]
        metadata = [
            {
                "paper_id": chunk["paper_id"],
                "paper": chunk["paper"],
                "chunk_index": chunk["chunk_index"],
                "text": chunk["text"],
                "start_offset": chunk["start_offset"],
                "end_offset": chunk["end_offset"],
                "page": chunk.get("page"),
            }
            for chunk in chunks
        ]
        result = self._rank_documents(query, documents, metadata)
        result["total_ranked"] = len(result["ranked"])
        result["ranked"] = result["ranked"][:result_limit]
        return result
