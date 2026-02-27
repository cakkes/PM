import json
import os

import httpx
import pytest

from backend.ai import FALLBACK_MODEL, PRIMARY_MODEL, AIResult, OpenRouterClient


@pytest.mark.anyio
async def test_openrouter_client_falls_back_to_paid_model() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content.decode("utf-8"))
        model = payload["model"]
        if model == PRIMARY_MODEL:
            return httpx.Response(503, json={"error": "free model unavailable"})
        if model == FALLBACK_MODEL:
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": "4"}}]},
            )
        return httpx.Response(400, json={"error": "unexpected model"})

    client = OpenRouterClient(
        api_key="test-key",
        base_url="https://openrouter.example/chat/completions",
        transport=httpx.MockTransport(handler),
    )
    result = await client.chat_text("2+2")
    assert result.model == FALLBACK_MODEL
    assert result.text == "4"


@pytest.mark.anyio
async def test_ai_test_endpoint_returns_response(app, monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeClient:
        async def chat_text(self, prompt: str) -> AIResult:
            return AIResult(model=PRIMARY_MODEL, text=f"Answer for: {prompt}")

    monkeypatch.setattr("backend.main.create_openrouter_client", lambda: FakeClient())

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post("/api/ai/test", json={"prompt": "2+2"})

    assert response.status_code == 200
    data = response.json()
    assert data["model"] == PRIMARY_MODEL
    assert data["response"] == "Answer for: 2+2"


@pytest.mark.anyio
async def test_ai_test_endpoint_configuration_error_maps_to_500(
    app, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken_factory():
        raise ValueError("OPENROUTER_API_KEY is not configured.")

    monkeypatch.setattr("backend.main.create_openrouter_client", broken_factory)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post("/api/ai/test", json={"prompt": "2+2"})

    assert response.status_code == 500
    assert "OPENROUTER_API_KEY" in response.json()["detail"]


@pytest.mark.anyio
async def test_ai_test_endpoint_upstream_error_maps_to_502(
    app, monkeypatch: pytest.MonkeyPatch
) -> None:
    class BrokenClient:
        async def chat_text(self, prompt: str) -> AIResult:
            raise RuntimeError("Upstream failure")

    monkeypatch.setattr("backend.main.create_openrouter_client", lambda: BrokenClient())

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post("/api/ai/test", json={"prompt": "2+2"})

    assert response.status_code == 502
    assert "Upstream failure" in response.json()["detail"]


@pytest.mark.anyio
async def test_ai_test_endpoint_live_with_openrouter_key(app) -> None:
    if os.getenv("RUN_OPENROUTER_INTEGRATION") != "1":
        pytest.skip("Set RUN_OPENROUTER_INTEGRATION=1 to run live OpenRouter integration.")
    if not os.getenv("OPENROUTER_API_KEY"):
        pytest.skip("OPENROUTER_API_KEY is required for live integration test.")

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
        timeout=90.0,
    ) as client:
        response = await client.post("/api/ai/test", json={"prompt": "2+2"})

    assert response.status_code == 200
    payload = response.json()
    assert isinstance(payload["response"], str)
    assert payload["response"].strip() != ""
