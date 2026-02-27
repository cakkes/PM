# About This App

## What Was Built

This project is a local-first Project Management MVP with:

- A login-gated Kanban board UI
- Persistent SQLite storage
- Drag-and-drop and inline card editing
- AI chat that can update board state
- Provider failover from OpenRouter to Anthropic Haiku

## Stack

- Frontend: Next.js + React + TypeScript
- Backend: FastAPI (Python)
- Database: SQLite
- Packaging/runtime: Docker
- Testing:
  - Backend: `pytest`
  - Frontend unit: `Vitest` + React Testing Library
  - Frontend E2E: `Playwright`

## Implemented Features

1. Authentication (MVP)

- Sign-in screen with fixed credentials:
  - Username: `user`
  - Password: `password`
- Logout returns user to the sign-in screen.

2. Kanban Board

- Five fixed columns (renamable).
- Cards can be added, edited, deleted, and dragged between columns.
- Optimistic UI updates with API persistence.
- Default seed includes 8 starter cards.

3. Multi-Board Support

- Users can own multiple boards.
- Board list and board selector are implemented.
- Board payload updates can create a new board by id.
- Legacy single-board SQLite schema is migrated at startup.

4. AI Chat

- Sidebar chat sends instruction + board context + history to backend.
- Backend requires structured JSON replies and applies board updates server-side.
- Chat supports:
  - No-op replies
  - Full board updates
  - Board creation via AI update payload

5. AI Reliability

- Readiness endpoint: `GET /api/ai/status`
- Readiness checks include:
  - API key presence
  - System DNS
  - Cloudflare DoH
  - Google DoH
  - Provider reachability
- Chat only proceeds when readiness passes.
- Provider failover:
  - Primary: OpenRouter (`openai/gpt-oss-120b:free`, fallback `openai/gpt-oss-120b`)
  - Secondary: Anthropic Haiku (`claude-3-5-haiku-latest`)
- UI shows active provider per response (`OpenRouter` or `Claude Haiku`).

## Main API Endpoints

- `GET /api/health`
- `GET /api/boards`
- `GET /api/board?board_id=...`
- `PUT /api/board`
- `GET /api/ai/status`
- `POST /api/ai/test`
- `POST /api/ai/chat`

## Current Status

- Core MVP: complete
- Multi-board support: complete
- AI chat + structured board update flow: complete
- AI failover + readiness diagnostics: complete
- Automated tests: passing in this environment (`backend` + `frontend unit` + lint)
- Playwright E2E exists, but may require a permissive runtime/network/browser sandbox

