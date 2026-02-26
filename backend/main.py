from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI()


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/example")
async def example() -> dict:
    return {"message": "hello from api"}


app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="frontend")
