# Run Locally With Docker

From the project root:

- Linux: `./scripts/start-linux.sh`
- macOS: `./scripts/start-mac.sh`
- Windows (PowerShell): `.\scripts\start-windows.ps1`

Then open `http://localhost:8000`.

Stop the container:

- Linux: `./scripts/stop-linux.sh`
- macOS: `./scripts/stop-mac.sh`
- Windows (PowerShell): `.\scripts\stop-windows.ps1`

## Credentials

- Username: `user`
- Password: `password`

## API Quick Checks

Health check:

```bash
curl -sS http://127.0.0.1:8000/api/health
```

List boards:

```bash
curl -sS http://127.0.0.1:8000/api/boards
```

Read default board:

```bash
curl -sS http://127.0.0.1:8000/api/board
```

## Playwright E2E

If your environment cannot open a local dev port (for example restricted sandboxes), run tests against an already-running app:

- Start app (Docker): `./scripts/start-linux.sh` (or platform equivalent)
- Run E2E: `PLAYWRIGHT_BASE_URL=http://127.0.0.1:8000 npm --prefix frontend run test:e2e`

If you do not set `PLAYWRIGHT_BASE_URL`, Playwright starts Next dev on `127.0.0.1:3000` as before.

## AI Provider Configuration

Set at least one AI provider key in `.env`:

- `OPENROUTER_API_KEY=...`
- `ANTHROPIC_API_KEY=...` (the app also accepts `ANTRHOPIC_API_KEY` for compatibility)

Provider behavior:

- OpenRouter is used first.
- If OpenRouter fails, the backend automatically falls back to Anthropic Haiku (`claude-3-5-haiku-latest`, or `ANTHROPIC_HAIKU_MODEL` override).
- Chat UI displays which provider returned the response.

## AI Readiness and Connectivity

Check readiness (DNS + provider reachability):

```bash
curl -sS http://127.0.0.1:8000/api/ai/status
```

Expected success signal:

- `"chat_ready": true`
- `"status": "chat ready"`

Smoke test AI call:

```bash
curl -sS -X POST http://127.0.0.1:8000/api/ai/test \
  -H 'content-type: application/json' \
  -d '{"prompt":"2+2"}'
```

Expected: JSON containing a non-empty `response` and selected `model` (`openai/...` or `anthropic/...`).

Run optional live backend test:

```bash
set -a; source .env; set +a
RUN_OPENROUTER_INTEGRATION=1 .venv/bin/pytest -q backend/tests/test_ai.py -k live
```

Test structured AI chat (board update):

```bash
curl -sS -X POST http://127.0.0.1:8000/api/ai/chat \
  -H 'content-type: application/json' \
  -d '{
    "message": "Rename the Backlog column to Ideas",
    "history": [
      {"role":"user","content":"Keep the board simple."}
    ],
    "board_id": "board_user_1"
  }'
```
