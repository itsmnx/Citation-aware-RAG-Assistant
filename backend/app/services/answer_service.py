"""Research Assistant (Phase 5): retrieval-augmented answers with passage citations.

Pipeline, following the paper's methodology (Section III) and results (Section VI):
  1. optionally discover new papers from the four academic sources (indexed as abstracts);
  2. rank indexed passages (abstracts and uploaded PDFs) with BM25 + dense + RRF,
     then rerank the top candidates with a cross-encoder;
  3. evidence check: abstain when no passage shares a content word with the question;
  4. the LLM answers only from the top passages and cites [P1]..[Pn] after every sentence;
  5. every sentence is parsed: cited passage numbers, invalid numbers, uncited sentences.
Whether a cited passage supports its sentence is claim verification (Phase 6), not done here.
"""
import logging
import time

from ..generation import LLMClient, LLMError, LLMNotConfigured, build_messages, parse_answer
from ..utils.errors import ApiError
from .reading_list_service import ReadingListService

log = logging.getLogger(__name__)


class LLMUnavailableError(ApiError):
    status, code = 503, "llm_not_configured"


class LLMFailedError(ApiError):
    status, code = 502, "llm_error"


SCOPES = ("all", "documents")


class AnswerService:
    MAX_CANDIDATE_CHUNKS = 5000

    def __init__(self, library: ReadingListService, search, llm: LLMClient, top_k: int = 6):
        self.library = library
        self.search = search          # AcademicSearchService (discover)
        self.queries = search.queries
        self.llm = llm
        self.top_k = top_k

    def status(self) -> dict:
        return {**self.llm.describe(), "top_k": self.top_k,
                "embedding_model": self.library.ranking.encoder.model_name,
                "reranker_model": self.library.ranking.reranker.model_name}

    @staticmethod
    def _passage(number: int, row: dict) -> dict:
        paper = row.get("paper", {})
        return {
            "id": f"P{number}",
            "number": number,
            "paper_id": row.get("paper_id"),
            "title": paper.get("title"),
            "authors": paper.get("authors", [])[:6],
            "year": paper.get("year"),
            "venue": paper.get("venue"),
            "doi": paper.get("doi"),
            "url": paper.get("url"),
            "source": paper.get("source"),
            "content_level": paper.get("content_level"),
            "filename": paper.get("filename"),
            "page": row.get("page"),
            "chunk_index": row.get("chunk_index"),
            "text": row.get("text"),
            "scores": {
                "final_rank": row.get("final_rank"),
                "bm25": row.get("bm25_score"),
                "semantic": row.get("semantic_score"),
                "rrf": row.get("rrf_score"),
                "reranker": row.get("reranker_score"),
            },
        }

    def answer(self, question: str, search_sources: bool = True, scope: str = "all",
               top_k: int | None = None) -> dict:
        top_k = top_k or self.top_k
        started = time.perf_counter()
        warnings: list[str] = []

        discovery = None
        if search_sources and scope == "all":
            found = self.search.discover(question)
            discovery = {
                "sources": found["sources"],
                "total_retrieved": len(found["all_papers"]),
                "unique": len(found["unique"]),
                "with_abstract": sum(1 for p in found["unique"] if p.abstract),
            }
        else:
            self.queries.record(question)

        chunks = self.library.papers.chunks(self.MAX_CANDIDATE_CHUNKS + 1, uploads_only=(scope == "documents"))
        if len(chunks) > self.MAX_CANDIDATE_CHUNKS:
            chunks = chunks[:self.MAX_CANDIDATE_CHUNKS]
            warnings.append(f"Only the {self.MAX_CANDIDATE_CHUNKS} most recent indexed passages were searched.")
        retrieval_started = time.perf_counter()
        ranking = self.library.ranking.rank_chunks(question, chunks, result_limit=top_k)
        retrieval = {
            "scope": scope,
            "searched_sources": discovery,
            "candidates_examined": len(chunks),
            "methods": ranking["methods"],
            "semantic": ranking["semantic"],
            "reranker": ranking["reranker"],
            "seconds": round(time.perf_counter() - retrieval_started, 2),
        }
        top = ranking["ranked"][:top_k]
        passages = [self._passage(i, row) for i, row in enumerate(top, start=1)]

        result = {
            "question": question,
            "passages": passages,
            "retrieval": retrieval,
            "llm": self.llm.describe(),
            "verification": {"status": "not_implemented",
                             "note": "Claim verification (Phase 6) is not implemented yet: citations are "
                                     "checked for format only, not for whether the passage supports the sentence."},
            "warnings": warnings,
        }

        rule = "abstain when no retrieved passage shares a content word with the question (heuristic; not yet evaluated, RQ4)"
        if not passages:
            empty = "No uploaded PDFs are indexed yet." if scope == "documents" else "The index holds no passages yet."
            result["sufficiency"] = {"passed": False, "reason": empty, "rule": rule}
            result["answer"] = {"text": "", "abstained": True, "sentences": [], "invalid_citations": [],
                                "cited_passages": [], "uncited_sentences": 0}
            result["seconds"] = round(time.perf_counter() - started, 2)
            return result
        if all((p["scores"]["bm25"] or 0) <= 0 for p in passages):
            result["sufficiency"] = {"passed": False,
                                     "reason": "No retrieved passage shares a content word with the question.",
                                     "rule": rule}
            result["answer"] = {"text": "", "abstained": True, "sentences": [], "invalid_citations": [],
                                "cited_passages": [], "uncited_sentences": 0}
            result["seconds"] = round(time.perf_counter() - started, 2)
            return result
        result["sufficiency"] = {"passed": True, "reason": None, "rule": rule}

        try:
            completion = self.llm.complete(build_messages(question, top))
        except LLMNotConfigured as exc:
            raise LLMUnavailableError(str(exc)) from exc
        except LLMError as exc:
            raise LLMFailedError(str(exc)) from exc

        parsed = parse_answer(completion["text"], len(passages))
        result["answer"] = parsed.to_dict()
        result["llm"]["seconds"] = completion["seconds"]
        result["llm"]["usage"] = completion["usage"]
        for passage in passages:
            passage["cited"] = passage["number"] in parsed.cited_passages
        if parsed.abstained:
            warnings.append("The model reported that the passages do not contain enough information.")
        if parsed.invalid_citations:
            warnings.append("The model cited passage numbers that do not exist: "
                            + ", ".join(f"P{n}" for n in parsed.invalid_citations) + ". They were removed.")
        if parsed.uncited_count:
            warnings.append(f"{parsed.uncited_count} sentence(s) carry no citation and are marked as uncited.")
        result["seconds"] = round(time.perf_counter() - started, 2)
        return result
