"""Base class for repositories. Repositories are the only layer that issues SQL."""
from abc import ABC, abstractmethod
from typing import Generic, Optional, TypeVar

from ..database import DatabaseManager

T = TypeVar("T")


class BaseRepository(ABC, Generic[T]):
    table: str  # set by each subclass; a fixed identifier, never user input

    def __init__(self, db: DatabaseManager):
        self.db = db

    @abstractmethod
    def _to_model(self, row) -> T:
        """Map a database row to a domain model."""

    def get_by_id(self, entity_id: int) -> Optional[T]:
        with self.db.get_session() as conn:
            row = conn.execute(f"SELECT * FROM {self.table} WHERE id = ?", (entity_id,)).fetchone()
        return self._to_model(row) if row else None

    def delete(self, entity_id: int) -> bool:
        with self.db.get_session() as conn:
            return conn.execute(f"DELETE FROM {self.table} WHERE id = ?", (entity_id,)).rowcount > 0

    def count(self) -> int:
        with self.db.get_session() as conn:
            return conn.execute(f"SELECT COUNT(*) FROM {self.table}").fetchone()[0]
