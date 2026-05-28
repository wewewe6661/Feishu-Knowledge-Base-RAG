from __future__ import annotations

from typing import Any

from .models import FeishuAttachment, FeishuRecord


def _field_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, dict):
        if "link" in value:
            return str(value.get("link") or "")
        if "text" in value:
            return str(value.get("text") or "")
        if "name" in value:
            return str(value.get("name") or "")
        return ""
    if isinstance(value, list):
        parts = []
        for item in value:
            if isinstance(item, dict):
                parts.append(str(item.get("text") or item.get("name") or item.get("link") or ""))
            else:
                parts.append(str(item))
        return "".join(parts).strip()
    return str(value)


def _field_link(value: Any) -> str | None:
    if isinstance(value, dict):
        return value.get("link") or value.get("url")
    if isinstance(value, list):
        for item in value:
            link = _field_link(item)
            if link:
                return link
    if isinstance(value, str) and value.startswith(("http://", "https://")):
        return value
    return None


def _field_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _field_attachments(value: Any) -> list[FeishuAttachment]:
    if not isinstance(value, list):
        return []

    attachments: list[FeishuAttachment] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        file_token = item.get("file_token") or item.get("token")
        if not file_token:
            continue
        attachments.append(
            FeishuAttachment(
                file_token=str(file_token),
                name=str(item.get("name") or item.get("file_name") or file_token),
            )
        )
    return attachments


def parse_bitable_record(raw: dict[str, Any]) -> FeishuRecord:
    fields = raw.get("fields") or {}
    record_id = str(raw.get("record_id") or raw.get("id") or "")
    title = _field_text(fields.get("文档标题") or fields.get("标题") or fields.get("title")) or record_id
    category = _field_text(fields.get("分类") or fields.get("category"))
    updated_at_ms = _field_int(
        fields.get("更新时间")
        or fields.get("updated_at")
        or fields.get("最后更新时间")
        or raw.get("updated_time")
    )
    doc_url = _field_link(fields.get("文档链接") or fields.get("链接") or fields.get("doc_url"))
    content = _field_text(fields.get("文档内容") or fields.get("内容") or fields.get("content"))

    return FeishuRecord(
        record_id=record_id,
        title=title,
        category=category,
        updated_at_ms=updated_at_ms,
        attachments=_field_attachments(fields.get("附件") or fields.get("attachments")),
        doc_url=doc_url,
        content=content,
    )


class FeishuClient:
    """Small Feishu Open Platform client for the demo app.

    Real deployments should grant the app only the minimum Bitable, Drive, and
    Docs permissions required by the demo knowledge base.
    """

    def __init__(self, app_id: str, app_secret: str, base_url: str = "https://open.feishu.cn") -> None:
        self.app_id = app_id
        self.app_secret = app_secret
        self.base_url = base_url.rstrip("/")
        self._tenant_access_token: str | None = None

    def get_tenant_access_token(self) -> str:
        import httpx

        if self._tenant_access_token:
            return self._tenant_access_token

        response = httpx.post(
            f"{self.base_url}/open-apis/auth/v3/tenant_access_token/internal",
            json={"app_id": self.app_id, "app_secret": self.app_secret},
            timeout=20,
        )
        response.raise_for_status()
        data = response.json()
        if data.get("code") != 0:
            raise RuntimeError(f"Feishu token error: {data.get('msg') or data}")
        self._tenant_access_token = data["tenant_access_token"]
        return self._tenant_access_token

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.get_tenant_access_token()}"}

    def list_records(self, app_token: str, table_id: str, page_size: int = 100) -> list[FeishuRecord]:
        import httpx

        records: list[FeishuRecord] = []
        page_token: str | None = None
        while True:
            params: dict[str, Any] = {"page_size": page_size}
            if page_token:
                params["page_token"] = page_token
            response = httpx.get(
                f"{self.base_url}/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/records",
                headers=self._headers(),
                params=params,
                timeout=30,
            )
            response.raise_for_status()
            payload = response.json()
            if payload.get("code") != 0:
                raise RuntimeError(f"Feishu bitable error: {payload.get('msg') or payload}")
            data = payload.get("data") or {}
            records.extend(parse_bitable_record(item) for item in data.get("items") or [])
            if not data.get("has_more"):
                break
            page_token = data.get("page_token")
        return records

    def download_media(self, file_token: str) -> bytes:
        import httpx

        response = httpx.get(
            f"{self.base_url}/open-apis/drive/v1/medias/{file_token}/download",
            headers=self._headers(),
            timeout=60,
        )
        response.raise_for_status()
        return response.content
