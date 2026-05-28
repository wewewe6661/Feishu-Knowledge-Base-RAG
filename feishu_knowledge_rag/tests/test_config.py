from pathlib import Path

from feishu_knowledge_rag import config


def test_default_data_dir_stays_inside_project_package():
    assert config.DATA_DIR == Path(config.BASE_DIR) / "data"
