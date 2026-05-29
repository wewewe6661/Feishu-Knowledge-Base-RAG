from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from .models import Answer, DocumentChunk, FeishuRecord


def build_conversation_title(question: str) -> str:
    title = question.strip().replace("\n", " ")
    return title[:30] if title else "新的会话"


class MetadataStore(Protocol):
    def initialize(self) -> None:
        ...

    def get_record_updated_at(self, record_id: str) -> int | None:
        ...

    def upsert_record(self, record: FeishuRecord, chunk_count: int, status: str, message: str = "") -> None:
        ...

    def save_question_answer(self, answer: Answer) -> None:
        ...

    def list_recent_answers(self, limit: int = 20, conversation_id: str | None = None) -> list[dict[str, str]]:
        ...

    def create_conversation(self, title: str = "新的会话") -> str:
        ...

    def list_conversations(self, limit: int = 30) -> list[dict[str, str]]:
        ...

    def delete_conversation(self, conversation_id: str) -> None:
        ...


class JsonMetadataStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write({"records": {}, "answers": [], "conversations": []})
            return
        data = self._read_raw()
        data.setdefault("records", {})
        data.setdefault("answers", [])
        data.setdefault("conversations", [])
        self._write(data)

    def get_record_updated_at(self, record_id: str) -> int | None:
        data = self._read()
        record = data["records"].get(record_id)
        if not record:
            return None
        return record.get("updated_at_ms")

    def upsert_record(self, record: FeishuRecord, chunk_count: int, status: str, message: str = "") -> None:
        data = self._read()
        data["records"][record.record_id] = {
            "title": record.title,
            "category": record.category,
            "updated_at_ms": record.updated_at_ms,
            "chunk_count": chunk_count,
            "status": status,
            "message": message,
        }
        self._write(data)

    def save_question_answer(self, answer: Answer, conversation_id: str | None = None) -> None:
        data = self._read()
        conversation_id = conversation_id or self.create_conversation()
        self._touch_conversation(data, conversation_id, answer.question, answer.created_at.isoformat(timespec="seconds"))
        data["answers"].insert(
            0,
            {
                "conversation_id": conversation_id,
                "question": answer.question,
                "answer": answer.answer,
                "created_at": answer.created_at.isoformat(timespec="seconds"),
                "sources": json.dumps(
                    [
                        {
                            "title": result.chunk.title,
                            "source": result.chunk.source,
                            "score": result.score,
                        }
                        for result in answer.sources
                    ],
                    ensure_ascii=False,
                ),
            },
        )
        data["answers"] = data["answers"][:100]
        self._write(data)

    def list_recent_answers(self, limit: int = 20, conversation_id: str | None = None) -> list[dict[str, str]]:
        data = self._read()
        answers = data["answers"]
        if conversation_id:
            answers = [row for row in answers if row.get("conversation_id") == conversation_id]
        return answers[:limit]

    def create_conversation(self, title: str = "新的会话") -> str:
        data = self._read()
        conversation_id = uuid4().hex
        now = ""
        data["conversations"].insert(
            0,
            {
                "id": conversation_id,
                "title": title or "新的会话",
                "created_at": now,
                "updated_at": now,
            },
        )
        self._write(data)
        return conversation_id

    def list_conversations(self, limit: int = 30) -> list[dict[str, str]]:
        data = self._read()
        return data["conversations"][:limit]

    def delete_conversation(self, conversation_id: str) -> None:
        data = self._read()
        data["conversations"] = [row for row in data["conversations"] if row.get("id") != conversation_id]
        data["answers"] = [row for row in data["answers"] if row.get("conversation_id") != conversation_id]
        self._write(data)

    def _touch_conversation(self, data: dict, conversation_id: str, question: str, updated_at: str) -> None:
        for conversation in data["conversations"]:
            if conversation.get("id") == conversation_id:
                if conversation.get("title") == "新的会话":
                    conversation["title"] = build_conversation_title(question)
                conversation["updated_at"] = updated_at
                data["conversations"].remove(conversation)
                data["conversations"].insert(0, conversation)
                return
        data["conversations"].insert(
            0,
            {
                "id": conversation_id,
                "title": build_conversation_title(question),
                "created_at": updated_at,
                "updated_at": updated_at,
            },
        )

    def _read(self) -> dict:
        self.initialize()
        return self._read_raw()

    def _read_raw(self) -> dict:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _write(self, data: dict) -> None:
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


