CREATE TABLE papers (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    identity_key    TEXT NOT NULL UNIQUE,
    title           TEXT NOT NULL,
    paper_json      TEXT NOT NULL,
    saved_at        TEXT,
    indexed_at      TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX idx_papers_saved_at ON papers(saved_at);

CREATE TABLE paper_chunks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_id        INTEGER NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
    chunk_index     INTEGER NOT NULL,
    content         TEXT NOT NULL,
    start_offset    INTEGER NOT NULL,
    end_offset      INTEGER NOT NULL,
    UNIQUE (paper_id, chunk_index)
);

CREATE INDEX idx_paper_chunks_paper_id ON paper_chunks(paper_id);
