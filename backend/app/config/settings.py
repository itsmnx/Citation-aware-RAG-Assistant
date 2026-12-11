"""Centralised configuration. Every setting is read from the environment
(.env at the project root) in this one module."""
import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent
load_dotenv(PROJECT_ROOT / ".env")

SUPPORTED_LLM_PROVIDERS = ("groq", "gemini", "openai")
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
DEV_SECRET = "dev-only-secret"


class ConfigError(RuntimeError):
    """Raised at start-up when the configuration is invalid (fail fast)."""


def _present(name: str) -> bool:
    return bool(os.getenv(name, "").strip())


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be an integer.")


class Config:
    APP_NAME = "Research Assistant API"
    APP_VERSION = "0.2.0"
    API_PREFIX = "/api/v1"
    MAX_QUERY_LENGTH = 1000
    TESTING = False

    def __init__(self):
        self.ENV = os.getenv("FLASK_ENV", "development")
        self.DEBUG = self.ENV == "development"
        self.SECRET_KEY = os.getenv("SECRET_KEY", DEV_SECRET)
        self.DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///instance/research_assistant.db")
        self.CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
        self.LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
        self.LLM_PROVIDER = os.getenv("LLM_PROVIDER", "groq").lower()
        self.OPENALEX_MAILTO = os.getenv("OPENALEX_MAILTO", "").strip() or None
        self.CROSSREF_MAILTO = os.getenv("CROSSREF_MAILTO", "").strip() or None
        self.SEMANTIC_SCHOLAR_API_KEY = os.getenv("SEMANTIC_SCHOLAR_API_KEY", "").strip() or None
        # Defaults follow the paper's experiments: BGE-small was the best dense model (E1b, Table VIII)
        # and reranking the top 20 candidates beat larger pools (E2, Table IX).
        self.EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "").strip() or "BAAI/bge-small-en-v1.5"
        self.RERANKER_MODEL = os.getenv("RERANKER_MODEL", "").strip() or "cross-encoder/ms-marco-MiniLM-L-6-v2"
        self.SEARCH_PER_SOURCE_LIMIT = _int_env("SEARCH_PER_SOURCE_LIMIT", 15)
        self.RRF_K = _int_env("RRF_K", 60)
        self.MAX_RERANK_CANDIDATES = _int_env("MAX_RERANK_CANDIDATES", 20)
        # Answer generation (Phase 5). The key for the chosen provider is read from the environment only.
        self.LLM_MODEL = os.getenv("LLM_MODEL", "").strip() or None
        self.LLM_TIMEOUT_SECONDS = _int_env("LLM_TIMEOUT_SECONDS", 60)
        self.ANSWER_TOP_K = _int_env("ANSWER_TOP_K", 6)
        # Document processing (Phase 3).
        self.MAX_UPLOAD_MB = _int_env("MAX_UPLOAD_MB", 25)
        self.MAX_PDF_PAGES = _int_env("MAX_PDF_PAGES", 300)
        self.UPLOAD_DIR = os.getenv("UPLOAD_DIR", "").strip() or str(BACKEND_DIR / "instance" / "uploads")
        self.MAX_CONTENT_LENGTH = (self.MAX_UPLOAD_MB + 1) * 1024 * 1024

    def validate(self) -> None:
        if not self.DATABASE_URL.startswith("sqlite:///"):
            raise ConfigError("DATABASE_URL must start with 'sqlite:///' (PostgreSQL support is planned, not implemented).")
        if self.LOG_LEVEL not in LOG_LEVELS:
            raise ConfigError(f"LOG_LEVEL must be one of {', '.join(LOG_LEVELS)}.")
        if self.LLM_PROVIDER not in SUPPORTED_LLM_PROVIDERS:
            raise ConfigError(f"LLM_PROVIDER must be one of {', '.join(SUPPORTED_LLM_PROVIDERS)}.")
        if not 1 <= self.SEARCH_PER_SOURCE_LIMIT <= 25:
            raise ConfigError("SEARCH_PER_SOURCE_LIMIT must be between 1 and 25.")
        if self.RRF_K < 1:
            raise ConfigError("RRF_K must be a positive integer.")
        if not 1 <= self.MAX_RERANK_CANDIDATES <= 500:
            raise ConfigError("MAX_RERANK_CANDIDATES must be between 1 and 500.")
        if not 1 <= self.ANSWER_TOP_K <= 10:
            raise ConfigError("ANSWER_TOP_K must be between 1 and 10.")
        if not 5 <= self.LLM_TIMEOUT_SECONDS <= 300:
            raise ConfigError("LLM_TIMEOUT_SECONDS must be between 5 and 300.")
        if not 1 <= self.MAX_UPLOAD_MB <= 200:
            raise ConfigError("MAX_UPLOAD_MB must be between 1 and 200.")
        if not 1 <= self.MAX_PDF_PAGES <= 2000:
            raise ConfigError("MAX_PDF_PAGES must be between 1 and 2000.")
        if self.ENV == "production" and self.SECRET_KEY in ("", DEV_SECRET, "change-me"):
            raise ConfigError("SECRET_KEY must be set to a private value in production.")

    @property
    def database_path(self) -> str:
        """Filesystem path (or ':memory:') behind the sqlite URL."""
        raw = self.DATABASE_URL[len("sqlite:///"):]
        if raw == ":memory:" or Path(raw).is_absolute():
            return raw
        return str(BACKEND_DIR / raw)

    @staticmethod
    def credential_status() -> dict:
        """Which optional credentials are set. Booleans only: key values never
        leave the server."""
        return {
            "GROQ_API_KEY": _present("GROQ_API_KEY"),
            "GEMINI_API_KEY": _present("GEMINI_API_KEY"),
            "OPENAI_API_KEY": _present("OPENAI_API_KEY"),
            "SEMANTIC_SCHOLAR_API_KEY": _present("SEMANTIC_SCHOLAR_API_KEY"),
            "OPENALEX_MAILTO": _present("OPENALEX_MAILTO"),
            "CROSSREF_MAILTO": _present("CROSSREF_MAILTO"),
        }

    def as_flask_config(self) -> dict:
        return {k: getattr(self, k) for k in dir(self) if k.isupper()}


class TestingConfig(Config):
    __test__ = False  # not a pytest test class
    TESTING = True

    def __init__(self):
        super().__init__()
        self.ENV = "testing"
        self.DEBUG = False
        self.DATABASE_URL = "sqlite:///:memory:"
        import tempfile
        self.UPLOAD_DIR = tempfile.mkdtemp(prefix="ra-test-uploads-")
