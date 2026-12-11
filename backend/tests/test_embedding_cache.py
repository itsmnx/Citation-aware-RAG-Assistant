from app.database import DatabaseManager
from app.config.settings import BACKEND_DIR
from app.repositories import EmbeddingCacheRepository
from app.retrieval import DenseEncoder


def test_passages_are_encoded_once_and_reused():
    db = DatabaseManager(":memory:", BACKEND_DIR / "migrations")
    db.initialize()
    calls = []

    def encode(texts):
        calls.append(list(texts))
        return [[1.0, float(len(t))] for t in texts]

    encoder = DenseEncoder("fake-model", encode_fn=encode, cache=EmbeddingCacheRepository(db))
    docs = ["alpha passage", "beta", "alpha passage"]
    first = encoder.similarities("query", docs)
    second = encoder.similarities("other query", docs)
    assert len(first) == len(second) == 3
    passage_batches = [batch for batch in calls if batch not in (["query"], ["other query"])]
    assert passage_batches == [["alpha passage", "beta"]]  # duplicates encoded once, second call fully cached
    assert EmbeddingCacheRepository(db).count("fake-model") == 2
    assert EmbeddingCacheRepository(db).count("another-model") == 0
