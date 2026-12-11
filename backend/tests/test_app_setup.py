import pytest

from app import create_app
from app.config import ConfigError, TestingConfig


def test_app_is_created_with_versioned_routes(app):
    rules = {r.rule for r in app.url_map.iter_rules()}
    assert {
        "/api/v1/health", "/api/v1/status", "/api/v1/dashboard", "/api/v1/queries",
        "/api/v1/search", "/api/v1/retrieve", "/api/v1/reading-list",
    } <= rules
    assert app.config["TESTING"] is True


def test_unversioned_path_is_not_served(client):
    assert client.get("/api/health").status_code == 404


@pytest.mark.parametrize("field,value", [
    ("DATABASE_URL", "postgresql://localhost/db"),
    ("LOG_LEVEL", "LOUD"),
    ("LLM_PROVIDER", "unknown"),
    ("MAX_RERANK_CANDIDATES", 0),
])
def test_invalid_configuration_fails_fast(field, value):
    config = TestingConfig()
    setattr(config, field, value)
    with pytest.raises(ConfigError):
        create_app(config)


def test_production_requires_real_secret_key():
    config = TestingConfig()
    config.ENV = "production"
    with pytest.raises(ConfigError):
        create_app(config)
