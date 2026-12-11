"""Single list of what is and is not implemented. Served by /status and shown
in the UI, so unfinished features are never presented as working."""

FEATURES = [
    {"phase": 1, "name": "System foundation: architecture, database, API, React + Flask", "status": "implemented"},
    {"phase": 2, "name": "Academic paper discovery (OpenAlex, arXiv, Semantic Scholar, Crossref and reading list)", "status": "implemented"},
    {"phase": 3, "name": "Document processing (PDF upload, text extraction, page-numbered chunks; no OCR)", "status": "implemented"},
    {"phase": 4, "name": "Retrieval over abstracts and PDFs (BM25, BGE-small embeddings with cache, RRF, cross-encoder top 20)", "status": "implemented"},
    {"phase": 5, "name": "RAG answers with [P1] passage citations (Groq / Gemini / OpenAI)", "status": "implemented"},
    {"phase": 6, "name": "Citation verification", "status": "pending"},
    {"phase": 7, "name": "Research tools", "status": "pending"},
    {"phase": 8, "name": "Research evaluation", "status": "pending"},
    {"phase": 9, "name": "Finalization", "status": "pending"},
]
