from typing import Optional

from feishu_knowledge_rag.models import Answer, DocumentChunk, FeishuAttachment, FeishuRecord
from feishu_knowledge_rag.sync_service import KnowledgeSyncService, SampleRecordSource, should_sync_record


def make_record(updated_at_ms: int = 1000) -> FeishuRecord:
    return FeishuRecord(
        record_id="rec1",
        title="测试文档",
        category="FAQ",
        updated_at_ms=updated_at_ms,
        attachments=[FeishuAttachment(file_token="file1", name="demo.txt")],
        doc_url=None,
        content="",
    )


def test_should_sync_record_when_record_is_new():
    assert should_sync_record(make_record(), stored_updated_at_ms=None) is True


def test_should_sync_record_when_record_is_updated():
    assert should_sync_record(make_record(updated_at_ms=2000), stored_updated_at_ms=1000) is True


def test_should_not_sync_record_when_record_is_unchanged():
    assert should_sync_record(make_record(updated_at_ms=1000), stored_updated_at_ms=1000) is False


class SingleRecordSource:
    def list_records(self):
        return [make_record()]

    def download_attachment(self, file_token: str) -> bytes:
        return "hello knowledge base".encode("utf-8")


class MetadataAlreadySynced:
    def initialize(self) -> None:
        pass

    def get_record_updated_at(self, record_id: str) -> Optional[int]:
        return 1000

    def upsert_record(self, record: FeishuRecord, chunk_count: int, status: str, message: str = "") -> None:
        self.last_upsert = (record, chunk_count, status, message)

    def save_question_answer(self, answer: Answer, conversation_id: Optional[str] = None) -> None:
        pass

    def list_recent_answers(self, limit: int = 20, conversation_id: Optional[str] = None):
        return []

    def create_conversation(self, title: str = "new") -> str:
        return "conversation"

    def list_conversations(self, limit: int = 30) -> list[dict[str, str]]:
        return []

    def delete_conversation(self, conversation_id: str) -> None:
        pass


class EmptyIndexedVectorStore:
    def __init__(self) -> None:
        self.replaced: list[tuple[str, list[DocumentChunk]]] = []

    def has_record(self, record_id: str) -> bool:
        return False

    def replace_chunks_for_record(self, record_id: str, chunks: list[DocumentChunk]) -> None:
        self.replaced.append((record_id, chunks))

    def search(self, query: str, top_k: int = 4):
        return []

    def save(self, path=None) -> None:
        pass


def test_sync_rebuilds_record_when_metadata_is_current_but_vector_store_is_missing_it():
    vector_store = EmptyIndexedVectorStore()

    summary = KnowledgeSyncService(
        source=SingleRecordSource(),
        metadata_store=MetadataAlreadySynced(),
        vector_store=vector_store,
    ).sync()

    assert summary.synced_records == 1
    assert summary.skipped_records == 0
    assert vector_store.replaced[0][0] == "rec1"


def test_sample_record_source_contains_multiple_business_documents():
    records = SampleRecordSource().list_records()

    assert len(records) >= 5
    assert {"制度", "FAQ", "产品", "入职"}.issubset({record.category for record in records})
