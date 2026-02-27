import socket

import httpx
import pytest

from backend.chat_readiness import ChatReadinessChecker


@pytest.mark.anyio
async def test_chat_readiness_reports_ready_when_checks_pass(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(None, None, None, None, ("104.18.0.1", 443))],
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if "1.1.1.1/dns-query" in str(request.url):
            return httpx.Response(200, json={"Status": 0, "Answer": [{"data": "104.18.0.1"}]})
        if "dns.google/resolve" in str(request.url):
            return httpx.Response(200, json={"Status": 0, "Answer": [{"data": "104.18.0.2"}]})
        if "openrouter.ai/api/v1/models" in str(request.url):
            return httpx.Response(200, json={"data": []})
        if "api.anthropic.com/v1/models" in str(request.url):
            return httpx.Response(200, json={"data": []})
        return httpx.Response(404)

    checker = ChatReadinessChecker(
        openrouter_api_key="openrouter-key",
        anthropic_api_key="anthropic-key",
        transport=httpx.MockTransport(handler),
    )

    report = await checker.check()

    assert report.chat_ready is True
    assert report.status == "chat ready"
    checks = {check.name: check for check in report.checks}
    assert checks["openrouter_reachability"].ok is True
    assert checks["anthropic_reachability"].ok is True


@pytest.mark.anyio
async def test_chat_readiness_stays_ready_when_system_dns_fails_but_doh_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken_getaddrinfo(*args, **kwargs):
        raise socket.gaierror(-3, "Temporary failure in name resolution")

    monkeypatch.setattr(socket, "getaddrinfo", broken_getaddrinfo)

    def handler(request: httpx.Request) -> httpx.Response:
        if "1.1.1.1/dns-query" in str(request.url):
            return httpx.Response(200, json={"Status": 0, "Answer": [{"data": "104.18.0.1"}]})
        if "dns.google/resolve" in str(request.url):
            return httpx.Response(200, json={"Status": 0, "Answer": [{"data": "104.18.0.2"}]})
        if "openrouter.ai/api/v1/models" in str(request.url):
            return httpx.Response(200, json={"data": []})
        if "api.anthropic.com/v1/models" in str(request.url):
            return httpx.Response(200, json={"data": []})
        return httpx.Response(404)

    checker = ChatReadinessChecker(
        openrouter_api_key="openrouter-key",
        anthropic_api_key="anthropic-key",
        transport=httpx.MockTransport(handler),
    )

    report = await checker.check()

    assert report.chat_ready is True
    assert report.status == "chat ready"
    assert "Cloudflare DNS-over-HTTPS (1.1.1.1)" in report.alternative_methods


@pytest.mark.anyio
async def test_chat_readiness_reports_not_ready_without_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(None, None, None, None, ("104.18.0.1", 443))],
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if "1.1.1.1/dns-query" in str(request.url):
            return httpx.Response(200, json={"Status": 0, "Answer": [{"data": "104.18.0.1"}]})
        if "dns.google/resolve" in str(request.url):
            return httpx.Response(200, json={"Status": 0, "Answer": [{"data": "104.18.0.2"}]})
        if "openrouter.ai/api/v1/models" in str(request.url):
            return httpx.Response(401, json={"error": "missing api key"})
        return httpx.Response(404)

    checker = ChatReadinessChecker(
        openrouter_api_key="",
        anthropic_api_key="",
        transport=httpx.MockTransport(handler),
    )

    report = await checker.check()

    assert report.chat_ready is False
    assert report.status == "chat not ready"
    assert "OPENROUTER_API_KEY and ANTHROPIC_API_KEY are missing" in report.error_detail()


@pytest.mark.anyio
async def test_chat_readiness_is_ready_when_openrouter_fails_but_anthropic_is_reachable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(None, None, None, None, ("104.18.0.1", 443))],
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if "1.1.1.1/dns-query" in str(request.url):
            return httpx.Response(200, json={"Status": 0, "Answer": [{"data": "104.18.0.1"}]})
        if "dns.google/resolve" in str(request.url):
            return httpx.Response(200, json={"Status": 0, "Answer": [{"data": "104.18.0.2"}]})
        if "openrouter.ai/api/v1/models" in str(request.url):
            return httpx.Response(503, json={"error": "down"})
        if "api.anthropic.com/v1/models" in str(request.url):
            return httpx.Response(200, json={"data": []})
        return httpx.Response(404)

    checker = ChatReadinessChecker(
        openrouter_api_key="openrouter-key",
        anthropic_api_key="anthropic-key",
        transport=httpx.MockTransport(handler),
    )

    report = await checker.check()
    checks = {check.name: check for check in report.checks}

    assert report.chat_ready is True
    assert report.status == "chat ready"
    assert checks["openrouter_reachability"].ok is False
    assert checks["anthropic_reachability"].ok is True
