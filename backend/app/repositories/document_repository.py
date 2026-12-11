"""Uploaded documents. Each document is also a row in `papers` (source 'upload',
content_level 'full_text') with page-numbered chunks, so the same retrieval
code ranks abstracts and full texts together."""
import json

from ..retrieval.chunking import chunk_text
from .base import BaseRepository


class DocumentRepository(BaseRepository[dict]):
    table = "documents"

    def _to_model(self, row) -> dict:
        data = dict(row)
        if "paper_json" in data:
            data["paper"] = json.loads(data.pop("paper_json"))
        return data

    def find_by_hash(self, sha256: str) -> dict | None:
        with self.db.get_session() as conn:
            row = conn.execute(
                "SELECT d.*, p.paper_json, "
                "(SELECT COUNT(*) FROM paper_chunks c WHERE c.paper_id = d.paper_id) AS chunk_count "
                "FROM documents d JOIN papers p ON p.id = d.paper_id WHERE d.sha256 = ?",
                (sha256,),
            ).fetchone()
        return self._to_model(row) if row else None

    def create(self, *, sha256: str, filename: str, stored_path: str, size_bytes: int,
               paper: dict, pages: list[str], chunk_size: int = 180, overlap: int = 30) -> dict:
        with self.db.get_session() as conn:
            cursor = conn.execute(
                "INSERT INTO papers (identity_key, title, paper_json) VALUES (?, ?, ?)",
                (f"upload:{sha256}", paper["title"], json.dumps(paper, ensure_ascii=False)),
            )
            paper_id = cursor.lastrowid
            rows, index = [], 0
            for page_number, page_text in enumerate(pages, start=1):
                for chunk in chunk_text(page_text, chunk_size=chunk_size, overlap=overlap):
                    rows.append((paper_id, index, chunk.text, chunk.start_offset, chunk.end_offset, page_number))
                    index += 1
            conn.executemany(
                "INSERT INTO paper_chunks (paper_id, chunk_index, content, start_offset, end_offset, page) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                rows,
            )
            conn.execute(
                "INSERT INTO documents (paper_id, filename, sha256, page_count, size_bytes, stored_path) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (paper_id, filename, sha256, len(pages), size_bytes, stored_path),
            )
        return self.find_by_hash(sha256)

    def all_documents(self) -> list[dict]:
        with self.db.get_session() as conn:
            rows = conn.execute(
                "SELECT d.*, p.paper_json, "
                "(SELECT COUNT(*) FROM paper_chunks c WHERE c.paper_id = d.paper_id) AS chunk_count "
                "FROM documents d JOIN papers p ON p.id = d.paper_id ORDER BY d.created_at DESC, d.id DESC"
            ).fetchall()
        return [self._to_model(row) for row in rows]

    def chunk_texts(self, document_id: int) -> list[str]:
        with self.db.get_session() as conn:
            rows = conn.execute(
                "SELECT c.content FROM paper_chunks c JOIN documents d ON d.paper_id = c.paper_id "
                "WHERE d.id = ? ORDER BY c.chunk_index",
                (document_id,),
            ).fetchall()
        return [row["content"] for row in rows]

    def remove(self, document_id: int) -> dict | None:
        """Delete the document, its paper row and its chunks. Returns the deleted row."""
        with self.db.get_session() as conn:
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
            if row is None:
                return None
            conn.execute("DELETE FROM paper_chunks WHERE paper_id = ?", (row["paper_id"],))
            conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
            conn.execute("DELETE FROM papers WHERE id = ?", (row["paper_id"],))
        return dict(row)
