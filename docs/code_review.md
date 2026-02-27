# Code Review

Date: 2026-02-27

All tests passing at time of review (33 backend, 17 frontend unit, 7 E2E). Review covers all source files across backend, frontend, tests, scripts, and configuration.

---

## Issues to Fix

### 1. Async side effect inside React `setState` updater

**File:** `frontend/src/components/KanbanBoard.tsx:159-165`

```tsx
const applyOptimisticUpdate = (update: (current: BoardData) => BoardData) => {
  setBoard((current) => {
    const next = update(current);
    void persistBoard(next, current);  // <-- side effect inside setState updater
    return next;
  });
};
```

React may invoke `setState` updater functions more than once (Strict Mode does this in development to surface side effects). Calling an async API function inside an updater triggers duplicate `PUT /api/board` requests on every card drag, rename, add, delete, or edit during development. The fix is to compute `next` first, call `setBoard(next)`, then call `persistBoard(next, current)` outside the updater.

---

### 2. `undefined` card can be passed to `KanbanColumn`

**File:** `frontend/src/components/KanbanBoard.tsx:354`

```tsx
cards={column.cardIds.map((cardId) => board.cards[cardId])}
```

`board.cards[cardId]` is typed as `Card` (not `Card | undefined`) because `Record<string, Card>` index access doesn't produce `undefined` without `noUncheckedIndexedAccess`. If `cardId` is ever in `column.cardIds` but absent from `board.cards` — possible in a brief race between optimistic update and API rollback — `KanbanCard` receives `undefined` and crashes on `card.id`. Add a filter: `.map(...).filter(Boolean) as Card[]`.

---

### 3. Race condition in optimistic updates

**File:** `frontend/src/components/KanbanBoard.tsx:106-133`

Multiple rapid actions (e.g., two quick drags) each fire an independent `persistBoard` call. If the second PUT completes and the first arrives afterward, the error rollback in the first's catch path (`setBoard(previous)`) restores the state that preceded the first action, silently discarding the second action's outcome. This would be visible as a card "jumping back" after a sequence of fast moves. The simplest mitigation is to cancel in-flight saves when a new one starts (using an `AbortController` keyed to a request generation counter).

---

### 4. Blocking DNS call in async event loop

**File:** `backend/chat_readiness.py:153-174`

`socket.getaddrinfo()` is synchronous and blocks the asyncio event loop for the duration of DNS resolution. On a slow or unresponsive DNS server this can stall the entire server. Use `asyncio.get_event_loop().run_in_executor(None, socket.getaddrinfo, host, 443, ...)` to run it in a thread pool.

---

### 5. ID convention mismatch between demo data and DB seed

**Files:** `frontend/src/lib/kanban.ts:89-141`, `backend/db.py:14-71`

`initialData` in `kanban.ts` uses hyphen-based IDs (`col-backlog`, `card-1`), while the DB seed uses underscores (`col_backlog`, `card_1`). Today's E2E failures (`edits a card`, `moves a card between columns`) were a direct result — the tests targeted `card-card-1` and `column-col-review` but the real API returned `card_1`/`col_review`. The E2E tests are now fixed, but the underlying mismatch remains a trap: the unit test `KanbanBoard.test.tsx:63` passes only because it forces the API to fail and falls back to `initialData`. If a future test successfully loads from the API (e.g., via a mock that succeeds), `card-card-1` will not be found.

**Action:** Align `initialData` IDs with the DB seed (use underscores), or document the deliberate divergence prominently.

---

### 6. `backend/data/pm.db` not gitignored

**File:** `.gitignore`

The `.gitignore` excludes `db.sqlite3` (a Django naming pattern) but not `backend/data/pm.db`, which is the actual database path. If someone runs the backend locally outside Docker, `pm.db` gets created and could be accidentally committed, leaking user data. Add `backend/data/` to `.gitignore`.

---

## Things to Consider

