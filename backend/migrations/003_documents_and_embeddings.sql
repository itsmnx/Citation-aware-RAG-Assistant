ALTER TABLE paper_chunks ADD COLUMN page INTEGER;

CREATE TABLE documents (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_id        INTEGER NOT NULL UNIQUE REFERENCES papers(id) ON DELETE CASCADE,
    filename        TEXT NOT NULL,
    sha256          TEXT NOT NULL UNIQUE,
    page_count      INTEGER NOT NULL,
    size_bytes      INTEGER NOT NULL,
    stored_path     TEXT NOT NULL,
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE chunk_embeddings (
    model           TEXT NOT NULL,
    text_hash       TEXT NOT NULL,
    dim             INTEGER NOT NULL,
    vector          BLOB NOT NULL,
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (model, text_hash)
);
