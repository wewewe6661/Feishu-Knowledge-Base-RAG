from __future__ import annotations

import json
from datetime import datetime

from feishu_knowledge_rag.models import Answer
from feishu_knowledge_rag.storage import JsonMetadataStore


def test_json_store_creates_conversation_and_saves_answers(tmp_path) -> None:
    store = JsonMetadataStore(tmp_path / "metadata.json")
    store.initialize()

    conversation_id = store.create_conversation()
    answer = Answer(
        question="售后退款流程是什么？",
        answer="先核实订单，再根据售后规则处理。",
        sources=[],
        created_at=datetime(2026, 5, 28, 21, 0, 0),
    )

    store.save_question_answer(answer, conversation_id=conversation_id)

    conversations = store.list_conversations()
    recent_answers = store.list_recent_answers(conversation_id=conversation_id)

    assert conversations[0]["id"] == conversation_id
    assert conversations[0]["title"] == "售后退款流程是什么？"
    assert recent_answers[0]["question"] == "售后退款流程是什么？"
    assert json.loads(recent_answers[0]["sources"]) == []


def test_json_store_deletes_conversation_answers(tmp_path) -> None:
    store = JsonMetadataStore(tmp_path / "metadata.json")
    store.initialize()
    conversation_id = store.create_conversation(title="测试会话")

    store.save_question_answer(
        Answer(
            question="怎么处理差评？",
            answer="先判断问题原因，再回复用户。",
            sources=[],
            created_at=datetime(2026, 5, 28, 21, 5, 0),
        ),
        conversation_id=conversation_id,
    )

    store.delete_conversation(conversation_id)

    assert store.list_conversations() == []
    assert store.list_recent_answers(conversation_id=conversation_id) == []
