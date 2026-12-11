"""PDF Library (Phase 3): upload, extract, chunk, index, list and delete."""
import hashlib
import logging
from pathlib import Path

from ..documents import PdfExtractionError, extract_pdf
from ..repositories import DocumentRepository
from ..retrieval import DenseEncoder, SemanticUnavailable
from ..utils.errors import NotFoundError, ValidationError

log = logging.getLogger(__name__)


class DocumentService:
    def __init__(self, documents: DocumentRepository, upload_dir: str, max_pages: int = 300,
                 encoder: DenseEncoder | None = None):
        self.documents = documents
        self.upload_dir = Path(upload_dir)
        self.max_pages = max_pages
        self.encoder = encoder

    @staticmethod
    def _public(doc: dict) -> dict:
        paper = doc.get("paper", {})
        return {
            "id": doc["id"],
            "paper_id": doc["paper_id"],
            "title": paper.get("title"),
            "authors": paper.get("authors", []),
            "filename": doc["filename"],
            "page_count": doc["page_count"],
            "chunk_count": doc.get("chunk_count", 0),
            "size_bytes": doc["size_bytes"],
            "content_level": paper.get("content_level", "full_text"),
            "created_at": doc["created_at"],
        }

    def upload(self, data: bytes, filename: str, title: str | None = None) -> tuple[dict, bool]:
        """Returns (document, created). Uploading the same file twice returns the existing one."""
        if not data:
            raise ValidationError("The uploaded file is empty.")
        safe_name = Path(filename or "document.pdf").name[:255]
        if not safe_name.lower().endswith(".pdf"):
            raise ValidationError("Only PDF files are supported.")
        sha256 = hashlib.sha256(data).hexdigest()
        existing = self.documents.find_by_hash(sha256)
        if existing:
            return self._public(existing), False
        try:
            extracted = extract_pdf(data, safe_name, max_pages=self.max_pages)
        except PdfExtractionError as exc:
            raise ValidationError(str(exc)) from exc

        self.upload_dir.mkdir(parents=True, exist_ok=True)
        stored = self.upload_dir / f"{sha256}.pdf"
        stored.write_bytes(data)
        paper = {
            "title": (title or "").strip()[:500] or extracted.title,
            "source": "upload",
            "source_id": sha256,
            "sources": ["upload"],
            "authors": extracted.authors,
            "year": None,
            "venue": None,
            "abstract": None,
            "doi": None,
            "url": None,
            "pdf_url": None,
            "filename": safe_name,
            "page_count": extracted.page_count,
            "content_level": "full_text",
        }
        doc = self.documents.create(sha256=sha256, filename=safe_name, stored_path=str(stored),
                                    size_bytes=len(data), paper=paper, pages=extracted.pages)
        self._warm_embeddings(doc["id"])
        return self._public(doc), True

    def _warm_embeddings(self, document_id: int) -> None:
        """Encode the new chunks now so the first question about them is fast. Best effort."""
        if self.encoder is None or not self.encoder.available():
            return
        try:
            self.encoder.encode_documents(self.documents.chunk_texts(document_id))
        except SemanticUnavailable as exc:
            log.warning("Could not pre-compute embeddings for document %s: %s", document_id, exc)

    def list_all(self) -> list[dict]:
        return [self._public(doc) for doc in self.documents.all_documents()]

    def delete(self, document_id: int) -> None:
        removed = self.documents.remove(document_id)
        if removed is None:
            raise NotFoundError("Document not found.")
        try:
            Path(removed["stored_path"]).unlink(missing_ok=True)
        except OSError as exc:
            log.warning("Stored PDF could not be deleted: %s", exc)
