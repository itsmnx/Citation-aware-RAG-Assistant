"""Persistence for indexed paper abstracts and the user's reading list."""
import json

from ..academic_search.dedup import paper_identity
from ..models import Paper
from ..retrieval.chunking import chunk_text
from .base import BaseRepository


class PaperIndexRepository(BaseRepository[dict]):
    table = "papers"

    def _to_model(self, row) -> dict:
        return {
            "id": row["id"],
            "identity_key": row["identity_key"],
            "saved_at": row["saved_at"],
            "paper": json.loads(row["paper_json"]),
        }

    @staticmethod
    def _merge_paper_json(existing: dict, incoming: dict) -> dict:
        merged = dict(existing)
        for field in ("doi", "year", "venue", "abstract", "url", "pdf_url"):
            old_value, new_value = merged.get(field), incoming.get(field)
            if field == "abstract" and new_value and len(new_value) > len(old_value or ""):
                merged[field] = new_value
            elif not old_value and new_value:
                merged[field] = new_value
        if not merged.get("authors") and incoming.get("authors"):
            merged["authors"] = incoming["authors"]
        merged["sources"] = sorted(set(merged.get("sources", [])) | set(incoming.get("sources", [])))
        if existing.get("content_level") != "full_text":
            merged["content_level"] = "abstract" if merged.get("abstract") else "metadata"
        return merged

    def _upsert(self, conn, paper: Paper) -> int:
        identity = paper_identity(paper)
        payload = paper.to_dict()
        conn.execute(
            "INSERT INTO papers (identity_key, title, paper_json) VALUES (?, ?, ?) "
            "ON CONFLICT(identity_key) DO NOTHING",
            (identity, paper.title, json.dumps(payload, ensure_ascii=False)),
        )
        row = conn.execute("SELECT id, paper_json FROM papers WHERE identity_key = ?", (identity,)).fetchone()
        payload = self._merge_paper_json(json.loads(row["paper_json"]), payload)
        paper_id = row["id"]
        conn.execute(
            "UPDATE papers SET title = ?, paper_json = ?, updated_at = datetime('now') WHERE id = ?",
            (payload["title"], json.dumps(payload, ensure_ascii=False), paper_id),
        )

        conn.execute("DELETE FROM paper_chunks WHERE paper_id = ?", (paper_id,))
        chunks = chunk_text(payload.get("abstract") or "")
        conn.executemany(
            "INSERT INTO paper_chunks (paper_id, chunk_index, content, start_offset, end_offset) "
            "VALUES (?, ?, ?, ?, ?)",
            [(paper_id, chunk.index, chunk.text, chunk.start_offset, chunk.end_offset) for chunk in chunks],
        )
        return paper_id

    def index(self, papers: list[Paper]) -> int:
        with self.db.get_session() as conn:
            for paper in papers:
                self._upsert(conn, paper)
        return len(papers)

    def save(self, paper: Paper) -> dict:
        with self.db.get_session() as conn:
            paper_id = self._upsert(conn, paper)
            conn.execute("UPDATE papers SET saved_at = datetime('now') WHERE id = ?", (paper_id,))
            row = conn.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)).fetchone()
        return self._to_model(row)

    def saved(self) -> list[dict]:
        with self.db.get_session() as conn:
            rows = conn.execute(
                "SELECT * FROM papers WHERE saved_at IS NOT NULL ORDER BY saved_at DESC, id DESC"
            ).fetchall()
        return [self._to_model(row) for row in rows]

    def unsave(self, paper_id: int) -> bool:
        with self.db.get_session() as conn:
            return conn.execute(
                "UPDATE papers SET saved_at = NULL WHERE id = ? AND saved_at IS NOT NULL",
                (paper_id,),
            ).rowcount > 0

    def chunks(self, limit: int = 5000, uploads_only: bool = False) -> list[dict]:
        where = "WHERE p.identity_key LIKE 'upload:%' " if uploads_only else ""
        with self.db.get_session() as conn:
            rows = conn.execute(
                "SELECT p.id AS paper_id, p.paper_json, c.chunk_index, c.content, "
                "c.start_offset, c.end_offset, c.page FROM paper_chunks c "
                "JOIN papers p ON p.id = c.paper_id " + where +
                "ORDER BY p.updated_at DESC, p.id DESC, c.chunk_index LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {
                "paper_id": row["paper_id"],
                "paper": json.loads(row["paper_json"]),
                "chunk_index": row["chunk_index"],
                "text": row["content"],
                "start_offset": row["start_offset"],
                "end_offset": row["end_offset"],
                "page": row["page"],
            }
            for row in rows
        ]

    def index_stats(self) -> dict:
        with self.db.get_session() as conn:
            papers = conn.execute("SELECT COUNT(*) FROM papers").fetchone()[0]
            chunks = conn.execute("SELECT COUNT(*) FROM paper_chunks").fetchone()[0]
        return {"papers": papers, "chunks": chunks}
