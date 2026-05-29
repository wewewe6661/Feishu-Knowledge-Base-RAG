from __future__ import annotations

import hashlib

from .document_loader import extract_text_from_bytes
from .models import DocumentChunk, FeishuRecord, SyncSummary
from .storage import MetadataStore
from .text_processing import split_text
from .vector_store import VectorStore


def should_sync_record(record: FeishuRecord, stored_updated_at_ms: int | None) -> bool:
    if stored_updated_at_ms is None:
        return True
    if record.updated_at_ms is None:
        return True
    return record.updated_at_ms > stored_updated_at_ms


class FeishuRecordSource:
    def list_records(self) -> list[FeishuRecord]:
        raise NotImplementedError

    def download_attachment(self, file_token: str) -> bytes:
        raise NotImplementedError


class FeishuApiRecordSource(FeishuRecordSource):
    def __init__(self, client, app_token: str, table_id: str) -> None:
        self.client = client
        self.app_token = app_token
        self.table_id = table_id

    def list_records(self) -> list[FeishuRecord]:
        return self.client.list_records(self.app_token, self.table_id)

    def download_attachment(self, file_token: str) -> bytes:
        return self.client.download_media(file_token)


class SampleRecordSource(FeishuRecordSource):
    def list_records(self) -> list[FeishuRecord]:
        from .models import FeishuAttachment

        return [
            FeishuRecord(
                record_id="sample_policy",
                title="员工报销制度",
                category="制度",
                updated_at_ms=1716710400000,
                attachments=[FeishuAttachment(file_token="sample_policy_txt", name="expense_policy.txt")],
                doc_url="https://example.feishu.cn/wiki/sample_policy",
            ),
            FeishuRecord(
                record_id="sample_faq",
                title="AI 助手使用 FAQ",
                category="FAQ",
                updated_at_ms=1716796800000,
                attachments=[FeishuAttachment(file_token="sample_faq_txt", name="ai_assistant_faq.txt")],
                doc_url="https://example.feishu.cn/wiki/sample_faq",
            ),
            FeishuRecord(
                record_id="sample_product_manual",
                title="智能客服产品手册",
                category="产品",
                updated_at_ms=1716883200000,
                attachments=[FeishuAttachment(file_token="sample_product_manual_txt", name="product_manual.txt")],
                doc_url="https://example.feishu.cn/wiki/product_manual",
            ),
            FeishuRecord(
                record_id="sample_onboarding",
                title="新员工入职指南",
                category="入职",
                updated_at_ms=1716969600000,
                attachments=[FeishuAttachment(file_token="sample_onboarding_txt", name="onboarding_guide.txt")],
                doc_url="https://example.feishu.cn/wiki/onboarding",
            ),
            FeishuRecord(
                record_id="sample_deploy_runbook",
                title="云服务器部署手册",
                category="部署",
                updated_at_ms=1717056000000,
                attachments=[FeishuAttachment(file_token="sample_deploy_runbook_txt", name="deploy_runbook.txt")],
                doc_url="https://example.feishu.cn/wiki/deploy_runbook",
            ),
        ]

    def download_attachment(self, file_token: str) -> bytes:
        samples = {
            "sample_policy_txt": (
                "员工报销需要在费用发生后 30 天内提交申请。"
                "报销单需包含发票、付款凭证和直属负责人审批记录。"
                "差旅住宿报销需填写出差城市、入住日期和项目编号。"
            ),
            "sample_faq_txt": (
                "AI 助手适合查询公司制度、产品手册和常见问题。"
                "当知识库资料不足时，AI 助手应提示无法确定答案。"
                "所有回答都需要展示引用来源，方便用户回到飞书文档核对。"
            ),
            "sample_product_manual_txt": (
                "智能客服产品支持多轮会话、知识库问答、人工转接和会话摘要。"
                "管理员可以在后台维护常见问题、产品说明和禁用词。"
                "用户提问后，系统会先检索知识库，再生成带来源的回答。"
            ),
            "sample_onboarding_txt": (
                "新员工入职第一天需要完成账号开通、飞书组织加入和邮箱绑定。"
                "入职三天内需要阅读员工手册、信息安全规范和报销制度。"
                "试用期导师每周需要进行一次沟通并记录反馈。"
            ),
            "sample_deploy_runbook_txt": (
                "云服务器部署使用 Docker 管理运行环境，Nginx 负责反向代理。"
                "环境变量用于保存飞书 App Secret、大模型 API Key 和数据库密码。"
                "上线前需要确认测试知识库、访问密码和日志目录配置正确。"
            ),
        }
        return samples[file_token].encode("utf-8")


class KnowledgeSyncService:
    def __init__(
        self,
        source: FeishuRecordSource,
        metadata_store: MetadataStore,
        vector_store: VectorStore,
        chunk_size: int = 800,
        chunk_overlap: int = 120,
    ) -> None:
        self.source = source
        self.metadata_store = metadata_store
        self.vector_store = vector_store
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def sync(self) -> SyncSummary:
        self.metadata_store.initialize()
        records = self.source.list_records()
        synced = 0
        skipped = 0
        failed = 0
        messages: list[str] = []

        for record in records:
            stored_updated_at_ms = self.metadata_store.get_record_updated_at(record.record_id)
            if not should_sync_record(record, stored_updated_at_ms) and self.vector_store.has_record(record.record_id):
                skipped += 1
                messages.append(f"跳过未更新文档：{record.title}")
                continue

            try:
                chunks = self._record_to_chunks(record)
                self.vector_store.replace_chunks_for_record(record.record_id, chunks)
                self.metadata_store.upsert_record(record, len(chunks), "synced")
                synced += 1
                messages.append(f"已同步：{record.title}，生成 {len(chunks)} 个文本块")
            except Exception as exc:
                failed += 1
                self.metadata_store.upsert_record(record, 0, "failed", str(exc))
                messages.append(f"同步失败：{record.title}，原因：{exc}")

        return SyncSummary(
            total_records=len(records),
            synced_records=synced,
            skipped_records=skipped,
            failed_records=failed,
            messages=messages,
        )

    def _record_to_chunks(self, record: FeishuRecord) -> list[DocumentChunk]:
        text_parts: list[tuple[str, str]] = []

        if record.content:
            text_parts.append(("文档内容", record.content))

        for attachment in record.attachments:
            content = self.source.download_attachment(attachment.file_token)
            text = extract_text_from_bytes(attachment.name, content)
            text_parts.append((attachment.name, text))

        if not text_parts and record.doc_url:
            text_parts.append(
                (
                    record.doc_url,
                    f"该记录包含飞书在线文档链接：{record.doc_url}。"
                    "如需读取在线文档正文，请在飞书开放平台补充云文档读取权限。",
                )
            )

        chunks: list[DocumentChunk] = []
        for source_name, text in text_parts:
            for index, chunk_text in enumerate(split_text(text, self.chunk_size, self.chunk_overlap), start=1):
                raw_id = f"{record.record_id}:{source_name}:{index}:{chunk_text[:32]}"
                chunk_id = hashlib.sha1(raw_id.encode("utf-8")).hexdigest()
                chunks.append(
                    DocumentChunk(
                        chunk_id=chunk_id,
                        record_id=record.record_id,
                        title=record.title,
                        source=source_name,
                        content=chunk_text,
                        category=record.category,
                        updated_at_ms=record.updated_at_ms,
                    )
                )
        if not chunks:
            raise ValueError("记录中没有可解析的附件或文档内容")
        return chunks
