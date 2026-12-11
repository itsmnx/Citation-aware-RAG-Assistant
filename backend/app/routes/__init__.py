from .v1 import build_v1_blueprint


def register_routes(app) -> None:
    app.register_blueprint(build_v1_blueprint(), url_prefix=app.config["API_PREFIX"])
