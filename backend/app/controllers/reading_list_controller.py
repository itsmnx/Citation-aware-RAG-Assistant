from urllib.parse import urlparse

from flask import jsonify

from ..academic_search.dedup import normalise_doi
from ..models import Paper
from ..utils.errors import ValidationError
from ..utils.validation import json_body
from . import services


def _text(data: dict, field: str, maximum: int, required: bool = False) -> str | None:
    value = data.get(field)
    if value is None and not required:
        return None
    if not required and isinstance(value, str) and not value.strip():
        return None
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        expectation = "a non-empty string" if required else "a string"
        raise ValidationError(f"'paper.{field}' must be {expectation} of at most {maximum} characters.")
    return value.strip()


def _string_list(data: dict, field: str, default: list[str] | None = None) -> list[str]:
    value = data.get(field, default or [])
    if not isinstance(value, list) or len(value) > 100:
        raise ValidationError(f"'paper.{field}' must be a list of at most 100 strings.")
    if any(not isinstance(item, str) or not item.strip() or len(item) > 500 for item in value):
        raise ValidationError(f"Every item in 'paper.{field}' must be a non-empty string of at most 500 characters.")
    return [item.strip() for item in value]


def _http_url(value: str | None, field: str) -> str | None:
    if value is None:
        return None
    try:
        parsed = urlparse(value)
    except ValueError as exc:
        raise ValidationError(f"'paper.{field}' must be an http or https URL.") from exc
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValidationError(f"'paper.{field}' must be an http or https URL.")
    return value


def _paper_from_request(data: dict) -> Paper:
    paper = data.get("paper")
    if not isinstance(paper, dict):
        raise ValidationError("'paper' must be a JSON object.")

    title = _text(paper, "title", 2000, required=True)
    source = _text(paper, "source", 100, required=True)
    source_id = _text(paper, "source_id", 500, required=True)
    if title is None or source is None or source_id is None:
        raise ValidationError("Paper title, source and source_id are required.")
    year = paper.get("year")
    if year is not None and (
        not isinstance(year, int) or isinstance(year, bool) or not 1000 <= year <= 9999
    ):
        raise ValidationError("'paper.year' must be a four-digit integer or null.")
    abstract = _text(paper, "abstract", 100000)
    venue = _text(paper, "venue", 1000)
    doi = paper.get("doi")
    if doi is not None and (not isinstance(doi, str) or len(doi) > 255):
        raise ValidationError("'paper.doi' must be a string of at most 255 characters or null.")

    authors = _string_list(paper, "authors")
    sources = _string_list(paper, "sources", [source])
    if not sources:
        sources = [source]
    return Paper(
        title=title,
        source=source,
        source_id=source_id,
        authors=authors,
        year=year,
        venue=venue,
        abstract=abstract,
        doi=normalise_doi(doi),
        url=_http_url(_text(paper, "url", 2000), "url"),
        pdf_url=_http_url(_text(paper, "pdf_url", 2000), "pdf_url"),
        sources=sources,
    )


def list_saved():
    return jsonify(papers=services().reading_list.list_saved())


def save():
    paper = _paper_from_request(json_body())
    return jsonify(saved=services().reading_list.save(paper)), 201


def remove(paper_id: int):
    services().reading_list.remove(paper_id)
    return "", 204
