from flask import jsonify

from . import services


def dashboard():
    return jsonify(services().dashboard.summary())


def status():
    return jsonify(services().dashboard.status())
