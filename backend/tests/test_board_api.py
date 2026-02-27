import httpx
import pytest


@pytest.mark.anyio
async def test_get_boards_returns_list(app) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.get("/api/boards")

    assert response.status_code == 200
    payload = response.json()
    assert payload["boards"]
    assert payload["boards"][0]["id"] == "board_user_1"


@pytest.mark.anyio
async def test_get_board_returns_schema_shape(app) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.get("/api/board")

    assert response.status_code == 200
    payload = response.json()
    assert payload["schema_version"] == "1.0"
    assert payload["user"]["username"] == "user"
    assert len(payload["board"]["columns"]) == 5
    assert len(payload["board"]["cards"]) == 8


@pytest.mark.anyio
async def test_put_board_updates_and_persists(app) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        start = (await client.get("/api/board")).json()

        start["board"]["title"] = "Roadmap Board"
        start["board"]["columns"][1]["title"] = "Discovery Queue"
        target_column_id = start["board"]["columns"][1]["id"]
        start["board"]["cards"] = [
            {
                "id": "card_api_1",
                "column_id": target_column_id,
                "title": "Add board API tests",
                "details": "Cover get and put board routes.",
                "position": 0,
            }
        ]

        update_response = await client.put("/api/board", json=start)
        read_after = await client.get("/api/board")

    assert update_response.status_code == 200
    updated = update_response.json()
    assert updated["board"]["title"] == "Roadmap Board"
    assert updated["board"]["columns"][1]["title"] == "Discovery Queue"
    assert len(updated["board"]["cards"]) == 1
    assert updated["board"]["cards"][0]["id"] == "card_api_1"

    persisted = read_after.json()
    assert persisted["board"]["title"] == "Roadmap Board"
    assert persisted["board"]["columns"][1]["title"] == "Discovery Queue"
    assert len(persisted["board"]["cards"]) == 1


@pytest.mark.anyio
async def test_put_board_creates_new_board_and_get_by_id(app) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        payload = (await client.get("/api/board")).json()
        payload["board"]["id"] = "board_marketing"
        payload["board"]["title"] = "Marketing Board"

        create_response = await client.put("/api/board", json=payload)
        created_board = await client.get("/api/board?board_id=board_marketing")
        board_list = await client.get("/api/boards")

    assert create_response.status_code == 200
    assert create_response.json()["board"]["id"] == "board_marketing"
    assert created_board.status_code == 200
    assert created_board.json()["board"]["title"] == "Marketing Board"
    assert len(board_list.json()["boards"]) == 2


@pytest.mark.anyio
async def test_put_board_rejects_invalid_columns(app) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        payload = (await client.get("/api/board")).json()
        payload["board"]["columns"] = payload["board"]["columns"][:4]
        response = await client.put("/api/board", json=payload)

    assert response.status_code == 400
    assert "exactly 5 columns" in response.json()["detail"]
