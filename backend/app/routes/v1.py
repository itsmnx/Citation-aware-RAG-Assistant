"""URL table for API version 1. A future /api/v2 gets its own module."""
from flask import Blueprint

from ..controllers import (
    answer_controller, dashboard_controller, document_controller, health_controller, query_controller,
    reading_list_controller, search_controller,
)


def build_v1_blueprint() -> Blueprint:
    bp = Blueprint("v1", __name__)
    bp.add_url_rule("/health", view_func=health_controller.health, methods=["GET"])
    bp.add_url_rule("/status", view_func=dashboard_controller.status, methods=["GET"])
    bp.add_url_rule("/dashboard", view_func=dashboard_controller.dashboard, methods=["GET"])
    bp.add_url_rule("/queries", view_func=query_controller.list_queries, methods=["GET"])
    bp.add_url_rule("/queries", view_func=query_controller.create_query, methods=["POST"])
    bp.add_url_rule("/queries/<int:query_id>", view_func=query_controller.delete_query, methods=["DELETE"])
    bp.add_url_rule("/search", view_func=search_controller.search, methods=["POST"])
    bp.add_url_rule("/retrieve", view_func=search_controller.retrieve, methods=["POST"])
    bp.add_url_rule("/reading-list", view_func=reading_list_controller.list_saved, methods=["GET"])
    bp.add_url_rule("/reading-list", view_func=reading_list_controller.save, methods=["POST"])
    bp.add_url_rule(
        "/reading-list/<int:paper_id>", view_func=reading_list_controller.remove, methods=["DELETE"]
    )
    bp.add_url_rule("/documents", view_func=document_controller.list_documents, methods=["GET"])
    bp.add_url_rule("/documents", view_func=document_controller.upload_document, methods=["POST"])
    bp.add_url_rule(
        "/documents/<int:document_id>", view_func=document_controller.delete_document, methods=["DELETE"]
    )
    bp.add_url_rule("/answer", view_func=answer_controller.answer, methods=["POST"])
    bp.add_url_rule("/answer/status", view_func=answer_controller.answer_status, methods=["GET"])
    return bp
