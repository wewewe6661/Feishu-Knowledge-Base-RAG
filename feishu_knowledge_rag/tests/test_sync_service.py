from feishu_knowledge_rag.models import FeishuAttachment, FeishuRecord
from feishu_knowledge_rag.sync_service import CloudServerRecordSource, should_sync_record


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


def test_cloud_server_record_source_contains_multiple_business_documents():
    records = CloudServerRecordSource().list_records()

    assert len(records) >= 5
    assert {"制度", "FAQ", "产品", "入职"}.issubset({record.category for record in records})
