"""Centralised error handling. Every error leaves the API as
{"error": {"code": "...", "message": "..."}}."""
import logging

from flask import jsonify
from werkzeug.exceptions import HTTPException

log = logging.getLogger(__name__)


class ApiError(Exception):
    status = 400
    code = "bad_request"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class ValidationError(ApiError):
    status, code = 400, "validation_error"


class NotFoundError(ApiError):
    status, code = 404, "not_found"


def _body(code: str, message: str):
    return jsonify(error={"code": code, "message": message})


def register_error_handlers(app) -> None:
    @app.errorhandler(ApiError)
    def handle_api_error(err: ApiError):
        return _body(err.code, err.message), err.status

    @app.errorhandler(HTTPException)
    def handle_http_error(err: HTTPException):
        return _body(err.name.lower().replace(" ", "_"), err.description), err.code

    @app.errorhandler(Exception)
    def handle_server_error(err: Exception):
        log.exception("Unhandled error")
        return _body("internal_error", "Unexpected server error."), 500
