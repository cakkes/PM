import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from backend.db import get_board_payload, initialize_database, update_board_payload

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DEFAULT_DB_PATH = str(BASE_DIR / "data" / "pm.db")


def create_app(db_path: str | None = None) -> FastAPI:
    resolved_db_path = db_path or os.environ.get("PM_DB_PATH", DEFAULT_DB_PATH)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        initialize_database(app.state.db_path)
        yield

    app = FastAPI(lifespan=lifespan)
    app.state.db_path = resolved_db_path

    @app.get("/api/health")
    async def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/example")
    async def example() -> dict:
        return {"message": "hello from api"}

    @app.get("/api/board")
    async def get_board() -> dict:
        return get_board_payload(app.state.db_path)

    @app.put("/api/board")
    async def update_board(payload: dict) -> dict:
        try:
            return update_board_payload(app.state.db_path, payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="frontend")
    return app


app = create_app()
