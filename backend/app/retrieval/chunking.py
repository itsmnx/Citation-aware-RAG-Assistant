"""Deterministic word-window chunking with offsets into the original text."""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class TextChunk:
    index: int
    text: str
    start_offset: int
    end_offset: int


def chunk_text(text: str, chunk_size: int = 180, overlap: int = 30) -> list[TextChunk]:
    if chunk_size < 1 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("chunk_size must be positive and overlap must be smaller than chunk_size.")
    if not isinstance(text, str) or not text.strip():
        return []

    words = list(re.finditer(r"\S+", text))
    chunks = []
    start = 0
    while start < len(words):
        stop = min(start + chunk_size, len(words))
        first, last = words[start], words[stop - 1]
        chunks.append(TextChunk(
            index=len(chunks),
            text=text[first.start():last.end()],
            start_offset=first.start(),
            end_offset=last.end(),
        ))
        if stop == len(words):
            break
        start = stop - overlap
    return chunks
