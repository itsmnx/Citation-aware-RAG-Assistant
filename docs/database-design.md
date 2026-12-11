# Database design

## Implemented in Phases 1, 2 and 4

Migrations `001_initial.sql` and `002_paper_index.sql` are applied once by
`DatabaseManager.initialize()`.

```mermaid
erDiagram
    QUERIES {
        int id PK
        text text "research question, 1-1000 chars"
        datetime created_at "UTC"
    }
    PAPERS {
        int id PK
        string identity_key UK "normalised DOI or title/year/source"
        string title
        text paper_json "normalised provider metadata"
        datetime saved_at "UTC, nullable reading-list marker"
        datetime indexed_at
        datetime updated_at
    }
    PAPER_CHUNKS {
        int id PK
        int paper_id FK
        int chunk_index
        text content "abstract passage"
        int start_offset "character offset in abstract"
        int end_offset "character offset in abstract"
    }
    SCHEMA_MIGRATIONS {
        text name PK "migration file name"
        datetime applied_at
    }
    PAPERS ||--o{ PAPER_CHUNKS : indexed_as
```

`saved_at` marks membership in the reading list. Unsaving a paper preserves its indexed
abstract. Chunk offsets refer to the original abstract text. Chunking uses overlapping
word windows; no PDF/full-text data is indexed in this phase.

## Forward-looking entities (not implemented)

Entities expected in later phases. Each arrives as its own numbered migration when the
phase that needs it is built; names and columns may still change.

```mermaid
erDiagram
    USERS ||--o{ DOCUMENTS : uploads
    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : contains
    QUERIES ||--o{ RETRIEVAL_RESULTS : produces
    DOCUMENT_CHUNKS ||--o{ RETRIEVAL_RESULTS : "ranked in"
    QUERIES ||--o{ ANSWERS : has
    ANSWERS ||--o{ CLAIMS : "split into"
    CLAIMS }o--o| CHUNKS : cites

    USERS {
        int id PK
        string email
        string password_hash
        datetime created_at
    }
    DOCUMENTS {
        int id PK
        int user_id FK
        string filename
        string storage_path
        string status
        datetime created_at
    }
    DOCUMENT_CHUNKS {
        int id PK
        int document_id FK
        int page_number
        string content_level
        text content
    }
    RETRIEVAL_RESULTS {
        int id PK
        int query_id FK
        int chunk_id FK
        string method "bm25, dense, rrf or rerank"
        int rank
        float score
    }
    ANSWERS {
        int id PK
        int query_id FK
        text content
    }
    CLAIMS {
        int id PK
        int answer_id FK
        int chunk_id FK
        text claim
        string status "supported, partially_supported, unsupported or contradicted"
    }
```

| Entity | Phase | Notes |
|---|---|---|
| PAPERS, PAPER_CHUNKS | 2 and 4 | Normalised metadata and persisted abstract chunks; DOI, then exact normalised title/year |
| DOCUMENTS, document chunks | 3 | PDF-derived chunks keep page number and content level so evidence stays traceable |
| RETRIEVAL_RESULTS | 8 | Evaluation results may be persisted when evaluation is implemented |
| ANSWERS, CLAIMS | 5-6 | One row per verified claim |
| USERS | Only if authentication is added | Not planned for Phase 1; `user_id` on DOCUMENTS would be nullable until then |

## Conventions

- Timestamps are UTC text (`datetime('now')`), converted to local time in the browser.
- Foreign keys are enforced (`PRAGMA foreign_keys = ON` on every connection).
- All SQL lives in `app/repositories/` and `migrations/`.
- Moving to PostgreSQL means a new driver in `DatabaseManager`, `?` placeholders changed to
  `%s`, and `AUTOINCREMENT` / `datetime('now')` replaced in migrations.