class MySQLMetadataStore:
    def __init__(self, host: str, port: int, user: str, password: str, database: str) -> None:
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.database = database

    def _connect(self):
        try:
            import pymysql
        except ImportError as exc:
            raise RuntimeError("请先安装 pymysql：pip install pymysql") from exc

        return pymysql.connect(
            host=self.host,
            port=self.port,
            user=self.user,
            password=self.password,
            database=self.database,
            charset="utf8mb4",
            autocommit=True,
            cursorclass=pymysql.cursors.DictCursor,
        )

    def initialize(self) -> None:
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS documents (
                        record_id VARCHAR(128) PRIMARY KEY,
                        title VARCHAR(255) NOT NULL,
                        category VARCHAR(128) DEFAULT '',
                        updated_at_ms BIGINT NULL,
                        chunk_count INT DEFAULT 0,
                        status VARCHAR(32) NOT NULL,
                        message TEXT,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
                    """
                )
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS conversations (
                        id VARCHAR(64) PRIMARY KEY,
                        title VARCHAR(255) NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
                    """
                )
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS qa_history (
                        id BIGINT AUTO_INCREMENT PRIMARY KEY,
                        conversation_id VARCHAR(64) DEFAULT NULL,
                        question TEXT NOT NULL,
                        answer MEDIUMTEXT NOT NULL,
                        sources JSON NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        INDEX idx_qa_history_conversation_id (conversation_id)
                    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
                    """
                )
                self._migrate_conversations(cursor)

    def _migrate_conversations(self, cursor) -> None:
        cursor.execute("SHOW COLUMNS FROM qa_history LIKE %s", ("conversation_id",))
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE qa_history ADD COLUMN conversation_id VARCHAR(64) DEFAULT NULL AFTER id")

        cursor.execute("SHOW INDEX FROM qa_history WHERE Key_name=%s", ("idx_qa_history_conversation_id",))
        if not cursor.fetchone():
            cursor.execute("CREATE INDEX idx_qa_history_conversation_id ON qa_history (conversation_id)")

    def get_record_updated_at(self, record_id: str) -> int | None:
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT updated_at_ms FROM documents WHERE record_id=%s", (record_id,))
                row = cursor.fetchone()
        return None if not row else row["updated_at_ms"]

    def upsert_record(self, record: FeishuRecord, chunk_count: int, status: str, message: str = "") -> None:
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO documents
                        (record_id, title, category, updated_at_ms, chunk_count, status, message)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        title=VALUES(title),
                        category=VALUES(category),
                        updated_at_ms=VALUES(updated_at_ms),
                        chunk_count=VALUES(chunk_count),
                        status=VALUES(status),
                        message=VALUES(message)
                    """,
                    (
                        record.record_id,
                        record.title,
                        record.category,
                        record.updated_at_ms,
                        chunk_count,
                        status,
                        message,
                    ),
                )

    def save_question_answer(self, answer: Answer, conversation_id: str | None = None) -> None:
        conversation_id = conversation_id or self.create_conversation()
        self._touch_conversation(conversation_id, answer.question)
        source_rows = [
            {
                "title": result.chunk.title,
                "source": result.chunk.source,
                "score": round(result.score, 4),
            }
            for result in answer.sources
        ]
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO qa_history (conversation_id, question, answer, sources) VALUES (%s, %s, %s, %s)",
                    (conversation_id, answer.question, answer.answer, json.dumps(source_rows, ensure_ascii=False)),
                )

    def list_recent_answers(self, limit: int = 20, conversation_id: str | None = None) -> list[dict[str, str]]:
        with self._connect() as connection:
            with connection.cursor() as cursor:
                if conversation_id:
                    cursor.execute(
                        """
                        SELECT question, answer, sources, DATE_FORMAT(created_at, '%%Y-%%m-%%d %%H:%%i:%%s') AS created_at
                        FROM qa_history
                        WHERE conversation_id=%s
                        ORDER BY id DESC
                        LIMIT %s
                        """,
                        (conversation_id, limit),
                    )
                else:
                    cursor.execute(
                        """
                        SELECT question, answer, sources, DATE_FORMAT(created_at, '%%Y-%%m-%%d %%H:%%i:%%s') AS created_at
                        FROM qa_history
                        ORDER BY id DESC
                        LIMIT %s
                        """,
                        (limit,),
                    )
                return list(cursor.fetchall())

    def create_conversation(self, title: str = "新的会话") -> str:
        conversation_id = uuid4().hex
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO conversations (id, title) VALUES (%s, %s)",
                    (conversation_id, title or "新的会话"),
                )
        return conversation_id

    def list_conversations(self, limit: int = 30) -> list[dict[str, str]]:
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, title, DATE_FORMAT(updated_at, '%%Y-%%m-%%d %%H:%%i:%%s') AS updated_at
                    FROM conversations
                    ORDER BY updated_at DESC
                    LIMIT %s
                    """,
                    (limit,),
                )
                return list(cursor.fetchall())

    def delete_conversation(self, conversation_id: str) -> None:
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("DELETE FROM qa_history WHERE conversation_id=%s", (conversation_id,))
                cursor.execute("DELETE FROM conversations WHERE id=%s", (conversation_id,))

    def _touch_conversation(self, conversation_id: str, question: str) -> None:
        with self._connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT title FROM conversations WHERE id=%s", (conversation_id,))
                row = cursor.fetchone()
                title = build_conversation_title(question)
                if row:
                    if row["title"] == "新的会话":
                        cursor.execute(
                            "UPDATE conversations SET title=%s, updated_at=CURRENT_TIMESTAMP WHERE id=%s",
                            (title, conversation_id),
                        )
                    else:
                        cursor.execute(
                            "UPDATE conversations SET updated_at=CURRENT_TIMESTAMP WHERE id=%s",
                            (conversation_id,),
                        )
                    return
                cursor.execute(
                    "INSERT INTO conversations (id, title) VALUES (%s, %s)",
                    (conversation_id, title),
                )


def create_metadata_store(settings) -> MetadataStore:
    if settings.mysql_configured:
        return MySQLMetadataStore(
            host=settings.mysql_host,
            port=settings.mysql_port,
            user=settings.mysql_user,
            password=settings.mysql_password,
            database=settings.mysql_database,
        )
    return JsonMetadataStore(Path(settings.vector_store_path).with_name("metadata.json"))
