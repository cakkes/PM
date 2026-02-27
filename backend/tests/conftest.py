from pathlib import Path

import pytest

from backend.main import create_app


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def app(tmp_path: Path):
    db_path = tmp_path / "pm-test.db"
    return create_app(db_path=str(db_path))
