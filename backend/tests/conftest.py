from pathlib import Path

import pytest

from backend.db import initialize_database
from backend.main import create_app


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def app(tmp_path: Path):
    db_path = tmp_path / "pm-test.db"
    initialize_database(str(db_path))
    return create_app(db_path=str(db_path))


class _AlwaysReadyReport:
    def __init__(self) -> None:
        self.chat_ready = True
        self.status = "chat ready"
        self.checks: list = []
        self.alternative_methods: list[str] = []

    def to_dict(self) -> dict:
        return {
            "chat_ready": self.chat_ready,
            "status": self.status,
            "checks": self.checks,
            "alternative_methods": self.alternative_methods,
        }

    def error_detail(self) -> str:
        return "chat ready"


class _AlwaysReadyChecker:
    async def check(self) -> _AlwaysReadyReport:
        return _AlwaysReadyReport()


@pytest.fixture(autouse=True)
def stub_chat_readiness(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "backend.main.create_chat_readiness_checker",
        lambda: _AlwaysReadyChecker(),
    )
