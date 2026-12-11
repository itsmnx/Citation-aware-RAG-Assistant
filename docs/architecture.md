# Architecture

## Layers

```mermaid
flowchart TD
    User([User])

    subgraph P["Presentation layer - React"]
        UI["Pages and layouts"]
        Comp["Reusable components"]
        Client["API client - Axios (services/api.js)"]
    end

    subgraph A["Application layer - Flask"]
        Routes["Routes /api/v1"]
        Ctrl["Controllers"]
        Val["Validation and error handling"]
        Svc["Application services"]
    end

    subgraph D["Domain modules"]
        Search["Academic search (P2: OpenAlex + arXiv + Semantic Scholar + Crossref)"]
        Docs["Document processing (P3)"]
        Retr["Abstract retrieval (P4: chunks, index, BM25, semantic, RRF, reranker)"]
        Rag["RAG engine (P5)"]
        Verify["Citation verification (P6)"]
    end

    subgraph I["Infrastructure layer"]
        Repo["Repositories"]
        DBM["DatabaseManager"]
        DB[("SQLite / PostgreSQL")]
        Ext["External academic APIs"]
        LLM["LLM provider (P5)"]
        Files["File storage (P3)"]
    end

    User --> UI --> Comp
    UI --> Client -->|HTTP JSON| Routes --> Ctrl --> Val
    Ctrl --> Svc --> Repo --> DBM --> DB
    Svc --> Search & Retr
    Svc -.-> Docs & Rag & Verify
    Search --> Ext
    Rag -.-> LLM
    Docs -.-> Files

    classDef future stroke-dasharray: 4 3
    class Docs,Rag,Verify,LLM,Files future
```

Dashed boxes are **not implemented**; they show where later phases attach. `POST
/api/v1/search` calls four academic providers through `academic_search/providers`, merges
duplicates, stores abstracts in the SQLite index, and ranks their chunks.
`POST /api/v1/retrieve` searches the persistent abstract index. Semantic ranking and
cross-encoder reranking use optional, lazily loaded Sentence-Transformer models.

## Responsibilities

| Layer | Module | Does | Must not |
|---|---|---|---|
| Presentation | `pages/`, `layouts/`, `components/` | Render state, collect input | Call Axios directly, hold credentials |
| Presentation | `services/api.js` | Every HTTP call; turns failures into readable messages | Contain UI |
| Application | `routes/v1.py` | Map URLs to controller functions | Contain logic |
| Application | `controllers/` | Parse and validate the request, call one service, shape the response | Run SQL, call external APIs, hold business rules |
| Application | `services/` | Application logic (health, query history, dashboard) | Know about HTTP or SQL |
| Infrastructure | `repositories/` | All SQL; map rows to models | Be called by controllers |
| Infrastructure | `database/manager.py` | Connections, transactions, migrations | Know about tables' meaning |
| Cross-cutting | `config/`, `utils/errors.py`, `utils/validation.py`, `utils/logging.py` | Settings, uniform errors, input checks, logging | |
| Wiring | `container.py` | Builds repositories and services and injects dependencies | |

Rule: the frontend never talks to the database and never sees an API key. Everything goes
through the backend.

## Principles and where they show up

| Principle | In this codebase |
|---|---|
| Single responsibility | Controller, service, repository and database manager are separate classes with one job each |
| Open/closed | A new API version is a new routes module; a new entity is a new `BaseRepository` subclass |
| Dependency inversion / injection | `create_app(config, db)` accepts its dependencies; `container.py` passes the database to repositories and repositories to services. The 503 health test injects a broken database this way |
| DRY | One Axios client, one error format, one validation module, one `useApi` hook |
| KISS | Plain `sqlite3` and SQL files instead of an ORM and migration framework |
| YAGNI | No auth or dependencies for phases not yet implemented |
| Fail fast | `Config.validate()` stops start-up on a bad setting; controllers reject bad input before any service call |
| Testability | In-memory database per test; services and repositories are testable without Flask |

## Extension points for later phases

| Phase | Add | Touches existing code? |
|---|---|---|
| 2 | Four provider classes, de-duplication, reading list and search routes | Implemented |
| 3 | Document service, file storage adapter, `DocumentRepository`, `ChunkRepository`, migration `003` | Same |
| 4 | Abstract chunking, persistent index, BM25, dense, fusion and optional reranker | Implemented |
| 5 | LLM provider interface with one class per provider, RAG service | Same |
| 6 | Verification service with a replaceable verifier | Same |

Example Phase 2 chain:
`SearchController -> AcademicSearchService -> AcademicSearchProvider -> academic API`.
Saved papers and search-result abstracts share the persistent paper index; removing a paper
from the reading list does not remove its indexed abstract.

## Decisions

| Decision | Reason | Trade-off |
|---|---|---|
| Controllers as functions, bound in `routes/v1.py` | Thin and easy to read; URL table in one place | No controller base class |
| Hand-written container instead of a DI library | Six lines of wiring; nothing to learn | Wiring is manual |
| `sqlite3` + numbered SQL migrations | Zero extra dependencies; schema history is visible | No auto-generated migrations or downgrade; revisit with PostgreSQL |
| `DATABASE_URL` setting | Same variable will carry a PostgreSQL URL later | Only `sqlite:///` accepted now |
| Health returns 503 when the database is down | Monitors and the UI can tell "up but broken" from "up" | Client must accept 503 as a valid answer |
| Vite dev proxy for `/api` | No backend URL in frontend code | A production deployment needs its own reverse proxy |
| `.env` at project root | One place for all settings | Backend reads a file outside its folder |
