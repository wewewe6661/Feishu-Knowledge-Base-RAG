from feishu_knowledge_rag.models import DocumentChunk
from feishu_knowledge_rag.vector_store import InMemoryVectorStore


def test_vector_store_returns_most_relevant_chunk_first():
    store = InMemoryVectorStore()
    chunks = [
        DocumentChunk(
            chunk_id="1",
            record_id="rec1",
            title="报销制度",
            source="finance.txt",
            content="员工报销需要提交发票和审批单",
        ),
        DocumentChunk(
            chunk_id="2",
            record_id="rec2",
            title="假期制度",
            source="holiday.txt",
            content="年假申请需要提前三天提交",
        ),
    ]

    store.add_chunks(chunks)
    results = store.search("报销 发票", top_k=1)

    assert len(results) == 1
    assert results[0].chunk.title == "报销制度"
    assert results[0].score > 0
