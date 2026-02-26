import httpx
import pytest

from backend.main import app


@pytest.mark.anyio
async def test_example() -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.get("/api/example")
    assert response.status_code == 200
    assert response.json() == {"message": "hello from api"}
