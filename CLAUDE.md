# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A local-first Project Management MVP with a login-gated Kanban board, SQLite persistence, drag-and-drop card editing, and an AI chat sidebar that can update board state. Runs as a single Docker container.

- **Frontend**: Next.js 16 + React 19 + TypeScript, built to static files
- **Backend**: Python FastAPI serving the static frontend at `/` and API at `/api/*`
- **Database**: SQLite at `backend/data/pm.db` (or `PM_DB_PATH` env override)
- **AI**: OpenRouter (primary) with Anthropic Haiku fallback

## Coding Standards

- No over-engineering, no unnecessary defensive programming, no extra features
- No emojis ever
- Identify root cause before fixing; prove with evidence, then fix
- Keep README and docs minimal

## Commands

### Backend

```bash
# Run backend tests (from repo root)
.venv/bin/pytest -q backend/tests

# Run a single test file
.venv/bin/pytest -q backend/tests/test_db.py

# Run live AI integration test (requires .env with API key)
set -a; source .env; set +a
RUN_OPENROUTER_INTEGRATION=1 .venv/bin/pytest -q backend/tests/test_ai.py -k live

# Start backend locally (outside Docker, from repo root)
.venv/bin/uvicorn backend.main:app --reload
```

### Frontend

```bash
# From repo root, prefix all npm commands with --prefix frontend
npm --prefix frontend run test:unit     # Vitest unit tests
npm --prefix frontend run test:unit:watch  # Watch mode
npm --prefix frontend run lint          # ESLint
npm --prefix frontend run test:e2e      # Playwright E2E (needs running app)
npm --prefix frontend run build         # Next.js static export

# Run E2E against Docker app
PLAYWRIGHT_BASE_URL=http://127.0.0.1:8000 npm --prefix frontend run test:e2e
```

### Docker

```bash
./scripts/start-linux.sh    # Build and run Docker container
./scripts/stop-linux.sh     # Stop container
./scripts/validate-all.sh   # Full validation (Docker + all tests + lint)
./scripts/validate-all.sh --no-docker --no-e2e  # Fast: backend + frontend unit + lint only
```

App runs at `http://localhost:8000`. Login: `user` / `password`.

### Environment

```
OPENROUTER_API_KEY=...      # Primary AI provider
ANTHROPIC_API_KEY=...       # Fallback AI provider (also accepts ANTRHOPIC_API_KEY)
ANTHROPIC_HAIKU_MODEL=...   # Override Haiku model (default: claude-3-5-haiku-latest)
PM_DB_PATH=...              # Override SQLite path
```

## Architecture

### Request Flow

Browser → FastAPI (`backend/main.py`) → `backend/db.py` (SQLite) or `backend/ai.py` (AI providers)

The Next.js frontend is compiled to static files and mounted at `/` by FastAPI's `StaticFiles`. In development, Next.js dev server runs separately and proxies API calls.

### Backend Modules

- **`backend/main.py`**: FastAPI app factory (`create_app()`), all API route definitions, Pydantic request/response models
- **`backend/db.py`**: All SQLite logic — schema init, migration, seed data, full board read/write. Board state is always stored and returned as a complete snapshot (no partial updates); `update_board_payload` replaces all columns and cards for a board
- **`backend/ai.py`**: `OpenRouterClient`, `AnthropicClient`, `ResilientAIClient` (failover), prompt construction, JSON parsing and validation of AI responses
- **`backend/chat_readiness.py`**: DNS + provider reachability checks for `GET /api/ai/status`

### Frontend Modules

- **`src/lib/kanban.ts`**: All types (`BoardData`, `ApiBoardPayload`, etc.) and pure conversion functions between API format and UI format. `boardDataFromPayload` / `boardPayloadFromData` are the canonical bridge. `moveCard` handles drag-and-drop column logic
- **`src/app/page.tsx`**: Top-level auth gate (localStorage-based, credentials `user`/`password` hardcoded client-side)
- **`src/components/KanbanBoard.tsx`**: Main board component — fetches board from API, handles optimistic updates, renders columns and AI chat sidebar
- **`src/components/AIChatSidebar.tsx`**: Chat UI, calls `POST /api/ai/chat`, updates board on `board_updated: true` response

### Board Data Model

The API payload shape (canonical for both API and AI prompts):
```json
{
  "schema_version": "1.0",
  "user": { "id": "user_1", "username": "user" },
  "board": {
    "id": "board_user_1",
    "title": "My Project Board",
    "columns": [{ "id": "...", "title": "...", "position": 0 }],
    "cards": [{ "id": "...", "column_id": "...", "title": "...", "details": "...", "position": 0 }]
  }
}
```

Exactly 5 columns per board (enforced at API layer). Column IDs are board-scoped (composite PK). Card positions are per-column. `update_board_payload` replaces all columns and cards atomically.

### AI Chat Flow

1. Frontend sends `POST /api/ai/chat` with `{message, history, board_id}`
2. Backend runs readiness checks, fetches current board, builds a prompt including full board JSON
3. AI must return `{"assistant_message": "...", "board_updates": null | {"board": {...}}}`
4. If `board_updates` is non-null, backend validates and saves the updated board
5. Response includes final board state and which provider responded (`model` field)

### Color Scheme (CSS variables)

- `--accent-yellow`: `#ecad0a`
- `--primary-blue`: `#209dd7`
- `--secondary-purple`: `#753991` (submit buttons)
- `--navy-dark`: `#032147` (headings)
- `--gray-text`: `#888888`

## Testing Notes

- Backend tests use `pytest` with `pythonpath = .` (set in `pytest.ini`); test DB is in-memory via `conftest.py`
- Frontend unit tests use Vitest + React Testing Library; config in `frontend/vitest.config.ts`
- Playwright E2E tests are in `frontend/tests/`; they require either a running dev server or `PLAYWRIGHT_BASE_URL` pointing to the Docker app
- Live AI tests are skipped by default; enable with `RUN_OPENROUTER_INTEGRATION=1`
