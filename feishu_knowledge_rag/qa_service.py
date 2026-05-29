from __future__ import annotations

from datetime import datetime

from .models import Answer
from .storage import MetadataStore
from .vector_store import VectorStore


class QAService:
    def __init__(
        self,
        vector_store: VectorStore,
        metadata_store: MetadataStore,
        api_key: str = "",
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4o-mini",
    ) -> None:
        self.vector_store = vector_store
        self.metadata_store = metadata_store
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    def answer(self, question: str, top_k: int = 4, conversation_id: str | None = None) -> Answer:
        sources = self.vector_store.search(question, top_k=top_k)
        if not sources:
            answer_text = "知识库中没有检索到足够相关的内容。请确认飞书知识库已同步，或换一种问法。"
            answer = Answer(question=question, answer=answer_text, sources=[], created_at=datetime.now())
            self.metadata_store.save_question_answer(answer, conversation_id=conversation_id)
            return answer

        if self.api_key:
            answer_text = self._call_llm(question, sources)
        else:
            answer_text = self._local_answer(question, sources)

        answer = Answer(question=question, answer=answer_text, sources=sources, created_at=datetime.now())
        self.metadata_store.save_question_answer(answer, conversation_id=conversation_id)
        return answer

    def _local_answer(self, question: str, sources) -> str:
        context = "\n".join(f"- {result.chunk.content[:180]}" for result in sources)
        return (
            "当前未配置大模型 API Key，系统使用已同步知识库片段生成本地回答。\n\n"
            f"问题：{question}\n\n"
            "根据检索到的知识库片段，可以优先参考：\n"
            f"{context}\n\n"
            "配置 LLM_API_KEY 后，系统会调用大模型基于这些片段生成更自然的回答。"
        )

    def _call_llm(self, question: str, sources) -> str:
        import httpx

        context = "\n\n".join(
            f"来源：{result.chunk.title} / {result.chunk.source}\n内容：{result.chunk.content}"
            for result in sources
        )
        prompt = (
            "你是企业知识库助手。请只根据给定资料回答问题；如果资料不足，请明确说明。\n"
            "回答要简洁，并在末尾列出引用来源标题。\n\n"
            f"资料：\n{context}\n\n"
            f"问题：{question}"
        )
        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": "你是严谨的企业知识库问答助手。"},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.2,
            },
            timeout=60,
        )
        response.raise_for_status()
        payload = response.json()
        return payload["choices"][0]["message"]["content"]
