from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
ENV_FILE = BASE_DIR / ".env"


@dataclass(frozen=True)
class Settings:
    feishu_app_id: str
    feishu_app_secret: str
    feishu_app_token: str
    feishu_table_id: str
    llm_provider: str
    llm_api_key: str
    llm_base_url: str
    llm_model: str
    embedding_api_key: str
    embedding_base_url: str
    embedding_model: str
    embedding_dimensions: int | None
    chroma_collection: str
    mysql_host: str
    mysql_port: int
    mysql_user: str
    mysql_password: str
    mysql_database: str
    access_password: str
    vector_store_path: Path
    uploads_dir: Path
    chunk_size: int
    chunk_overlap: int

    @property
    def feishu_configured(self) -> bool:
        return all(
            [
                self.feishu_app_id,
                self.feishu_app_secret,
                self.feishu_app_token,
                self.feishu_table_id,
            ]
        )

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_api_key)

    @property
    def embedding_configured(self) -> bool:
        return bool(self.embedding_api_key)

    @property
    def mysql_configured(self) -> bool:
        return all([self.mysql_host, self.mysql_user, self.mysql_database])


def _int_env(name: str, default: int) -> int:
    value = os.getenv(name)
    if not value:
        return default
    return int(value)


def _optional_int_env(name: str) -> int | None:
    value = os.getenv(name)
    if not value:
        return None
    return int(value)


def _path_env(name: str, default: Path) -> Path:
    value = os.getenv(name)
    if not value:
        return default
    path = Path(value)
    if path.is_absolute():
        return path
    return BASE_DIR / path


def load_dotenv_file(path: Path = ENV_FILE) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def load_settings() -> Settings:
    load_dotenv_file()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    uploads_dir = DATA_DIR / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)

    return Settings(
        feishu_app_id=os.getenv("FEISHU_APP_ID", ""),
        feishu_app_secret=os.getenv("FEISHU_APP_SECRET", ""),
        feishu_app_token=os.getenv("FEISHU_APP_TOKEN", ""),
        feishu_table_id=os.getenv("FEISHU_TABLE_ID", ""),
        llm_provider=os.getenv("LLM_PROVIDER", "openai_compatible"),
        llm_api_key=os.getenv("LLM_API_KEY", ""),
        llm_base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
        llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        embedding_api_key=os.getenv("EMBEDDING_API_KEY", os.getenv("DASHSCOPE_API_KEY", "")),
        embedding_base_url=os.getenv("EMBEDDING_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
        embedding_model=os.getenv("EMBEDDING_MODEL", "text-embedding-v4"),
        embedding_dimensions=_optional_int_env("EMBEDDING_DIMENSIONS"),
        chroma_collection=os.getenv("CHROMA_COLLECTION", "feishu_knowledge_base"),
        mysql_host=os.getenv("MYSQL_HOST", ""),
        mysql_port=_int_env("MYSQL_PORT", 3306),
        mysql_user=os.getenv("MYSQL_USER", ""),
        mysql_password=os.getenv("MYSQL_PASSWORD", ""),
        mysql_database=os.getenv("MYSQL_DATABASE", ""),
        access_password=os.getenv("APP_ACCESS_PASSWORD", ""),
        vector_store_path=_path_env("VECTOR_STORE_PATH", DATA_DIR / "vector_store.json"),
        uploads_dir=_path_env("UPLOADS_DIR", uploads_dir),
        chunk_size=_int_env("CHUNK_SIZE", 800),
        chunk_overlap=_int_env("CHUNK_OVERLAP", 120),
    )
