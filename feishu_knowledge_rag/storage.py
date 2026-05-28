from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

from .models import Answer, DocumentChunk, FeishuRecord


class MetadataStore(Protocol):
    def initialize(self) -> None:
        ...

    def get_record_updated_at(self, record_id: str) -> int | None:
        ...

    def upsert_record(self, record: FeishuRecord, chunk_count: int, status: str, message: str = "") -> None:
        ...

    def save_question_answer(self, answer: Answer) -> None:
        ...

    def list_recent_answers(self, limit: int = 20) -> list[dict[str, str]]:
        ...


class JsonMetadataStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write({"records": {}, "answers": []})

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

    def save_question_answer(self, answer: Answer) -> None:
        data = self._read()
        data["answers"].insert(
            0,
            {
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

    def list_recent_answers(self, limit: int = 20) -> list[dict[str, str]]:
        data = self._read()
        return data["answers"][:limit]

    def _read(self) -> dict:
        self.initialize()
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
                    CREATE TABLE IF NOT EXISTS qa_history (
                        id BIGINT AUTO_INCREMENT PRIMARY KEY,
                        question TEXT NOT NULL,
                        answer MEDIUMTEXT NOT NULL,
                        sources JSON NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
                    """
                )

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

    def save_question_answer(self, answer: Answer) -> None:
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
                    "INSERT INTO qa_history (question, answer, sources) VALUES (%s, %s, %s)",
                    (answer.question, answer.answer, json.dumps(source_rows, ensure_ascii=False)),
                )

    def list_recent_answers(self, limit: int = 20) -> list[dict[str, str]]:
        with self._connect() as connection:
            with connection.cursor() as cursor:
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
