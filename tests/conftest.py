from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hub.core.config import Settings
from hub.main import create_app


PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings.create(
        base_dir=PROJECT_ROOT,
        db_path=tmp_path / "hub.db",
        log_dir=tmp_path / "logs",
    )


@pytest.fixture
def client(settings: Settings):
    with TestClient(create_app(settings)) as test_client:
        yield test_client
