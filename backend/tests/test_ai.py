import json
import os

import httpx
import pytest

from backend.ai import (
    ANTHROPIC_HAIKU_MODEL,
    FALLBACK_MODEL,
    PRIMARY_MODEL,
    AIResult,
    AnthropicClient,
    OpenRouterClient,
    ResilientAIClient,
)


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
async def test_resilient_client_falls_back_to_anthropic_haiku() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "openrouter.example/chat/completions" in url:
            return httpx.Response(503, json={"error": "openrouter unavailable"})
        if "anthropic.example/v1/messages" in url:
            return httpx.Response(
                200,
                json={
                    "content": [{"type": "text", "text": "4"}],
                },
            )
        return httpx.Response(400, json={"error": "unexpected url"})

    transport = httpx.MockTransport(handler)
    resilient_client = ResilientAIClient(
        openrouter_client=OpenRouterClient(
            api_key="openrouter-key",
            base_url="https://openrouter.example/chat/completions",
            transport=transport,
        ),
        anthropic_client=AnthropicClient(
            api_key="anthropic-key",
            model=ANTHROPIC_HAIKU_MODEL,
            base_url="https://anthropic.example/v1/messages",
            transport=transport,
        ),
    )
    result = await resilient_client.chat_text("2+2")

    assert result.model == f"anthropic/{ANTHROPIC_HAIKU_MODEL}"
    assert result.text == "4"


@pytest.mark.anyio
async def test_ai_status_endpoint_reports_chat_ready(app) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.get("/api/ai/status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["chat_ready"] is True
    assert payload["status"] == "chat ready"


@pytest.mark.anyio
async def test_ai_status_endpoint_reports_not_ready(
    app, monkeypatch: pytest.MonkeyPatch
) -> None:
    class NotReadyReport:
        chat_ready = False
        status = "chat not ready"
        checks = []
        alternative_methods = ["System DNS resolution"]

        def to_dict(self) -> dict:
            return {
                "chat_ready": self.chat_ready,
                "status": self.status,
                "checks": self.checks,
                "alternative_methods": self.alternative_methods,
            }

        def error_detail(self) -> str:
            return "chat not ready: system_dns failed (Temporary failure in name resolution)"

    class NotReadyChecker:
        async def check(self) -> NotReadyReport:
            return NotReadyReport()

    monkeypatch.setattr(
        "backend.main.create_chat_readiness_checker",
        lambda: NotReadyChecker(),
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.get("/api/ai/status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["chat_ready"] is False
    assert payload["status"] == "chat not ready"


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
async def test_ai_test_endpoint_returns_503_when_readiness_fails(
    app, monkeypatch: pytest.MonkeyPatch
) -> None:
    class NotReadyReport:
        chat_ready = False
        status = "chat not ready"
        checks = []
        alternative_methods = []

        def error_detail(self) -> str:
            return "chat not ready: system_dns failed (Temporary failure in name resolution)"

    class NotReadyChecker:
        async def check(self) -> NotReadyReport:
            return NotReadyReport()

    monkeypatch.setattr(
        "backend.main.create_chat_readiness_checker",
        lambda: NotReadyChecker(),
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post("/api/ai/test", json={"prompt": "2+2"})

    assert response.status_code == 503
    assert "chat not ready" in response.json()["detail"]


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
