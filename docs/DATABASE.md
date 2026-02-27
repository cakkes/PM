# SQLite Data Model (MVP)

This app stores multiple boards per user and persists all Kanban state in SQLite.

## JSON Schema Source

- Canonical schema: `docs/kanban.schema.json`
- Example payload: `docs/kanban.sample.json`

## Tables

1. `users`
   - `id TEXT PRIMARY KEY`
   - `username TEXT NOT NULL UNIQUE`
   - For MVP seed: username `user`, password is not persisted as real auth.

2. `boards`
   - `id TEXT PRIMARY KEY`
   - `user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE`
   - `title TEXT NOT NULL`
   - `created_at TEXT NOT NULL`
   - `updated_at TEXT NOT NULL`

3. `columns`
   - `id TEXT NOT NULL`
   - `board_id TEXT NOT NULL REFERENCES boards(id) ON DELETE CASCADE`
   - `title TEXT NOT NULL`
   - `position INTEGER NOT NULL`
   - `PRIMARY KEY (board_id, id)` makes column ids board-scoped.
   - `UNIQUE(board_id, position)` keeps one ordered slot per column.
   - MVP target: exactly 5 columns per board, validated at API layer.

4. `cards`
   - `id TEXT NOT NULL`
   - `board_id TEXT NOT NULL REFERENCES boards(id) ON DELETE CASCADE`
   - `column_id TEXT NOT NULL`
   - `title TEXT NOT NULL`
   - `details TEXT NOT NULL`
   - `position INTEGER NOT NULL`
   - `PRIMARY KEY (board_id, id)` makes card ids board-scoped.
   - `FOREIGN KEY (board_id, column_id) REFERENCES columns(board_id, id) ON DELETE CASCADE`
   - `UNIQUE(board_id, column_id, position)` keeps order within each column.

## Mapping Rules

- `board.columns[*]` maps to `columns` rows ordered by `position`.
- `board.cards[*]` maps to `cards` rows ordered by (`column_id`, `position`).
- Column rename updates only `columns.title`.
- Card moves update `cards.column_id` and `cards.position`, and re-pack sibling positions.

## Notes

- SQLite file location defaults to `backend/data/pm.db` (or `PM_DB_PATH` when set).
- Schema versioning is carried by `schema_version` in API payloads (`1.0` for MVP).
- Seed data includes one user (`user`), one default board, 5 columns, and 8 starter cards.
- Legacy single-board databases are auto-migrated to multi-board schema at startup.
