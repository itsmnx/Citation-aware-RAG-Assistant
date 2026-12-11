from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class ResearchQuery:
    id: int
    text: str
    created_at: str  # UTC, "YYYY-MM-DD HH:MM:SS"

    def to_dict(self) -> dict:
        return asdict(self)
