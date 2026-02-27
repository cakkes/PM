import sqlite3
from pathlib import Path

from backend.db import (
    get_board_payload,
    initialize_database,
    list_board_summaries,
    update_board_payload,
)


def test_initialize_database_creates_tables_and_seed_data(tmp_path: Path) -> None:
    db_path = tmp_path / "pm-test.db"
    initialize_database(str(db_path))

    assert db_path.exists()

    conn = sqlite3.connect(db_path)
    try:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        assert {"users", "boards", "columns", "cards"}.issubset(tables)

        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        board_count = conn.execute("SELECT COUNT(*) FROM boards").fetchone()[0]
        column_count = conn.execute("SELECT COUNT(*) FROM columns").fetchone()[0]
        card_count = conn.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
        assert user_count == 1
        assert board_count == 1
        assert column_count == 5
        assert card_count == 8
    finally:
        conn.close()


def test_update_board_payload_persists_changes(tmp_path: Path) -> None:
    db_path = tmp_path / "pm-test.db"
    initialize_database(str(db_path))
    current = get_board_payload(str(db_path))

    current["board"]["title"] = "Release Board"
    current["board"]["columns"][0]["title"] = "Ready"
    first_column_id = current["board"]["columns"][0]["id"]
    current["board"]["cards"] = [
        {
            "id": "card_seed",
            "column_id": first_column_id,
            "title": "Ship backend API",
            "details": "Implement SQLite CRUD routes.",
            "position": 0,
        }
    ]

    updated = update_board_payload(str(db_path), current)
    assert updated["board"]["title"] == "Release Board"
    assert updated["board"]["columns"][0]["title"] == "Ready"
    assert len(updated["board"]["cards"]) == 1
    assert updated["board"]["cards"][0]["id"] == "card_seed"


def test_update_board_payload_creates_second_board(tmp_path: Path) -> None:
    db_path = tmp_path / "pm-test.db"
    initialize_database(str(db_path))
    current = get_board_payload(str(db_path))

    current["board"]["id"] = "board_marketing"
    current["board"]["title"] = "Marketing Board"

    created = update_board_payload(str(db_path), current)
    boards = list_board_summaries(str(db_path))

    assert created["board"]["id"] == "board_marketing"
    assert created["board"]["title"] == "Marketing Board"
    assert len(boards) == 2


def test_initialize_database_migrates_legacy_single_board_schema(tmp_path: Path) -> None:
    db_path = tmp_path / "pm-test.db"

    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE users (
                id TEXT PRIMARY KEY,
                username TEXT NOT NULL UNIQUE
            );

            CREATE TABLE boards (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE columns (
                id TEXT PRIMARY KEY,
                board_id TEXT NOT NULL REFERENCES boards(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                position INTEGER NOT NULL,
                UNIQUE(board_id, position)
            );

            CREATE TABLE cards (
                id TEXT PRIMARY KEY,
                board_id TEXT NOT NULL REFERENCES boards(id) ON DELETE CASCADE,
                column_id TEXT NOT NULL REFERENCES columns(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                details TEXT NOT NULL,
                position INTEGER NOT NULL,
                UNIQUE(column_id, position)
            );
            """
        )
        conn.execute(
            "INSERT INTO users (id, username) VALUES ('user_1', 'user')"
        )
        conn.execute(
            """
            INSERT INTO boards (id, user_id, title, created_at, updated_at)
            VALUES ('board_user_1', 'user_1', 'My Project Board', '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00')
            """
        )
        conn.executemany(
            "INSERT INTO columns (id, board_id, title, position) VALUES (?, 'board_user_1', ?, ?)",
            [
                ("col_backlog", "Backlog", 0),
                ("col_discovery", "Discovery", 1),
                ("col_progress", "In Progress", 2),
                ("col_review", "Review", 3),
                ("col_done", "Done", 4),
            ],
        )
        conn.commit()
    finally:
        conn.close()

    initialize_database(str(db_path))
    current = get_board_payload(str(db_path))
    current["board"]["id"] = "board_second"
    current["board"]["title"] = "Second Board"

    created = update_board_payload(str(db_path), current)
    boards = list_board_summaries(str(db_path))

    assert created["board"]["id"] == "board_second"
    assert len(boards) == 2
