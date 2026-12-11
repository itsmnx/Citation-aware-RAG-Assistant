"""Controllers translate HTTP to service calls and back. No SQL, no business rules."""
from flask import current_app

from ..container import Container


def services() -> Container:
    return current_app.extensions["container"]
