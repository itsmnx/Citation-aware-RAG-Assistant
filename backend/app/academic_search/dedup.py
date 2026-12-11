"""Merge records that describe the same paper.

Two records are the same paper if their DOIs match; failing that, if their
normalised titles match (and their years, when both are known).
"""
import unicodedata
from urllib.parse import unquote

from ..models import Paper


def normalise_title(title: str) -> str:
    normalized = unicodedata.normalize("NFKC", title).casefold()
    return "".join(char for char in normalized if char.isalnum())


def normalise_doi(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    doi = unquote(value.strip()).casefold()
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "doi:"):
        if doi.startswith(prefix):
            doi = doi[len(prefix):]
            break
    doi = doi.strip().rstrip(" .;,)")
    return doi or None


def paper_identity(paper: Paper) -> str:
    doi = normalise_doi(paper.doi)
    if doi:
        return f"doi:{doi}"
    title = normalise_title(paper.title)
    if title and paper.year is not None:
        return f"title:{title}:{paper.year}"
    return f"source:{paper.source}:{paper.source_id or title}"


def _merge(keep: Paper, other: Paper) -> None:
    """Fill gaps in `keep` from `other`; the longer abstract wins."""
    if other.abstract and len(other.abstract) > len(keep.abstract or ""):
        keep.abstract = other.abstract
    for name in ("doi", "year", "venue", "pdf_url", "url"):
        if not getattr(keep, name) and getattr(other, name):
            setattr(keep, name, getattr(other, name))
    if not keep.authors:
        keep.authors = other.authors
    keep.sources = sorted(set(keep.sources) | set(other.sources))


def deduplicate(papers: list[Paper]) -> tuple[list[Paper], int]:
    """Return (unique papers in first-seen order, number of duplicates merged)."""
    unique: list[Paper] = []
    by_doi: dict[str, Paper] = {}
    by_title_year: dict[tuple[str, int], Paper] = {}
    merged = 0
    for paper in papers:
        paper.doi = normalise_doi(paper.doi)
        title = normalise_title(paper.title)
        match = by_doi.get(paper.doi) if paper.doi else None
        if match is None and title and paper.year is not None:
            candidate = by_title_year.get((title, paper.year))
            if candidate is not None and (not paper.doi or not candidate.doi or paper.doi == candidate.doi):
                match = candidate
        if match is not None:
            _merge(match, paper)
            merged += 1
            if match.doi:
                by_doi.setdefault(match.doi, match)
            continue
        unique.append(paper)
        if paper.doi:
            by_doi[paper.doi] = paper
        if title and paper.year is not None:
            by_title_year.setdefault((title, paper.year), paper)
    return unique, merged
