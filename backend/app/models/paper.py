from dataclasses import asdict, dataclass, field
from typing import Optional

CONTENT_LEVELS = ("metadata", "abstract", "full_text")  # full_text = an uploaded PDF (Phase 3)


@dataclass
class Paper:
    """One paper as returned by an academic source, normalised to a common shape.

    content_level records what text the system actually holds for the paper,
    so nothing downstream can claim to have read more than it has.
    """
    title: str
    source: str                      # provider that returned it, e.g. "openalex"
    source_id: str                   # that provider's identifier
    authors: list[str] = field(default_factory=list)
    year: Optional[int] = None
    venue: Optional[str] = None
    abstract: Optional[str] = None
    doi: Optional[str] = None        # bare DOI, lower-case, no https://doi.org/ prefix
    url: Optional[str] = None
    pdf_url: Optional[str] = None
    sources: list[str] = field(default_factory=list)  # every provider that returned it (after merging)

    def __post_init__(self):
        if not self.sources:
            self.sources = [self.source]

    @property
    def content_level(self) -> str:
        return "abstract" if self.abstract else "metadata"

    def to_dict(self) -> dict:
        data = asdict(self)
        data["content_level"] = self.content_level
        return data
