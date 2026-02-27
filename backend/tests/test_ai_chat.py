import copy
import json

import httpx
import pytest

from backend.ai import AIResult, PRIMARY_MODEL


class _NotReadyReport:
    chat_ready = False
    status = "chat not ready"
    checks = []
    alternative_methods = []

    def error_detail(self) -> str:
        return "chat not ready: system_dns failed (Temporary failure in name resolution)"


class _NotReadyChecker:
    async def check(self) -> _NotReadyReport:
        return _NotReadyReport()


@pytest.mark.anyio
async def test_ai_chat_applies_board_update(app, monkeypatch: pytest.MonkeyPatch) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        current_payload = (await client.get("/api/board")).json()

    updated_board = copy.deepcopy(current_payload["board"])
    updated_board["columns"][0]["title"] = "Backlog Updated"
    ai_response = {
        "assistant_message": "Renamed the first column.",
        "board_updates": {"board": updated_board},
    }

    class FakeClient:
        async def chat_text(self, prompt: str) -> AIResult:
            return AIResult(model=PRIMARY_MODEL, text=json.dumps(ai_response))

    monkeypatch.setattr("backend.main.create_openrouter_client", lambda: FakeClient())

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        chat_response = await client.post(
            "/api/ai/chat",
            json={"message": "Rename first column", "history": []},
        )
        board_after = await client.get("/api/board")

    assert chat_response.status_code == 200
    payload = chat_response.json()
    assert payload["board_updated"] is True
    assert payload["assistant_message"] == "Renamed the first column."
    assert payload["board"]["columns"][0]["title"] == "Backlog Updated"
    assert board_after.json()["board"]["columns"][0]["title"] == "Backlog Updated"


@pytest.mark.anyio
async def test_ai_chat_can_create_new_board(app, monkeypatch: pytest.MonkeyPatch) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        current_payload = (await client.get("/api/board")).json()

    new_board = copy.deepcopy(current_payload["board"])
    new_board["id"] = "board_launch"
    new_board["title"] = "Launch Board"

    class FakeClient:
        async def chat_text(self, prompt: str) -> AIResult:
            return AIResult(
                model=PRIMARY_MODEL,
                text=json.dumps(
                    {
                        "assistant_message": "Created Launch Board.",
                        "board_updates": {"board": new_board},
                    }
                ),
            )

    monkeypatch.setattr("backend.main.create_openrouter_client", lambda: FakeClient())

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        chat_response = await client.post(
            "/api/ai/chat",
            json={"message": "Create a new launch board", "history": []},
        )
        board_after = await client.get("/api/board?board_id=board_launch")
        boards_after = await client.get("/api/boards")

    assert chat_response.status_code == 200
    payload = chat_response.json()
    assert payload["board_updated"] is True
    assert payload["board"]["id"] == "board_launch"
    assert board_after.status_code == 200
    assert board_after.json()["board"]["title"] == "Launch Board"
    assert len(boards_after.json()["boards"]) == 2


@pytest.mark.anyio
async def test_ai_chat_accepts_enveloped_board_update_payload(
    app, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        current_payload = (await client.get("/api/board")).json()

    updated_board = copy.deepcopy(current_payload["board"])
    updated_board["title"] = "Envelope Board"

    class FakeClient:
        async def chat_text(self, prompt: str) -> AIResult:
            return AIResult(
                model=PRIMARY_MODEL,
                text=json.dumps(
                    {
                        "assistant_message": "Updated with envelope shape.",
                        "board_updates": {
                            "board": {
                                "schema_version": current_payload["schema_version"],
                                "user": current_payload["user"],
                                "board": updated_board,
                            }
                        },
                    }
                ),
            )

    monkeypatch.setattr("backend.main.create_openrouter_client", lambda: FakeClient())

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            "/api/ai/chat",
            json={"message": "Rename board title", "history": []},
        )

    assert response.status_code == 200
    assert response.json()["board"]["title"] == "Envelope Board"


@pytest.mark.anyio
async def test_ai_chat_returns_503_when_readiness_fails(
    app, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "backend.main.create_chat_readiness_checker",
        lambda: _NotReadyChecker(),
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            "/api/ai/chat",
            json={"message": "Create a board", "history": []},
        )

    assert response.status_code == 503
    assert "chat not ready" in response.json()["detail"]


@pytest.mark.anyio
async def test_ai_chat_no_board_update(app, monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeClient:
        async def chat_text(self, prompt: str) -> AIResult:
            return AIResult(
                model=PRIMARY_MODEL,
                text=json.dumps(
                    {
                        "assistant_message": "No board changes needed.",
                        "board_updates": None,
                    }
                ),
            )

    monkeypatch.setattr("backend.main.create_openrouter_client", lambda: FakeClient())

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            "/api/ai/chat",
            json={"message": "Summarize board", "history": []},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["board_updated"] is False
    assert payload["assistant_message"] == "No board changes needed."


@pytest.mark.anyio
async def test_ai_chat_invalid_json_maps_to_400(app, monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeClient:
        async def chat_text(self, prompt: str) -> AIResult:
            return AIResult(model=PRIMARY_MODEL, text="not-json")

    monkeypatch.setattr("backend.main.create_openrouter_client", lambda: FakeClient())

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post("/api/ai/chat", json={"message": "2+2"})

    assert response.status_code == 400
    assert "valid JSON" in response.json()["detail"]


@pytest.mark.anyio
async def test_ai_chat_invalid_board_update_maps_to_400(
    app, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        current_payload = (await client.get("/api/board")).json()

    invalid_board = copy.deepcopy(current_payload["board"])
    invalid_board["columns"] = invalid_board["columns"][:4]

    class FakeClient:
        async def chat_text(self, prompt: str) -> AIResult:
            return AIResult(
                model=PRIMARY_MODEL,
                text=json.dumps(
                    {
                        "assistant_message": "Applied update.",
                        "board_updates": {"board": invalid_board},
                    }
                ),
            )

    monkeypatch.setattr("backend.main.create_openrouter_client", lambda: FakeClient())

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post("/api/ai/chat", json={"message": "Bad update"})

    assert response.status_code == 400
    assert "exactly 5 columns" in response.json()["detail"]


@pytest.mark.anyio
async def test_ai_chat_prompt_includes_history_and_board(
    app, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured_prompt = ""

    class FakeClient:
        async def chat_text(self, prompt: str) -> AIResult:
            nonlocal captured_prompt
            captured_prompt = prompt
            return AIResult(
                model=PRIMARY_MODEL,
                text=json.dumps(
                    {
                        "assistant_message": "No changes.",
                        "board_updates": None,
                    }
                ),
            )

    monkeypatch.setattr("backend.main.create_openrouter_client", lambda: FakeClient())

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            "/api/ai/chat",
            json={
                "message": "Move card one to done",
                "history": [
                    {"role": "user", "content": "Can you help me reorganize?"},
                    {"role": "assistant", "content": "Yes."},
                ],
            },
        )

    assert response.status_code == 200
    assert "Conversation history" in captured_prompt
    assert "user: Can you help me reorganize?" in captured_prompt
    assert "assistant: Yes." in captured_prompt
    assert "Current kanban JSON" in captured_prompt
    assert '"schema_version": "1.0"' in captured_prompt
