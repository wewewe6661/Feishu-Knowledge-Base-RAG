from pathlib import Path

from feishu_knowledge_rag.config import load_dotenv_file


def test_load_dotenv_file_reads_key_value_pairs(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "FEISHU_APP_ID=cli_test\n"
        "LLM_BASE_URL = https://api.deepseek.com\n"
        "EMPTY_VALUE=\n",
        encoding="utf-8",
    )

    monkeypatch.delenv("FEISHU_APP_ID", raising=False)
    monkeypatch.delenv("LLM_BASE_URL", raising=False)

    load_dotenv_file(env_file)

    import os

    assert os.getenv("FEISHU_APP_ID") == "cli_test"
    assert os.getenv("LLM_BASE_URL") == "https://api.deepseek.com"


def test_load_dotenv_file_does_not_override_existing_env(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("LLM_MODEL=from_file\n", encoding="utf-8")
    monkeypatch.setenv("LLM_MODEL", "from_shell")

    load_dotenv_file(env_file)

    import os

    assert os.getenv("LLM_MODEL") == "from_shell"


def test_load_dotenv_file_reads_utf8_bom_files(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("FEISHU_APP_ID=cli_test\n", encoding="utf-8-sig")
    monkeypatch.delenv("FEISHU_APP_ID", raising=False)

    load_dotenv_file(env_file)

    import os

    assert os.getenv("FEISHU_APP_ID") == "cli_test"
