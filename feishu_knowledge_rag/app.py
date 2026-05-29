from __future__ import annotations

import json
import sys
from pathlib import Path

import streamlit as st

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from feishu_knowledge_rag.config import load_settings
from feishu_knowledge_rag.feishu import FeishuClient
from feishu_knowledge_rag.qa_service import QAService
from feishu_knowledge_rag.storage import create_metadata_store
from feishu_knowledge_rag.sync_service import FeishuApiRecordSource, KnowledgeSyncService, SampleRecordSource
from feishu_knowledge_rag.vector_store import create_vector_store


st.set_page_config(page_title="飞书知识库智能问答", layout="wide")


@st.cache_resource(show_spinner=False)
def get_runtime():
    settings = load_settings()
    metadata_store = create_metadata_store(settings)
    metadata_store.initialize()
    vector_store = create_vector_store(
        persist_path=settings.vector_store_path,
        embedding_api_key=settings.embedding_api_key,
        embedding_base_url=settings.embedding_base_url,
        embedding_model=settings.embedding_model,
        embedding_dimensions=settings.embedding_dimensions,
        collection_name=settings.chroma_collection,
    )
    qa_service = QAService(
        vector_store=vector_store,
        metadata_store=metadata_store,
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
    )
    return settings, metadata_store, vector_store, qa_service


def require_password(settings) -> bool:
    if not settings.access_password:
        return True
    if st.session_state.get("authenticated"):
        return True
    st.title("飞书知识库智能问答")
    password = st.text_input("访问密码", type="password")
    if st.button("进入"):
        if password == settings.access_password:
            st.session_state["authenticated"] = True
            st.rerun()
        st.error("密码不正确")
    return False


def build_record_source(settings):
    if settings.feishu_configured:
        client = FeishuClient(settings.feishu_app_id, settings.feishu_app_secret)
        return FeishuApiRecordSource(client, settings.feishu_app_token, settings.feishu_table_id)
    return SampleRecordSource()


def ensure_active_conversation(metadata_store) -> str:
    if not hasattr(metadata_store, "list_conversations"):
        st.cache_resource.clear()
        st.rerun()

    conversations = metadata_store.list_conversations(limit=30)
    active_id = st.session_state.get("active_conversation_id")
    if active_id and any(item["id"] == active_id for item in conversations):
        return active_id
    if conversations:
        st.session_state["active_conversation_id"] = conversations[0]["id"]
        return conversations[0]["id"]
    conversation_id = metadata_store.create_conversation()
    st.session_state["active_conversation_id"] = conversation_id
    return conversation_id


def main() -> None:
    settings, metadata_store, vector_store, qa_service = get_runtime()
    if not require_password(settings):
        return
    active_conversation_id = ensure_active_conversation(metadata_store)

    st.title("飞书知识库智能问答系统")
    st.caption("从飞书多维表格同步文档，基于 RAG 检索生成带来源的回答。")

    with st.sidebar:
        st.subheader("会话管理")
        if st.button("新建会话", use_container_width=True):
            st.session_state["active_conversation_id"] = metadata_store.create_conversation()
            st.rerun()

        conversations = metadata_store.list_conversations(limit=30)
        if conversations:
            conversation_ids = [item["id"] for item in conversations]
            selected_id = st.radio(
                "历史会话",
                conversation_ids,
                index=conversation_ids.index(active_conversation_id),
                format_func=lambda item_id: next(
                    item["title"] for item in conversations if item["id"] == item_id
                ),
                label_visibility="collapsed",
            )
            if selected_id != active_conversation_id:
                st.session_state["active_conversation_id"] = selected_id
                st.rerun()

            if st.button("删除当前会话", use_container_width=True):
                metadata_store.delete_conversation(active_conversation_id)
                st.session_state.pop("active_conversation_id", None)
                st.rerun()

        if st.button("同步飞书知识库", use_container_width=True):
            with st.spinner("正在同步知识库..."):
                source = build_record_source(settings)
                sync_service = KnowledgeSyncService(
                    source=source,
                    metadata_store=metadata_store,
                    vector_store=vector_store,
                    chunk_size=settings.chunk_size,
                    chunk_overlap=settings.chunk_overlap,
                )
                summary = sync_service.sync()
                vector_store.save(settings.vector_store_path)
                st.success(
                    f"同步完成：新增/更新 {summary.synced_records}，"
                    f"跳过 {summary.skipped_records}，失败 {summary.failed_records}"
                )
                for message in summary.messages:
                    st.caption(message)

    question = st.chat_input("请输入你想查询的问题，例如：报销需要哪些材料？")
    if question:
        with st.chat_message("user"):
            st.write(question)
        with st.chat_message("assistant"):
            with st.spinner("正在检索知识库并生成回答..."):
                answer = qa_service.answer(question, conversation_id=active_conversation_id)
            st.write(answer.answer)
            if answer.sources:
                st.markdown("**引用来源**")
                for index, result in enumerate(answer.sources, start=1):
                    with st.expander(f"{index}. {result.chunk.title} / {result.chunk.source}"):
                        st.caption(f"相关度：{result.score:.3f}")
                        st.write(result.chunk.content)

    st.divider()
    st.subheader("当前会话")
    recent_answers = metadata_store.list_recent_answers(limit=20, conversation_id=active_conversation_id)
    if not recent_answers:
        st.info("当前会话还没有问答记录。先同步知识库，然后输入一个问题。")
    for row in reversed(recent_answers):
        with st.expander(row.get("question", "")):
            st.write(row.get("answer", ""))
            sources = row.get("sources")
            if sources:
                try:
                    st.caption("来源：" + json.dumps(json.loads(sources), ensure_ascii=False))
                except json.JSONDecodeError:
                    st.caption(f"来源：{sources}")


if __name__ == "__main__":
    main()
