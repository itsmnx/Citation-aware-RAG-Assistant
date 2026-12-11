from flask import current_app, jsonify

from ..services.answer_service import SCOPES
from ..utils.errors import ValidationError
from ..utils.validation import json_body, required_text
from . import services


def answer_status():
    return jsonify(services().answers.status())


def answer():
    body = json_body()
    question = required_text(body, "question", current_app.config["MAX_QUERY_LENGTH"])
    search_sources = body.get("search_sources", True)
    if not isinstance(search_sources, bool):
        raise ValidationError("'search_sources' must be true or false.")
    scope = body.get("scope", "all")
    if scope not in SCOPES:
        raise ValidationError(f"'scope' must be one of: {', '.join(SCOPES)}.")
    top_k = body.get("top_k")
    if top_k is not None and (not isinstance(top_k, int) or isinstance(top_k, bool) or not 1 <= top_k <= 10):
        raise ValidationError("'top_k' must be an integer between 1 and 10.")
    return jsonify(services().answers.answer(question, search_sources=search_sources, scope=scope, top_k=top_k))
