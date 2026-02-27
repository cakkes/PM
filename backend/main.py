import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from fastapi.staticfiles import StaticFiles

from backend.ai import (
    build_chat_prompt,
    create_openrouter_client,
    get_anthropic_api_key,
    parse_json_object,
    validate_chat_payload,
)
from backend.chat_readiness import ChatReadinessChecker
from backend.db import (
    get_board_payload,
    initialize_database,
    list_board_summaries,
    update_board_payload,
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DEFAULT_DB_PATH = str(BASE_DIR / "data" / "pm.db")


class AITestRequest(BaseModel):
    prompt: str = "2+2"


class AITestResponse(BaseModel):
    model: str
    response: str


class AIChatHistoryItem(BaseModel):
    role: str
    content: str


class AIChatRequest(BaseModel):
    message: str
    history: list[AIChatHistoryItem] = Field(default_factory=list)
    board_id: str | None = None


class AIChatResponse(BaseModel):
    model: str
    assistant_message: str
    board_updated: bool
    board: dict


class BoardSummary(BaseModel):
    id: str
    title: str


class BoardsResponse(BaseModel):
    boards: list[BoardSummary]


class AIReadinessCheckResponse(BaseModel):
    name: str
    ok: bool
    detail: str
    resolved_ips: list[str]


class AIStatusResponse(BaseModel):
    chat_ready: bool
    status: str
    checks: list[AIReadinessCheckResponse]
    alternative_methods: list[str]


def create_chat_readiness_checker() -> ChatReadinessChecker:
    return ChatReadinessChecker(
        openrouter_api_key=os.environ.get("OPENROUTER_API_KEY", ""),
        anthropic_api_key=get_anthropic_api_key(),
    )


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
    async def get_board(board_id: str | None = Query(default=None)) -> dict:
        try:
            return get_board_payload(app.state.db_path, board_id=board_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/boards", response_model=BoardsResponse)
    async def get_boards() -> BoardsResponse:
        return BoardsResponse(boards=list_board_summaries(app.state.db_path))

    @app.put("/api/board")
    async def update_board(payload: dict) -> dict:
        try:
            return update_board_payload(app.state.db_path, payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/ai/status", response_model=AIStatusResponse)
    async def ai_status() -> AIStatusResponse:
        report = await create_chat_readiness_checker().check()
        return AIStatusResponse(**report.to_dict())

    @app.post("/api/ai/test", response_model=AITestResponse)
    async def ai_test(request: AITestRequest) -> AITestResponse:
        try:
            readiness = await create_chat_readiness_checker().check()
            if not readiness.chat_ready:
                raise HTTPException(status_code=503, detail=readiness.error_detail())
            result = await create_openrouter_client().chat_text(request.prompt)
            return AITestResponse(model=result.model, response=result.text)
        except ValueError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    @app.post("/api/ai/chat", response_model=AIChatResponse)
    async def ai_chat(request: AIChatRequest) -> AIChatResponse:
        if not request.message.strip():
            raise HTTPException(status_code=400, detail="message must not be empty.")

        try:
            readiness = await create_chat_readiness_checker().check()
            if not readiness.chat_ready:
                raise HTTPException(status_code=503, detail=readiness.error_detail())
            current_payload = get_board_payload(app.state.db_path, board_id=request.board_id)
            history = [{"role": item.role, "content": item.content} for item in request.history]
            prompt = build_chat_prompt(
                user_message=request.message,
                history=history,
                current_payload=current_payload,
            )
            ai_result = await create_openrouter_client().chat_text(prompt)
            structured = parse_json_object(ai_result.text)
            assistant_message, updated_board = validate_chat_payload(structured)

            board_updated = False
            final_board_id = current_payload["board"]["id"]
            if updated_board is not None:
                next_payload = {
                    "schema_version": current_payload["schema_version"],
                    "user": current_payload["user"],
                    "board": updated_board,
                }
                saved_payload = update_board_payload(app.state.db_path, next_payload)
                final_board_id = saved_payload["board"]["id"]
                board_updated = True

            final_payload = get_board_payload(app.state.db_path, board_id=final_board_id)
            return AIChatResponse(
                model=ai_result.model,
                assistant_message=assistant_message,
                board_updated=board_updated,
                board=final_payload["board"],
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="frontend")
    return app


app = create_app()
