from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class FeishuAttachment:
    file_token: str
    name: str


@dataclass(frozen=True)
class FeishuRecord:
    record_id: str
    title: str
    category: str
    updated_at_ms: int | None
    attachments: list[FeishuAttachment] = field(default_factory=list)
    doc_url: str | None = None
    content: str = ""


@dataclass(frozen=True)
class DocumentChunk:
    chunk_id: str
    record_id: str
    title: str
    source: str
    content: str
    category: str = ""
    updated_at_ms: int | None = None


@dataclass(frozen=True)
class SearchResult:
    chunk: DocumentChunk
    score: float


@dataclass(frozen=True)
class SyncSummary:
    total_records: int
    synced_records: int
    skipped_records: int
    failed_records: int
    messages: list[str]


@dataclass(frozen=True)
class Answer:
    question: str
    answer: str
    sources: list[SearchResult]
    created_at: datetime
