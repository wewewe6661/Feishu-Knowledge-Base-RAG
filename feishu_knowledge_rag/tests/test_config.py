from pathlib import Path

from feishu_knowledge_rag import config


def test_default_data_dir_stays_inside_project_package():
    assert config.DATA_DIR == Path(config.BASE_DIR) / "data"


def test_relative_data_paths_resolve_inside_project_package(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "VECTOR_STORE_PATH=data/vector_store.json\n"
        "UPLOADS_DIR=data/uploads\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "ENV_FILE", env_file)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("VECTOR_STORE_PATH", raising=False)
    monkeypatch.delenv("UPLOADS_DIR", raising=False)

    settings = config.load_settings()

    assert settings.vector_store_path == config.DATA_DIR / "vector_store.json"
    assert settings.uploads_dir == config.DATA_DIR / "uploads"
