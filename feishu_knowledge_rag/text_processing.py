from __future__ import annotations

import re


def normalize_text(text: str) -> str:
    """Collapse whitespace while preserving readable text content."""
    return re.sub(r"\s+", " ", text or "").strip()


def split_text(text: str, chunk_size: int = 800, overlap: int = 120) -> list[str]:
    normalized = normalize_text(text)
    if not normalized:
        return []
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0")
    if overlap < 0:
        raise ValueError("overlap cannot be negative")
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    chunks: list[str] = []
    start = 0
    while start < len(normalized):
        end = min(start + chunk_size, len(normalized))
        chunks.append(normalized[start:end])
        if end == len(normalized):
            break
        start = end - overlap
    return chunks
