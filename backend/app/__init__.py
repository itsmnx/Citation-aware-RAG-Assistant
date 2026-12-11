"""Flask application factory."""
import logging

try:  # verify HTTPS with the OS certificate store (avoids CERTIFICATE_VERIFY_FAILED on Windows)
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass
from typing import Optional

from flask import Flask
from flask_cors import CORS

from .config import Config
from .config.settings import BACKEND_DIR
from .container import build_container
from .database import DatabaseManager
from .routes import register_routes
from .utils.errors import register_error_handlers
from .utils.logging import configure_logging


def create_app(config: Optional[Config] = None, db: Optional[DatabaseManager] = None,
               providers=None, encoder=None, reranker=None, llm=None) -> Flask:
    """`providers`, `encoder`, `reranker` and `llm` are optional injections for tests (offline fakes)."""
    config = config or Config()
    config.validate()  # fail fast on bad configuration
    configure_logging(config.LOG_LEVEL)

    app = Flask(__name__)
    app.config.update(config.as_flask_config())

    if db is None:
        db = DatabaseManager(config.database_path, BACKEND_DIR / "migrations")
        db.initialize()
    app.extensions["container"] = build_container(config, db, providers=providers, encoder=encoder,
                                                     reranker=reranker, llm=llm)

    CORS(app, resources={r"/api/*": {"origins": config.CORS_ORIGINS}})
    register_routes(app)
    register_error_handlers(app)
    logging.getLogger(__name__).info("%s %s started", config.APP_NAME, config.APP_VERSION)
    return app
