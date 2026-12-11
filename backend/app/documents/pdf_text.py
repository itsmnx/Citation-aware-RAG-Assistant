"""Text extraction from uploaded PDFs (Phase 3).

Uses pypdf, which reads the text layer of a PDF. Scanned PDFs (images only)
have no text layer; OCR is not implemented, so such files are rejected with a
clear message instead of being indexed as empty documents.
"""
import io
import re
from dataclasses import dataclass, field
from pathlib import Path

MIN_TEXT_CHARACTERS = 200
_BAD_TITLES = ("untitled", "microsoft word", "title", "document")


class PdfExtractionError(ValueError):
    """The file cannot be used as a document (not a PDF, encrypted, no text...)."""


@dataclass
class ExtractedDocument:
    title: str
    authors: list[str]
    pages: list[str]                         # cleaned text of each page, page 1 first
    page_count: int
    metadata: dict = field(default_factory=dict)

    @property
    def character_count(self) -> int:
        return sum(len(page) for page in self.pages)


def clean_page_text(raw: str) -> str:
    text = raw.replace("\x00", " ")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)   # join words hyphenated across lines
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _guess_title(meta_title: str | None, first_page_raw: str, filename: str) -> str:
    if meta_title:
        title = " ".join(meta_title.split())
        if 5 <= len(title) <= 300 and not title.lower().startswith(_BAD_TITLES):
            return title
    for line in first_page_raw.splitlines():
        line = " ".join(line.split())
        if 8 <= len(line) <= 200 and re.search(r"[A-Za-z]{3}", line):
            return line
    return Path(filename).stem.replace("_", " ").replace("-", " ").strip() or "Untitled document"


def extract_pdf(data: bytes, filename: str, max_pages: int = 300) -> ExtractedDocument:
    if not data.startswith(b"%PDF-"):
        raise PdfExtractionError("The file is not a PDF.")
    try:
        from pypdf import PdfReader
        from pypdf.errors import PdfReadError
    except ImportError as exc:  # pragma: no cover - dependency listed in requirements.txt
        raise PdfExtractionError("pypdf is not installed (pip install -r requirements.txt).") from exc

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                if not reader.decrypt(""):
                    raise PdfExtractionError("The PDF is password-protected.")
            except PdfExtractionError:
                raise
            except Exception as exc:
                raise PdfExtractionError("The PDF is password-protected.") from exc
        page_count = len(reader.pages)
        if page_count == 0:
            raise PdfExtractionError("The PDF has no pages.")
        if page_count > max_pages:
            raise PdfExtractionError(f"The PDF has {page_count} pages; the limit is {max_pages}.")
        raw_pages = []
        for page in reader.pages:
            try:
                raw_pages.append(page.extract_text() or "")
            except Exception:  # one unreadable page should not lose the document
                raw_pages.append("")
        meta = reader.metadata or {}
        meta_title = getattr(meta, "title", None) if meta else None
        meta_author = getattr(meta, "author", None) if meta else None
    except PdfExtractionError:
        raise
    except (PdfReadError, ValueError, KeyError, TypeError, OSError) as exc:
        raise PdfExtractionError(f"The PDF could not be read: {exc}") from exc

    pages = [clean_page_text(raw) for raw in raw_pages]
    if sum(len(p) for p in pages) < MIN_TEXT_CHARACTERS:
        raise PdfExtractionError(
            "No text could be extracted. The PDF is probably scanned images; OCR is not supported yet."
        )
    authors = []
    if meta_author and isinstance(meta_author, str):
        authors = [a.strip() for a in re.split(r"[;,]| and ", meta_author) if a.strip()][:20]
    return ExtractedDocument(
        title=_guess_title(meta_title if isinstance(meta_title, str) else None, raw_pages[0], filename),
        authors=authors,
        pages=pages,
        page_count=page_count,
        metadata={"pdf_title": meta_title if isinstance(meta_title, str) else None},
    )
