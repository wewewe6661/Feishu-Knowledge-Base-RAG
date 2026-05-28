from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

from .models import DocumentChunk, SearchResult


def _tokens(text: str) -> list[str]:
    lowered = text.lower()
    ascii_terms = re.findall(r"[a-z0-9_]+", lowered)
    cjk_terms = re.findall(r"[\u4e00-\u9fff]{1,2}", lowered)
    return ascii_terms + cjk_terms


def _cosine_similarity(left: Counter[str], right: Counter[str]) -> float:
    if not left or not right:
        return 0.0
    shared = set(left) & set(right)
    dot = sum(left[token] * right[token] for token in shared)
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / (left_norm * right_norm)


class InMemoryVectorStore:
    """Dependency-light retrieval store used for local demos and tests.

    The interface mirrors a vector store: add document chunks, then search by a
    query and receive scored source chunks. Production deployments can replace
    this with FAISS or Chroma without changing the UI or QA service.
    """

    def __init__(self) -> None:
        self._chunks: list[DocumentChunk] = []
        self._vectors: list[Counter[str]] = []

    def add_chunks(self, chunks: list[DocumentChunk]) -> None:
        self._chunks.extend(chunks)
        self._vectors.extend(Counter(_tokens(chunk.content)) for chunk in chunks)

    def replace_chunks_for_record(self, record_id: str, chunks: list[DocumentChunk]) -> None:
        kept = [
            (chunk, vector)
            for chunk, vector in zip(self._chunks, self._vectors)
            if chunk.record_id != record_id
        ]
        self._chunks = [chunk for chunk, _ in kept]
        self._vectors = [vector for _, vector in kept]
        self.add_chunks(chunks)

    def search(self, query: str, top_k: int = 4) -> list[SearchResult]:
        query_vector = Counter(_tokens(query))
        scored = [
            SearchResult(chunk=chunk, score=_cosine_similarity(query_vector, vector))
            for chunk, vector in zip(self._chunks, self._vectors)
        ]
        return [
            result
            for result in sorted(scored, key=lambda item: item.score, reverse=True)
            if result.score > 0
        ][:top_k]

    def save(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = [chunk.__dict__ for chunk in self._chunks]
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "InMemoryVectorStore":
        store = cls()
        path = Path(path)
        if not path.exists():
            return store
        rows = json.loads(path.read_text(encoding="utf-8"))
        store.add_chunks([DocumentChunk(**row) for row in rows])
        return store
