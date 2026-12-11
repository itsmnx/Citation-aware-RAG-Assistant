"""Semantic retrieval with a pretrained Sentence-Transformer (bi-encoder).

Similarity = cosine of the angle between query and passage vectors; with
L2-normalised vectors this is their dot product. The model loads on first use.
Install with: pip install -r requirements-semantic.txt
"""
import logging
import math
import threading

log = logging.getLogger(__name__)


class SemanticUnavailable(RuntimeError):
    """The sentence-transformers package or the model is not available."""


class DenseEncoder:
    def __init__(self, model_name: str, encode_fn=None, cache=None):
        self.model_name = model_name
        self._encode_fn = encode_fn  # injectable for tests: list[str] -> list[list[float]] (normalised)
        self._model = None
        self._lock = threading.Lock()
        self.cache = cache  # optional EmbeddingCacheRepository: passages are encoded once per model

    def set_cache(self, cache) -> None:
        self.cache = cache

    @staticmethod
    def package_installed() -> bool:
        try:
            import sentence_transformers  # noqa: F401
        except (ImportError, OSError, RuntimeError):
            return False
        return True

    def available(self) -> bool:
        return self._encode_fn is not None or self.package_installed()

    def _load(self):
        with self._lock:
            if self._model is None:
                try:
                    from sentence_transformers import SentenceTransformer
                except (ImportError, OSError, RuntimeError) as exc:
                    raise SemanticUnavailable("sentence-transformers is not installed") from exc
                log.info("Loading embedding model %s (first use downloads it)", self.model_name)
                try:
                    self._model = SentenceTransformer(self.model_name)
                except Exception as exc:  # network or model errors
                    raise SemanticUnavailable(f"could not load model {self.model_name}: {exc}") from exc
        return self._model

    def encode(self, texts: list[str]):
        if not texts:
            return []
        if self._encode_fn is not None:
            return self._encode_fn(texts)
        model = self._load()
        try:
            return model.encode(texts, normalize_embeddings=True, convert_to_numpy=True).tolist()
        except (OSError, RuntimeError, TypeError, ValueError) as exc:
            raise SemanticUnavailable(f"embedding inference failed: {exc}") from exc

    def encode_documents(self, documents: list[str]) -> list[list[float]]:
        """Passage vectors, read from the cache when present; new ones are stored."""
        if self.cache is None:
            return list(self.encode(documents))
        from ..repositories.embedding_cache_repository import text_key
        keys = [text_key(text) for text in documents]
        cached = self.cache.get_many(self.model_name, keys)
        missing = [i for i, key in enumerate(keys) if key not in cached]
        if missing:
            unique_missing = list(dict.fromkeys(keys[i] for i in missing))
            text_by_key = {keys[i]: documents[i] for i in missing}
            new_vectors = self.encode([text_by_key[key] for key in unique_missing])
            if len(new_vectors) != len(unique_missing):
                raise SemanticUnavailable("encoder returned an invalid number of vectors")
            fresh = {key: [float(x) for x in vec] for key, vec in zip(unique_missing, new_vectors)}
            self.cache.put_many(self.model_name, fresh)
            cached.update(fresh)
        return [cached[key] for key in keys]

    def similarities(self, query: str, documents: list[str]) -> list[float]:
        if not documents:
            return []
        query_vectors = self.encode([query])
        if len(query_vectors) != 1 or not len(query_vectors[0]):
            raise SemanticUnavailable("encoder returned an invalid query vector")
        q = query_vectors[0]
        vectors = self.encode_documents(documents)
        if len(vectors) != len(documents):
            raise SemanticUnavailable("encoder returned an invalid number of vectors")
        scores = []
        for vector in vectors:
            if len(vector) != len(q):
                raise SemanticUnavailable("encoder returned vectors with inconsistent dimensions")
            try:
                score = sum(float(a) * float(b) for a, b in zip(q, vector))
            except (TypeError, ValueError, OverflowError) as exc:
                raise SemanticUnavailable("encoder returned invalid vector values") from exc
            if not math.isfinite(score):
                raise SemanticUnavailable("encoder returned a non-finite similarity score")
            scores.append(score)
        return scores
