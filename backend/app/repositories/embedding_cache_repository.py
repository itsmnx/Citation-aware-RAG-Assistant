"""Stores passage embeddings so each passage is encoded once per model.

The experiments encoded each corpus once and reused the vectors; the app does
the same. Vectors are float32 bytes keyed by (model, sha256 of the text).
"""
import hashlib
from array import array

from .base import BaseRepository


def text_key(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class EmbeddingCacheRepository(BaseRepository[dict]):
    table = "chunk_embeddings"

    def _to_model(self, row) -> dict:
        return dict(row)

    def get_many(self, model: str, keys: list[str]) -> dict[str, list[float]]:
        found: dict[str, list[float]] = {}
        unique = list(dict.fromkeys(keys))
        with self.db.get_session() as conn:
            for start in range(0, len(unique), 500):
                batch = unique[start:start + 500]
                marks = ",".join("?" * len(batch))
                rows = conn.execute(
                    f"SELECT text_hash, vector FROM chunk_embeddings WHERE model = ? AND text_hash IN ({marks})",
                    [model, *batch],
                ).fetchall()
                for row in rows:
                    vector = array("f")
                    vector.frombytes(row["vector"])
                    found[row["text_hash"]] = vector.tolist()
        return found

    def put_many(self, model: str, items: dict[str, list[float]]) -> None:
        if not items:
            return
        with self.db.get_session() as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO chunk_embeddings (model, text_hash, dim, vector) VALUES (?, ?, ?, ?)",
                [(model, key, len(vec), array("f", vec).tobytes()) for key, vec in items.items()],
            )

    def count(self, model: str | None = None) -> int:
        with self.db.get_session() as conn:
            if model:
                return conn.execute("SELECT COUNT(*) FROM chunk_embeddings WHERE model = ?", (model,)).fetchone()[0]
            return conn.execute("SELECT COUNT(*) FROM chunk_embeddings").fetchone()[0]
