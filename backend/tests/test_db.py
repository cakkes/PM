import sqlite3
from pathlib import Path

from backend.db import get_board_payload, initialize_database, update_board_payload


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
        assert user_count == 1
        assert board_count == 1
        assert column_count == 5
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
