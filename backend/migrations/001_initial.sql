-- Phase 1: only the table the foundation actually uses.
-- Tables for papers, documents, chunks, citations and retrieval results are
-- added by later migrations (see docs/database-design.md).
CREATE TABLE queries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    text        TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
