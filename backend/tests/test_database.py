import sqlite3
from pathlib import Path

import pytest

from app.database import DatabaseManager
from app.repositories import QueryRepository

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"


@pytest.fixture()
def db():
    manager = DatabaseManager(":memory:", MIGRATIONS)
    manager.initialize()
    yield manager
    manager.close()


def test_migrations_apply_once(db):
    assert db.applied_migrations() == ["001_initial.sql", "002_paper_index.sql", "003_documents_and_embeddings.sql"]
    assert db._migrate() == []


def test_failed_transaction_rolls_back(db):
    with pytest.raises(sqlite3.IntegrityError):
        with db.get_session() as conn:
            conn.execute("INSERT INTO queries (text) VALUES ('kept?')")
            conn.execute("INSERT INTO queries (text) VALUES (NULL)")
    assert QueryRepository(db).count() == 0


def test_repository_crud(db):
    repo = QueryRepository(db)
    created = repo.create("dense retrieval")
    assert repo.get_by_id(created.id) == created
    assert repo.get_by_id(12345) is None
    assert repo.delete(created.id) is True
    assert repo.delete(created.id) is False


def test_file_database_is_created_and_reopened(tmp_path):
    path = tmp_path / "nested" / "app.db"
    first = DatabaseManager(str(path), MIGRATIONS)
    assert first.initialize() == ["001_initial.sql", "002_paper_index.sql", "003_documents_and_embeddings.sql"]
    QueryRepository(first).create("persisted")

    second = DatabaseManager(str(path), MIGRATIONS)
    assert second.initialize() == []
    assert second.is_connected() and QueryRepository(second).count() == 1
