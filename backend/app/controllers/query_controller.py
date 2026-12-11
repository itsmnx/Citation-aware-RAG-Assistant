from flask import current_app, jsonify

from ..utils.validation import int_arg, json_body, required_text
from . import services


def list_queries():
    limit = int_arg("limit", default=10, minimum=1, maximum=100)
    return jsonify(queries=[q.to_dict() for q in services().queries.recent(limit)])


def create_query():
    text = required_text(json_body(), "text", current_app.config["MAX_QUERY_LENGTH"])
    query = services().queries.record(text)
    return jsonify(query=query.to_dict()), 201


def delete_query(query_id: int):
    services().queries.remove(query_id)
    return "", 204
