# High Level Project Plan

## Current Status (2026-02-27)

- Core MVP is implemented and running with FastAPI + Next.js in Docker.
- Authentication gate is implemented with demo credentials (`user` / `password`).
- Kanban board supports rename, add/edit/delete cards, drag-and-drop, and persistence.
- Data layer supports multiple boards per user with migration from legacy single-board schema.
- AI chat is implemented end-to-end with structured board updates.
- AI provider failover is implemented: OpenRouter first, Anthropic Haiku fallback.
- AI readiness checks are implemented with DNS and provider reachability diagnostics.

## Part 1: Plan (this document)

Checklist
- [x] Expand this plan into detailed parts with clear steps, tests, and success criteria.
- [x] Record selected test tooling: `pytest` for backend, `Vitest + React Testing Library` for frontend unit tests, `Playwright` for frontend integration/E2E.
- [x] Note that `frontend/AGENTS.md` creation is deferred until after plan approval.
- [x] Present the plan to the user for explicit approval before any implementation work.

Tests
- None (planning only).

Success Criteria
- Plan is detailed, actionable, and approved by the user.

## Part 2: Scaffolding

Checklist
- [x] Create Dockerfile and any required docker config to run the full stack locally.
- [x] Set up FastAPI app in `backend/` with a minimal health route and an example API route.
- [x] Serve a simple static HTML response from `/` to validate static serving pipeline.
- [x] Add start/stop scripts in `scripts/` for Mac, Linux, and Windows.
- [x] Document how to run the container locally.

Tests
- [x] Backend unit test: health endpoint returns 200.
- [x] Backend unit test: example API route returns expected JSON.
- [x] Manual smoke: build and run container, confirm `/` renders simple HTML and API route responds.

Success Criteria
- `docker build` and `docker run` succeed locally.
- `/` serves example HTML, and example API route responds from the container.

## Part 3: Add Frontend

Checklist
- [x] Integrate the existing NextJS frontend build into the Docker image.
- [x] Configure FastAPI to serve the built frontend at `/`.
- [x] Keep frontend-only demo behavior intact for the Kanban board.

Tests
- [x] Frontend unit tests for key Kanban components with `Vitest + React Testing Library`.
- [x] Frontend integration test with `Playwright` to confirm `/` renders the board.
- [x] Backend unit test that static assets are served.

Success Criteria
- `/` renders the demo Kanban board from the static build.
- Tests pass for frontend and backend.

## Part 4: Fake User Sign-In

Checklist
- [x] Add a login screen gating `/` with credentials `user` / `password`.
- [x] Implement logout that returns to the login screen.
- [x] Keep everything local and simple (no real auth provider).

Tests
- [x] Frontend unit tests for login form validation and state transitions.
- [x] Playwright E2E: login with valid creds shows board; logout returns to login; invalid creds are rejected.

Success Criteria
- Login gate works with the fixed credentials.
- Logout works.
- Tests pass.

## Part 5: Database Modeling

Checklist
- [x] Define a formal JSON Schema for the Kanban data model (users, board, columns, cards).
- [x] Save the schema document in `docs/` (`docs/kanban.schema.json`).
- [x] Document the database approach and mapping to SQLite in `docs/` (`docs/DATABASE.md`).
- [x] Obtain user sign-off before implementing database code.

Tests
- [x] Schema validation test using a representative sample JSON instance.

Success Criteria
- JSON Schema is clear, versioned, and approved by the user.
- Database approach doc is concise and approved.

## Part 6: Backend (Kanban API + SQLite)

Checklist
- [x] Implement SQLite initialization and migrations (create on first run).
- [x] Add API routes to read and update Kanban data for the signed-in user.
- [x] Ensure API follows the JSON Schema structure.
- [x] Keep API surface minimal and CRUD-focused.

Tests
- [x] Backend unit tests for all API routes.
- [x] Backend unit tests for SQLite initialization and CRUD operations.

Success Criteria
- API supports read and update for the board.
- DB is created on first run and persists data.
- Tests pass.

## Part 7: Frontend + Backend Integration

Checklist
- [x] Replace frontend demo data with API calls.
- [x] Implement data fetching, optimistic updates, and error states.
- [x] Ensure drag-and-drop and edits persist via API.

Tests
- [x] Frontend integration tests with `Playwright` for create/edit/move cards.
- [ ] Backend API contract tests with the frontend.

Success Criteria
- Kanban actions persist across page reloads.
- Frontend and backend tests pass.

## Part 8: AI Connectivity (OpenRouter)

Checklist
- [x] Add backend client for OpenRouter using `OPENROUTER_API_KEY`.
- [x] Use `openai/gpt-oss-120b:free`, with fallback to `openai/gpt-oss-120b`.
- [x] Add a simple endpoint to test AI connectivity.

Tests
- [x] Backend integration test that calls the AI with “2+2” and validates a non-empty response (opt-in via `RUN_OPENROUTER_INTEGRATION=1`).

Success Criteria
- AI call succeeds locally in Docker with the provided key.

## Part 9: AI Structured Outputs for Kanban Updates

Checklist
- [x] Define a Structured Outputs schema for AI responses (chat reply + optional Kanban updates).
- [x] Include the current Kanban JSON + conversation history in AI requests.
- [x] Apply AI updates server-side if returned by the model.

Tests
- [x] Backend tests for schema validation and update application logic.
- [x] Integration test with mocked AI response returning an update.

Success Criteria
- AI responses are validated against the schema.
- Kanban updates apply correctly when returned.

## Part 10: AI Chat UI

Checklist
- [x] Add sidebar chat UI to the frontend.
- [x] Wire chat to backend AI endpoint with streaming or polling as appropriate.
- [x] If AI returns updates, refresh the Kanban automatically.
- [x] Keep UI consistent with the provided color scheme.

Tests
- [x] Frontend unit tests for chat UI state.
- [x] Playwright E2E for chat flow and Kanban update after AI response.

Success Criteria
- Chat UI works end-to-end.
- Kanban updates apply and render without a refresh.

## Part 11: Multi-Board Support

Checklist
- [x] Remove single-board DB constraint and support multiple boards per user.
- [x] Add board list endpoint and board selection in frontend.
- [x] Allow AI chat updates to create a new board by board id.

Tests
- [x] Backend tests for creating/listing/selecting boards.
- [x] Backend tests for AI-created board updates.

Success Criteria
- Users can switch between boards.
- New boards can be created via API/AI updates.

## Part 12: AI Reliability and Provider Failover

Checklist
- [x] Add AI readiness endpoint with DNS/provider diagnostics.
- [x] Add automatic fallback from OpenRouter to Anthropic Haiku.
- [x] Show chat readiness and active provider in UI.

Tests
- [x] Backend tests for readiness checks and fallback behavior.
- [x] Frontend tests for readiness state and provider label rendering.

Success Criteria
- Chat sends only when readiness passes.
- Provider fallback works automatically and is visible in UI.
