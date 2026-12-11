"""Composition root: the one place where concrete classes are wired together.

Controllers ask the container for services; services receive repositories;
repositories receive the DatabaseManager. Tests can pass their own
DatabaseManager (or any object with the same methods) to create_app.
"""
from dataclasses import dataclass

from .config import Config
from .database import DatabaseManager
from .repositories import QueryRepository
from .academic_search.providers import (
    AcademicSearchProvider, ArxivProvider, CrossrefProvider, OpenAlexProvider, SemanticScholarProvider,
)
from .generation import LLMClient
from .retrieval import CrossEncoderReranker, DenseEncoder
from .repositories import DocumentRepository, EmbeddingCacheRepository, PaperIndexRepository
from .services import (AcademicSearchService, AnswerService, DashboardService, DocumentService,
                       EvidenceRankingService, HealthService, QueryService, ReadingListService)


@dataclass(frozen=True)
class Container:
    db: DatabaseManager
    health: HealthService
    queries: QueryService
    dashboard: DashboardService
    search: AcademicSearchService
    reading_list: ReadingListService
    documents: DocumentService
    answers: AnswerService


def build_container(config: Config, db: DatabaseManager,
                    providers: list[AcademicSearchProvider] | None = None,
                    encoder: DenseEncoder | None = None,
                    reranker: CrossEncoderReranker | None = None,
                    llm: LLMClient | None = None) -> Container:
    """`providers`, `encoder`, `reranker` and `llm` can be injected (tests use offline fakes)."""
    query_service = QueryService(QueryRepository(db))
    if providers is None:
        providers = [
            OpenAlexProvider(mailto=config.OPENALEX_MAILTO),
            ArxivProvider(),
            SemanticScholarProvider(api_key=config.SEMANTIC_SCHOLAR_API_KEY),
            CrossrefProvider(mailto=config.CROSSREF_MAILTO),
        ]
    encoder = encoder or DenseEncoder(config.EMBEDDING_MODEL)
    if getattr(encoder, "cache", None) is None and hasattr(encoder, "set_cache"):
        encoder.set_cache(EmbeddingCacheRepository(db))
    reranker = reranker or CrossEncoderReranker(config.RERANKER_MODEL)
    ranking = EvidenceRankingService(
        encoder,
        rrf_k=config.RRF_K,
        reranker=reranker,
        max_rerank_candidates=config.MAX_RERANK_CANDIDATES,
    )
    paper_repository = PaperIndexRepository(db)
    reading_list = ReadingListService(paper_repository, ranking)
    search = AcademicSearchService(
        providers, ranking, query_service, reading_list, per_source_limit=config.SEARCH_PER_SOURCE_LIMIT
    )
    documents = DocumentService(DocumentRepository(db), config.UPLOAD_DIR, max_pages=config.MAX_PDF_PAGES,
                                encoder=encoder)
    llm = llm or LLMClient(config.LLM_PROVIDER, model=config.LLM_MODEL, timeout=config.LLM_TIMEOUT_SECONDS)
    answers = AnswerService(reading_list, search, llm, top_k=config.ANSWER_TOP_K)
    return Container(
        db=db,
        health=HealthService(db, config.APP_NAME, config.APP_VERSION),
        queries=query_service,
        dashboard=DashboardService(query_service, config.LLM_PROVIDER, config.credential_status,
                                   semantic_available=encoder.available),
        search=search,
        reading_list=reading_list,
        documents=documents,
        answers=answers,
    )
