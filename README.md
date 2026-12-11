# AI-Powered Citation-Aware Research Assistant

Final-year B.Tech major project. **Current state: Phases 1–5 are implemented; Phase 6 (claim verification) is next.**
The app searches OpenAlex, arXiv, Semantic Scholar and Crossref, merges duplicate papers,
keeps a reading list, accepts uploaded PDFs, indexes abstract and full-text passages for
BM25, semantic, hybrid-RRF and cross-encoder ranking, and writes answers that cite a
passage after every sentence. Claim verification is not built yet, and the UI says so.

| Phase | Scope | Status |
|---|---|---|
| 1 | System foundation: architecture, database, API structure, React + Flask | Implemented |
| 2 | Academic paper discovery | Implemented: OpenAlex, arXiv, Semantic Scholar, Crossref, de-duplication, persistent reading list |
| 3 | Document processing | Implemented: PDF upload, text extraction (pypdf), page-numbered chunks, PDF Library page. No OCR for scanned PDFs |
| 4 | Retrieval engine | Implemented over abstracts and PDFs: chunking, persistent index, BM25, BGE-small embeddings (cached), RRF, cross-encoder top 20 |
| 5 | RAG pipeline | Implemented: Research Assistant page, Groq / Gemini / OpenAI, [P1] citations checked per sentence, evidence check and abstention |
| 6 | Citation verification | Pending |
| 7 | Research tools | Pending |
| 8 | Research evaluation | Pending |
| 9 | Finalization | Pending |

## Design decisions taken from the experiments

The experiments in `experiments/` (results in `experiments/results/ALL_RESULTS.md`, reported in the
IEEE paper, Section VI) set these defaults:

| Experiment result | Paper | Setting in the app |
|---|---|---|
| BGE-small was the best dense model on both datasets; SPECTER the worst | Table VIII (E1b) | `EMBEDDING_MODEL=BAAI/bge-small-en-v1.5` |
| Hybrid (BM25 + dense, RRF) is a safe default; k barely matters | Tables V–VI, VI-C | Hybrid kept, `RRF_K=60` |
| A 512-token input gave no gain over 256 | VI-C | Short chunks (180 words, 30 overlap) for abstracts and PDF pages |
| Reranking the top 20 helped on both datasets and never hurt; 50 was worse | Table IX (E2) | `MAX_RERANK_CANDIDATES=20` |
| The BGE reranker is more accurate but about 6× slower on a CPU | Table IX (E2) | MS MARCO reranker by default; `RERANKER_MODEL=BAAI/bge-reranker-base` for accuracy |
| The learned router's gain was not significant | Table X (E5) | Not used in the pipeline |
| Retrieval returns the same evidence for a claim and its negation; similarity cannot detect contradiction | VI-B, Table XI (E3) | Every answer sentence must cite a passage; sentence-level NLI verification is Phase 6 |
| The corpus is encoded once in the experiments | VI-C | Passage embeddings are cached in the database (`chunk_embeddings`) |

## Requirements

Python 3.10+ and Node.js 18+.

## Run (Windows PowerShell)

Backend, first terminal:

```powershell
copy .env.example .env
cd backend
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -r requirements-semantic.txt   # optional; enables semantic, hybrid and cross-encoder ranking
python run.py
```

`requirements-semantic.txt` installs sentence-transformers and PyTorch (CPU), a large
download. Without it, paper search, abstract indexing, reading-list functions and BM25
still work; semantic and cross-encoder reranking report that they are unavailable. The
embedding and reranker models download on first use. A Semantic Scholar API key is optional
but can improve its rate limits; set `SEMANTIC_SCHOLAR_API_KEY` in `.env`.

Frontend, second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The API is at http://127.0.0.1:5000/api/v1. The SQLite file is
created at `backend/instance/research_assistant.db` on first start. OpenAlex, arXiv and
Crossref are used without API keys; Semantic Scholar also works without a key but may rate
limit more strictly. Live paper discovery needs an internet connection.
On macOS/Linux use `cp` and `source venv/bin/activate`.

## Test

```powershell
cd backend
python -m pytest -q                 # 63 backend tests, offline fakes; no internet
cd ..\frontend
npm test                            # 23 frontend tests
npm run build                       # production build
```

