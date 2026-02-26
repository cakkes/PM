import httpx
import anyio.to_thread
import pytest

from backend.main import app


@pytest.mark.anyio
async def test_root_serves_static_html(monkeypatch: pytest.MonkeyPatch) -> None:
    async def run_sync_inline(func, *args, **kwargs):
        return func(*args)

    # This environment blocks threadpool execution used by StaticFiles.
    monkeypatch.setattr(anyio.to_thread, "run_sync", run_sync_inline)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
