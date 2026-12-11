from ..models import ResearchQuery
from .base import BaseRepository


class QueryRepository(BaseRepository[ResearchQuery]):
    table = "queries"

    def _to_model(self, row) -> ResearchQuery:
        return ResearchQuery(id=row["id"], text=row["text"], created_at=row["created_at"])

    def create(self, text: str) -> ResearchQuery:
        with self.db.get_session() as conn:
            cursor = conn.execute("INSERT INTO queries (text) VALUES (?)", (text,))
            row = conn.execute("SELECT * FROM queries WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return self._to_model(row)

    def recent(self, limit: int) -> list[ResearchQuery]:
        with self.db.get_session() as conn:
            rows = conn.execute("SELECT * FROM queries ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [self._to_model(r) for r in rows]
