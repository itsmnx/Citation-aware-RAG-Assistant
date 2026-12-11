"""Optional cross-encoder reranking for a bounded set of candidate passages."""
import logging
import math
import threading

log = logging.getLogger(__name__)


class RerankerUnavailable(RuntimeError):
    """Raised when the optional reranker package or model cannot be used."""


class CrossEncoderReranker:
    def __init__(self, model_name: str, score_fn=None):
        self.model_name = model_name
        self._score_fn = score_fn
        self._model = None
        self._lock = threading.Lock()

    @staticmethod
    def package_installed() -> bool:
        try:
            import sentence_transformers  # noqa: F401
        except (ImportError, OSError, RuntimeError):
            return False
        return True

    def available(self) -> bool:
        return self._score_fn is not None or self.package_installed()

    def _load(self):
        with self._lock:
            if self._model is None:
                try:
                    from sentence_transformers import CrossEncoder
                except (ImportError, OSError, RuntimeError) as exc:
                    raise RerankerUnavailable("sentence-transformers is not installed") from exc
                log.info("Loading reranker %s (first use downloads it)", self.model_name)
                try:
                    self._model = CrossEncoder(self.model_name)
                except Exception as exc:
                    raise RerankerUnavailable(f"could not load reranker {self.model_name}: {exc}") from exc
        return self._model

    def scores(self, query: str, documents: list[str]) -> list[float]:
        if not documents:
            return []
        if self._score_fn is not None:
            values = self._score_fn(query, documents)
        else:
            try:
                values = self._load().predict([(query, document) for document in documents])
            except (OSError, RuntimeError, TypeError, ValueError) as exc:
                raise RerankerUnavailable(f"reranker inference failed: {exc}") from exc
        try:
            scores = [float(value) for value in values]
        except (TypeError, ValueError) as exc:
            raise RerankerUnavailable("reranker returned invalid scores") from exc
        if len(scores) != len(documents):
            raise RerankerUnavailable("reranker returned an unexpected number of scores")
        if not all(math.isfinite(score) for score in scores):
            raise RerankerUnavailable("reranker returned a non-finite score")
        return scores