## API v1

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/health` | Application and database status (200 healthy, 503 unhealthy) |
| GET | `/api/v1/status` | Phase status; which credentials are set (booleans only) |
| GET | `/api/v1/dashboard` | Query count and recent queries |
| GET | `/api/v1/queries?limit=10` | Query history |
| POST | `/api/v1/queries` `{"text": "..."}` | Record a research question without searching |
| POST | `/api/v1/search` `{"query": "...", "limit": 15}` | Search four providers, merge duplicates, index abstracts and rank search results |
| POST | `/api/v1/retrieve` `{"query": "...", "limit": 20}` | Retrieve/rank chunks in the persistent abstract index |
| GET | `/api/v1/reading-list` | List saved papers |
| POST | `/api/v1/reading-list` `{"paper": {...}}` | Save a paper (idempotent by DOI, otherwise title + year) |
| DELETE | `/api/v1/reading-list/<id>` | Remove a paper from the reading list (keeps it indexed) |
| DELETE | `/api/v1/queries/<id>` | Remove a query |
| GET | `/api/v1/documents` | List uploaded PDFs |
| POST | `/api/v1/documents` (multipart: `file`, optional `title`) | Upload a PDF: extract text, chunk by page, index (same file twice returns the existing one) |
| DELETE | `/api/v1/documents/<id>` | Delete a PDF, its passages and the stored file |
| POST | `/api/v1/answer` `{"question": "...", "scope": "all"\|"documents", "search_sources": true, "top_k": 6}` | Retrieve, rank and answer with a `[P1]` citation per sentence, or abstain |
| GET | `/api/v1/answer/status` | LLM provider and model, whether its key is set (boolean only) |

```json
{ "status": "healthy", "application": "Research Assistant API", "database": "connected", "version": "0.2.0" }
```

Errors always look like `{"error": {"code": "validation_error", "message": "..."}}`.

## Structure

```
backend/
  run.py
  migrations/001_initial.sql, 002_paper_index.sql, 003_documents_and_embeddings.sql
  app/
    __init__.py        application factory (create_app)
    container.py       dependency wiring (composition root)
    config/            centralised settings, validated at start-up
    routes/            URL table for /api/v1
    controllers/       thin HTTP handlers
    services/          application logic (search, evidence ranking, documents, answers, health, dashboard)
    documents/         PDF text extraction (pypdf)
    generation/        LLM client (Groq / Gemini / OpenAI), prompt and citation parser
    academic_search/   OpenAlex, arXiv, Semantic Scholar, Crossref, de-duplication
    retrieval/         chunking, BM25, semantic encoder, RRF, optional cross-encoder
    repositories/      all SQL (queries, indexed passages, reading list, documents, embedding cache)
    database/          DatabaseManager: sessions, transactions, migrations
    models/            domain objects
    utils/             error handling, validation, logging
  tests/
frontend/
  src/
    services/api.js    the only module that calls the backend (Axios)
    context/           theme, shared health check
    hooks/  layouts/  components/  pages/  utils/  styles/
experiments/           retrieval_baselines.py: BM25 vs semantic vs hybrid on SciFact (see its README)
docs/
  architecture.md  phase-1-plan.md  class-diagram.md  sequence-diagram.md  database-design.md
  screenshots/
```

## Known limitations

- Full text is available only for PDFs the user uploads; papers found through search are indexed by abstract. Scanned PDFs (no text layer) are rejected: OCR is not implemented.
- Citations are checked for format (every sentence cites an existing passage), not for support. Claim verification is Phase 6.
- The evidence check before answering (abstain when no passage shares a content word with the question) is a heuristic that has not been evaluated yet (RQ4).
- The first question after a large upload or many searches is slower while new passages are embedded; later questions reuse the cached vectors.
- Many OpenAlex records have no abstract (publisher restrictions); they are shown but not ranked.
- The cross-encoder reranker and semantic ranking require the optional `requirements-semantic.txt` dependencies and model downloads; BM25 remains available without them.
- Provider tests use hand-written samples in the APIs' documented formats; live behaviour must be checked by running a real search.
- Assistant, PDF Library, Paper Analysis and Research Insights are navigation placeholders.
- No authentication (single local user).
- SQLite only. `DATABASE_URL` rejects other schemes until PostgreSQL support is written.
- Migrations are forward-only SQL files; there is no downgrade.
- The health check runs once per page load, not continuously.
