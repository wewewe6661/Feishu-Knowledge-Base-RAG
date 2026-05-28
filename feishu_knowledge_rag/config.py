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
    def mysql_configured(self) -> bool:
        return all([self.mysql_host, self.mysql_user, self.mysql_database])


def _int_env(name: str, default: int) -> int:
    value = os.getenv(name)
    if not value:
        return default
    return int(value)


def load_dotenv_file(path: Path = ENV_FILE) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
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
        llm_provider=os.getenv("LLM_PROVIDER", "cloud_server"),
        llm_api_key=os.getenv("LLM_API_KEY", ""),
        llm_base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
        llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        mysql_host=os.getenv("MYSQL_HOST", ""),
        mysql_port=_int_env("MYSQL_PORT", 3306),
        mysql_user=os.getenv("MYSQL_USER", ""),
        mysql_password=os.getenv("MYSQL_PASSWORD", ""),
        mysql_database=os.getenv("MYSQL_DATABASE", ""),
        access_password=os.getenv("CLOUD_SERVER_ACCESS_PASSWORD", os.getenv("DEMO_PASSWORD", "")),
        vector_store_path=Path(os.getenv("VECTOR_STORE_PATH", str(DATA_DIR / "vector_store.json"))),
        uploads_dir=Path(os.getenv("UPLOADS_DIR", str(uploads_dir))),
        chunk_size=_int_env("CHUNK_SIZE", 800),
        chunk_overlap=_int_env("CHUNK_OVERLAP", 120),
    )