### 7. Orphaned scaffold endpoint

**File:** `backend/main.py:101-103`

`GET /api/example` returns `{"message": "hello from api"}`. This was useful during scaffolding (Part 2) but serves no purpose in the finished app and is publicly accessible without auth. Remove it.

---

### 8. `anyio` not in `requirements-dev.txt`

**File:** `backend/requirements-dev.txt`

All backend async tests use `@pytest.mark.anyio` and the `anyio_backend` fixture. `anyio` works today because `httpx` pulls it in transitively, but it is not declared as a direct test dependency. If `httpx` ever stops depending on `anyio`, all 18 async backend tests break silently. Add `anyio[asyncio]>=4.0` to `requirements-dev.txt`.

---

### 9. Redundant DB init on every request

**File:** `backend/db.py:521-527`, `531-534`, `580-586`

`get_board_payload`, `list_board_summaries`, and `update_board_payload` each call `_init_db(conn)` and `_seed_default_user_board(conn)` on every invocation. The FastAPI lifespan already calls `initialize_database` at startup. While the calls are idempotent, they run multiple `CREATE TABLE IF NOT EXISTS` and `INSERT OR IGNORE` statements on every API request. These per-request calls can be removed; the startup lifespan is the correct location.

---

### 10. Sequential provider reachability checks

**File:** `backend/chat_readiness.py:128-130`

`_check_openrouter_reachability` and `_check_anthropic_reachability` are awaited sequentially. Each has a 5-second timeout, so in the worst case (both providers unreachable) the readiness endpoint waits 10+ seconds. Wrap them in `asyncio.gather` to run them concurrently.

---

### 11. Stale placeholder `backend/static/index.html`

**File:** `backend/static/index.html`

Contains "Next: replace this with the built frontend." The Docker build overwrites this with the Next.js output, so it never shows in production. But anyone checking out the repo and running the backend locally without building sees a confusing placeholder. Either update the placeholder to say "Run via Docker — see docs/RUN.md" or replace it with a proper fallback.

---

### 12. `_AlwaysReadyReport.checks` is a class-level mutable list

**File:** `backend/tests/conftest.py:23`

```python
class _AlwaysReadyReport:
    checks = []  # shared across all instances
```

This list is shared between all instances of `_AlwaysReadyReport`. Currently it is only read, never mutated, so there is no bug. But if a future test or the code path under test ever appends to it, all subsequent tests would see contaminated state. Change to an instance attribute: define `__init__` or use `@dataclass`.

---

### 13. `docs/check.txt` is redundant

**File:** `docs/check.txt`

This file is a step-by-step manual validation guide that largely duplicates `docs/RUN.md`. It appears to be a working document from development that was not cleaned up. Remove it or merge useful details into `docs/RUN.md`.

---

## Observations (No Action Required)

### Authentication is intentionally client-side only

`frontend/src/app/page.tsx:7-8` contains the plaintext credentials `user`/`password`. The backend has no authentication middleware — all API endpoints are publicly accessible. This is a documented MVP constraint, not a bug, but it means anyone who can reach port 8000 has full read/write access to the board.

### No CORS configuration

FastAPI has no CORS middleware. This is correct for the Docker deployment model where the frontend and backend share the same origin (`localhost:8000`). Running the Next.js dev server (port 3000) against a separate backend (port 8000) would fail API calls due to CORS. If a local dev workflow outside Docker is ever needed, CORS middleware would be required.

### AI sends full board JSON on every chat message

`backend/ai.py:208-241` embeds the entire board JSON in every prompt. For the current MVP board size (5 columns, ~8 cards) this is negligible, but grows linearly with board content.

### `createId` uses client-generated IDs with hyphens

`frontend/src/lib/kanban.ts:311-315` generates card IDs like `card-randomparttime`. These are distinct from DB seed IDs (`card_1`), and both formats are accepted by the backend ID regex. No issue, but worth knowing when reading card IDs in logs.
