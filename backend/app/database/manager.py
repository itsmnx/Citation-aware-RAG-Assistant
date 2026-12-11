"""Single managed entry point to the database.

Repositories receive a DatabaseManager and ask it for a session; nothing else
in the application opens connections. Swapping SQLite for PostgreSQL later
means changing this module and the SQL in the repositories only.
"""
import logging
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

log = logging.getLogger(__name__)


class DatabaseManager:
    def __init__(self, path: str, migrations_dir: Path):
        self.path = path
        self.migrations_dir = Path(migrations_dir)
        self._lock = threading.Lock()
        self._shared = None  # one shared connection keeps ':memory:' alive

    # -- lifecycle ---------------------------------------------------------
    def initialize(self) -> list[str]:
        """Create the database if needed and apply pending migrations.
        Returns the names of the migrations applied in this call."""
        if self.path == ":memory:":
            self._shared = self._open()
        else:
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        return self._migrate()

    def close(self) -> None:
        if self._shared is not None:
            self._shared.close()
            self._shared = None

    # -- sessions ----------------------------------------------------------
    def _open(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @contextmanager
    def get_session(self):
        """Yield a connection inside a transaction: commit on success,
        roll back on any exception."""
        if self._shared is not None:
            with self._lock:
                try:
                    yield self._shared
                    self._shared.commit()
                except Exception:
                    self._shared.rollback()
                    raise
            return
        conn = self._open()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def is_connected(self) -> bool:
        try:
            with self.get_session() as conn:
                conn.execute("SELECT 1").fetchone()
            return True
        except sqlite3.Error:
            log.exception("Database connectivity check failed")
            return False

    # -- migrations --------------------------------------------------------
    def _migrate(self) -> list[str]:
        applied_now = []
        with self.get_session() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "name TEXT PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT (datetime('now')))"
            )
            done = {r["name"] for r in conn.execute("SELECT name FROM schema_migrations")}
        for script in sorted(self.migrations_dir.glob("*.sql")):
            if script.name in done:
                continue
            with self.get_session() as conn:
                for statement in script.read_text(encoding="utf-8").split(";"):
                    if statement.strip():
                        conn.execute(statement)
                conn.execute("INSERT INTO schema_migrations (name) VALUES (?)", (script.name,))
            applied_now.append(script.name)
            log.info("Applied migration %s", script.name)
        return applied_now

    def applied_migrations(self) -> list[str]:
        with self.get_session() as conn:
            return [r["name"] for r in conn.execute("SELECT name FROM schema_migrations ORDER BY name")]
