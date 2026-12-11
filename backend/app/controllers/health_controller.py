from flask import jsonify

from . import services


def health():
    result = services().health.check_application()
    return jsonify(result), 200 if result["status"] == "healthy" else 503
