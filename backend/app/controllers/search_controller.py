from flask import current_app, jsonify

from ..utils.validation import json_body, required_text
from ..utils.errors import ValidationError
from . import services


def retrieve():
    body = json_body()
    query = required_text(body, "query", current_app.config["MAX_QUERY_LENGTH"])
    limit = body.get("limit", 20)
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
        raise ValidationError("'limit' must be an integer between 1 and 100.")
    return jsonify(services().reading_list.retrieve(query, limit))


def search():
    body = json_body()
    query = required_text(body, "query", current_app.config["MAX_QUERY_LENGTH"])
    limit = body.get("limit", current_app.config["SEARCH_PER_SOURCE_LIMIT"])
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 25:
        raise ValidationError("'limit' must be an integer between 1 and 25.")
    return jsonify(services().search.search(query, limit))
