# SQLite Data Model (MVP)

This app stores one board per user for MVP, while keeping table structure ready for multiple users.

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
   - `user_id TEXT NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE`
   - `title TEXT NOT NULL`
   - `created_at TEXT NOT NULL`
   - `updated_at TEXT NOT NULL`
   - `UNIQUE(user_id)` enforces one board per user.

3. `columns`
   - `id TEXT PRIMARY KEY`
   - `board_id TEXT NOT NULL REFERENCES boards(id) ON DELETE CASCADE`
   - `title TEXT NOT NULL`
   - `position INTEGER NOT NULL`
   - `UNIQUE(board_id, position)` keeps one ordered slot per column.
   - MVP target: exactly 5 columns per board, validated at API layer.

4. `cards`
   - `id TEXT PRIMARY KEY`
   - `board_id TEXT NOT NULL REFERENCES boards(id) ON DELETE CASCADE`
   - `column_id TEXT NOT NULL REFERENCES columns(id) ON DELETE CASCADE`
   - `title TEXT NOT NULL`
   - `details TEXT NOT NULL`
   - `position INTEGER NOT NULL`
   - `UNIQUE(column_id, position)` keeps order within each column.

## Mapping Rules

- `board.columns[*]` maps to `columns` rows ordered by `position`.
- `board.cards[*]` maps to `cards` rows ordered by (`column_id`, `position`).
- Column rename updates only `columns.title`.
- Card moves update `cards.column_id` and `cards.position`, and re-pack sibling positions.

## Notes

- SQLite file location will be under backend runtime storage (to be finalized in Part 6).
- Schema versioning is carried by `schema_version` in API payloads (`1.0` for MVP).
