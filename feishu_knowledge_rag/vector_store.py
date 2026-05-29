from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Protocol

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
    """Dependency-light retrieval store used for local development and tests.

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

    def has_record(self, record_id: str) -> bool:
        return any(chunk.record_id == record_id for chunk in self._chunks)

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


class VectorStore(Protocol):
    def has_record(self, record_id: str) -> bool:
        ...

    def replace_chunks_for_record(self, record_id: str, chunks: list[DocumentChunk]) -> None:
        ...

    def search(self, query: str, top_k: int = 4) -> list[SearchResult]:
        ...

    def save(self, path: str | Path | None = None) -> None:
        ...


class OpenAICompatibleEmbeddingClient:
    def __init__(self, api_key: str, base_url: str, model: str, dimensions: int | None = None) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.dimensions = dimensions

    def embed(self, texts: list[str]) -> list[list[float]]:
        import httpx

        payload: dict[str, object] = {"model": self.model, "input": texts}
        if self.dimensions:
            payload["dimensions"] = self.dimensions

        response = httpx.post(
            f"{self.base_url}/embeddings",
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=60,
        )
        response.raise_for_status()
        data = response.json()["data"]
        return [item["embedding"] for item in sorted(data, key=lambda item: item.get("index", 0))]


class ChromaVectorStore:
    def __init__(self, persist_dir: str | Path, collection_name: str, embedding_client: OpenAICompatibleEmbeddingClient) -> None:
        try:
            import chromadb
        except ImportError as exc:
            raise RuntimeError("请先安装 Chroma：pip install chromadb") from exc

        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.embedding_client = embedding_client
        self.client = chromadb.PersistentClient(path=str(self.persist_dir))
        self.collection = self.client.get_or_create_collection(name=collection_name)

    def replace_chunks_for_record(self, record_id: str, chunks: list[DocumentChunk]) -> None:
        existing = self.collection.get(where={"record_id": record_id})
        ids = existing.get("ids") or []
        if ids:
            self.collection.delete(ids=ids)
        if not chunks:
            return

        documents = [chunk.content for chunk in chunks]
        embeddings = self.embedding_client.embed(documents)
        self.collection.add(
            ids=[chunk.chunk_id for chunk in chunks],
            documents=documents,
            embeddings=embeddings,
            metadatas=[
                {
                    "record_id": chunk.record_id,
                    "title": chunk.title,
                    "source": chunk.source,
                    "category": chunk.category,
                    "updated_at_ms": chunk.updated_at_ms or 0,
                }
                for chunk in chunks
            ],
        )

    def has_record(self, record_id: str) -> bool:
        existing = self.collection.get(where={"record_id": record_id}, limit=1)
        return bool(existing.get("ids"))

    def search(self, query: str, top_k: int = 4) -> list[SearchResult]:
        query_embedding = self.embedding_client.embed([query])[0]
        result = self.collection.query(query_embeddings=[query_embedding], n_results=top_k)
        ids = result.get("ids", [[]])[0]
        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]

        search_results: list[SearchResult] = []
        for chunk_id, content, metadata, distance in zip(ids, documents, metadatas, distances):
            chunk = DocumentChunk(
                chunk_id=chunk_id,
                record_id=str(metadata.get("record_id", "")),
                title=str(metadata.get("title", "")),
                source=str(metadata.get("source", "")),
                content=content,
                category=str(metadata.get("category", "")),
                updated_at_ms=int(metadata.get("updated_at_ms") or 0),
            )
            score = 1 / (1 + float(distance))
            search_results.append(SearchResult(chunk=chunk, score=score))
        return search_results

    def save(self, path: str | Path | None = None) -> None:
        return None


def create_vector_store(
    persist_path: str | Path,
    embedding_api_key: str,
    embedding_base_url: str,
    embedding_model: str,
    collection_name: str,
    embedding_dimensions: int | None = None,
) -> VectorStore:
    if not embedding_api_key:
        return InMemoryVectorStore.load(persist_path)

    persist_dir = Path(persist_path)
    if persist_dir.suffix:
        persist_dir = persist_dir.with_suffix("")
    embedding_client = OpenAICompatibleEmbeddingClient(
        api_key=embedding_api_key,
        base_url=embedding_base_url,
        model=embedding_model,
        dimensions=embedding_dimensions,
    )
    return ChromaVectorStore(persist_dir=persist_dir, collection_name=collection_name, embedding_client=embedding_client)
