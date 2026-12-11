from flask import jsonify, request

from ..utils.errors import ValidationError
from . import services


def list_documents():
    return jsonify(documents=services().documents.list_all())


def upload_document():
    file = request.files.get("file")
    if file is None or not file.filename:
        raise ValidationError("Choose a PDF file to upload (form field 'file').")
    title = request.form.get("title")
    if title is not None and len(title) > 500:
        raise ValidationError("'title' must be at most 500 characters.")
    document, created = services().documents.upload(file.read(), file.filename, title)
    return jsonify(document=document, created=created), (201 if created else 200)


def delete_document(document_id: int):
    services().documents.delete(document_id)
    return "", 204
