import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


SCHEMA_VERSION = "1.0"
DEFAULT_USERNAME = "user"
DEFAULT_USER_ID = "user_1"
DEFAULT_BOARD_ID = "board_user_1"
DEFAULT_BOARD_TITLE = "My Project Board"
ID_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$")

DEFAULT_COLUMNS = [
    ("col_backlog", "Backlog"),
    ("col_discovery", "Discovery"),
    ("col_progress", "In Progress"),
    ("col_review", "Review"),
    ("col_done", "Done"),
]

DEFAULT_CARDS = [
    (
        "card_1",
        "col_backlog",
        "Align roadmap themes",
        "Draft quarterly themes with impact statements and metrics.",
    ),
    (
        "card_2",
        "col_backlog",
        "Gather customer signals",
        "Review support tags, sales notes, and churn feedback.",
    ),
    (
        "card_3",
        "col_discovery",
        "Prototype analytics view",
        "Sketch initial dashboard layout and key drill-downs.",
    ),
    (
        "card_4",
        "col_progress",
        "Refine status language",
        "Standardize column labels and tone across the board.",
    ),
    (
        "card_5",
        "col_progress",
        "Design card layout",
        "Add hierarchy and spacing for scanning dense lists.",
    ),
    (
        "card_6",
        "col_review",
        "QA micro-interactions",
        "Verify hover, focus, and loading states.",
    ),
    (
        "card_7",
        "col_done",
        "Ship marketing page",
        "Final copy approved and asset pack delivered.",
    ),
    (
        "card_8",
        "col_done",
        "Close onboarding sprint",
        "Document release notes and share internally.",
    ),
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect(db_path: str) -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    ).fetchone()
    return row is not None


def _index_columns(conn: sqlite3.Connection, index_name: str) -> list[str]:
    rows = conn.execute(f'PRAGMA index_info("{index_name}")').fetchall()
    return [row["name"] for row in rows if row["name"]]


def _has_legacy_unique_user_board(conn: sqlite3.Connection) -> bool:
    if not _table_exists(conn, "boards"):
        return False
    indexes = conn.execute('PRAGMA index_list("boards")').fetchall()
    for index in indexes:
        if index["unique"] != 1:
            continue
        if _index_columns(conn, index["name"]) == ["user_id"]:
            return True
    return False


def _is_composite_primary_key(
    conn: sqlite3.Connection, table_name: str, columns: tuple[str, ...]
) -> bool:
    if not _table_exists(conn, table_name):
        return False
    info = conn.execute(f'PRAGMA table_info("{table_name}")').fetchall()
    pk_columns = [
        row["name"]
        for row in sorted(info, key=lambda item: item["pk"])
        if row["pk"] > 0
    ]
    return pk_columns == list(columns)


def _needs_multiboard_migration(conn: sqlite3.Connection) -> bool:
    if not _table_exists(conn, "boards"):
        return False
    if _has_legacy_unique_user_board(conn):
        return True
    if not _is_composite_primary_key(conn, "columns", ("board_id", "id")):
        return True
    if not _is_composite_primary_key(conn, "cards", ("board_id", "id")):
        return True
    return False


def _migrate_to_multiboard_schema(conn: sqlite3.Connection) -> None:
    if not _needs_multiboard_migration(conn):
        return

    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        conn.executescript(
            """
            DROP TABLE IF EXISTS cards_new;
            DROP TABLE IF EXISTS columns_new;
            DROP TABLE IF EXISTS boards_new;

            CREATE TABLE boards_new (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE columns_new (
                id TEXT NOT NULL,
                board_id TEXT NOT NULL REFERENCES boards_new(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                position INTEGER NOT NULL,
                PRIMARY KEY (board_id, id),
                UNIQUE(board_id, position)
            );

            CREATE TABLE cards_new (
                id TEXT NOT NULL,
                board_id TEXT NOT NULL REFERENCES boards_new(id) ON DELETE CASCADE,
                column_id TEXT NOT NULL,
                title TEXT NOT NULL,
                details TEXT NOT NULL,
                position INTEGER NOT NULL,
                PRIMARY KEY (board_id, id),
                UNIQUE(board_id, column_id, position),
                FOREIGN KEY (board_id, column_id)
                    REFERENCES columns_new(board_id, id)
                    ON DELETE CASCADE
            );
            """
        )

        if _table_exists(conn, "boards"):
            conn.execute(
                """
                INSERT INTO boards_new (id, user_id, title, created_at, updated_at)
                SELECT id, user_id, title, created_at, updated_at
                FROM boards
                """
            )
        if _table_exists(conn, "columns"):
            conn.execute(
                """
                INSERT INTO columns_new (id, board_id, title, position)
                SELECT id, board_id, title, position
                FROM columns
                """
            )
        if _table_exists(conn, "cards"):
            conn.execute(
                """
                INSERT INTO cards_new (id, board_id, column_id, title, details, position)
                SELECT id, board_id, column_id, title, details, position
                FROM cards
                """
            )

        conn.executescript(
            """
            DROP TABLE IF EXISTS cards;
            DROP TABLE IF EXISTS columns;
            DROP TABLE IF EXISTS boards;
            ALTER TABLE boards_new RENAME TO boards;
            ALTER TABLE columns_new RENAME TO columns;
            ALTER TABLE cards_new RENAME TO cards;
            """
        )
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


def _init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            username TEXT NOT NULL UNIQUE
        )
        """
    )
    _migrate_to_multiboard_schema(conn)
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS boards (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS columns (
            id TEXT NOT NULL,
            board_id TEXT NOT NULL REFERENCES boards(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            position INTEGER NOT NULL,
            PRIMARY KEY (board_id, id),
            UNIQUE(board_id, position)
        );

        CREATE TABLE IF NOT EXISTS cards (
            id TEXT NOT NULL,
            board_id TEXT NOT NULL REFERENCES boards(id) ON DELETE CASCADE,
            column_id TEXT NOT NULL,
            title TEXT NOT NULL,
            details TEXT NOT NULL,
            position INTEGER NOT NULL,
            PRIMARY KEY (board_id, id),
            UNIQUE(board_id, column_id, position),
            FOREIGN KEY (board_id, column_id)
                REFERENCES columns(board_id, id)
                ON DELETE CASCADE
        );
        """
    )


def _seed_default_user_board(conn: sqlite3.Connection) -> None:
    now = _now_iso()
    conn.execute(
        "INSERT OR IGNORE INTO users (id, username) VALUES (?, ?)",
        (DEFAULT_USER_ID, DEFAULT_USERNAME),
    )
    conn.execute(
        """
        INSERT OR IGNORE INTO boards (id, user_id, title, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (DEFAULT_BOARD_ID, DEFAULT_USER_ID, DEFAULT_BOARD_TITLE, now, now),
    )
    row = conn.execute(
        "SELECT COUNT(*) AS count FROM columns WHERE board_id = ?",
        (DEFAULT_BOARD_ID,),
    ).fetchone()
    if row and row["count"] == 0:
        conn.executemany(
            "INSERT INTO columns (id, board_id, title, position) VALUES (?, ?, ?, ?)",
            [
                (column_id, DEFAULT_BOARD_ID, title, position)
                for position, (column_id, title) in enumerate(DEFAULT_COLUMNS)
            ],
        )

    row = conn.execute(
        "SELECT COUNT(*) AS count FROM cards WHERE board_id = ?",
        (DEFAULT_BOARD_ID,),
    ).fetchone()
    if row and row["count"] == 0:
        cards_by_column: dict[str, list[tuple[str, str, str]]] = {}
        for card_id, column_id, title, details in DEFAULT_CARDS:
            cards_by_column.setdefault(column_id, []).append((card_id, title, details))

        rows: list[tuple[str, str, str, str, str, int]] = []
        for column_id, cards in cards_by_column.items():
            for position, (card_id, title, details) in enumerate(cards):
                rows.append(
                    (
                        card_id,
                        DEFAULT_BOARD_ID,
                        column_id,
                        title,
                        details,
                        position,
                    )
                )
        conn.executemany(
            """
            INSERT INTO cards (id, board_id, column_id, title, details, position)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            rows,
        )


def initialize_database(db_path: str) -> None:
    with _connect(db_path) as conn:
        _init_db(conn)
        _seed_default_user_board(conn)
        conn.commit()


def _require(value: object, field_name: str, expected_type: type) -> object:
    if not isinstance(value, expected_type):
        raise ValueError(f"Expected {field_name} to be {expected_type.__name__}.")
    return value


def _validate_id(value: object, field_name: str) -> str:
    value = _require(value, field_name, str)
    if not (1 <= len(value) <= 64):
        raise ValueError(f"Expected {field_name} length to be between 1 and 64.")
    if ID_PATTERN.match(value) is None:
        raise ValueError(f"Expected {field_name} to match id pattern.")
    return value


def _validate_text(value: object, field_name: str, min_len: int, max_len: int) -> str:
    value = _require(value, field_name, str)
    if not (min_len <= len(value) <= max_len):
        raise ValueError(
            f"Expected {field_name} length to be between {min_len} and {max_len}."
        )
    return value


def _validate_position(value: object, field_name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"Expected {field_name} to be integer.")
    if value < 0:
        raise ValueError(f"Expected {field_name} to be >= 0.")
    return value


def _validate_payload_shape(payload: dict, user_id: str, username: str) -> str:
    allowed_top = {"schema_version", "user", "board"}
    if set(payload.keys()) != allowed_top:
        raise ValueError("Payload must contain only schema_version, user, and board.")
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"schema_version must be {SCHEMA_VERSION}.")

    user = _require(payload.get("user"), "user", dict)
    if set(user.keys()) != {"id", "username"}:
        raise ValueError("user must contain only id and username.")
    if _validate_id(user.get("id"), "user.id") != user_id:
        raise ValueError("user.id does not match signed-in user.")
    if _validate_text(user.get("username"), "user.username", 1, 100) != username:
        raise ValueError("user.username does not match signed-in user.")

    board = _require(payload.get("board"), "board", dict)
    if set(board.keys()) != {"id", "title", "columns", "cards"}:
        raise ValueError("board must contain only id, title, columns, and cards.")
    board_id = _validate_id(board.get("id"), "board.id")
    _validate_text(board.get("title"), "board.title", 1, 120)

    columns = _require(board.get("columns"), "board.columns", list)
    cards = _require(board.get("cards"), "board.cards", list)
    if len(columns) != 5:
        raise ValueError("board.columns must contain exactly 5 columns.")

    seen_column_ids: set[str] = set()
    seen_column_positions: set[int] = set()
    for index, column in enumerate(columns):
        column = _require(column, f"board.columns[{index}]", dict)
        if set(column.keys()) != {"id", "title", "position"}:
            raise ValueError("Each column must contain only id, title, and position.")
        column_id = _validate_id(column.get("id"), f"board.columns[{index}].id")
        if column_id in seen_column_ids:
            raise ValueError("Column ids must be unique.")
        seen_column_ids.add(column_id)
        _validate_text(column.get("title"), f"board.columns[{index}].title", 1, 120)
        position = _validate_position(
            column.get("position"), f"board.columns[{index}].position"
        )
        if position in seen_column_positions:
            raise ValueError("Column positions must be unique.")
        seen_column_positions.add(position)

    seen_card_ids: set[str] = set()
    seen_card_positions: set[tuple[str, int]] = set()
    for index, card in enumerate(cards):
        card = _require(card, f"board.cards[{index}]", dict)
        if set(card.keys()) != {"id", "column_id", "title", "details", "position"}:
            raise ValueError(
                "Each card must contain only id, column_id, title, details, and position."
            )
        card_id = _validate_id(card.get("id"), f"board.cards[{index}].id")
        if card_id in seen_card_ids:
            raise ValueError("Card ids must be unique.")
        seen_card_ids.add(card_id)
        column_id = _validate_id(card.get("column_id"), f"board.cards[{index}].column_id")
        if column_id not in seen_column_ids:
            raise ValueError("Each card.column_id must point to an existing column id.")
        _validate_text(card.get("title"), f"board.cards[{index}].title", 1, 200)
        details = _require(card.get("details"), f"board.cards[{index}].details", str)
        if len(details) > 2000:
            raise ValueError("card.details length must be <= 2000.")
        position = _validate_position(card.get("position"), f"board.cards[{index}].position")
        card_position_key = (column_id, position)
        if card_position_key in seen_card_positions:
            raise ValueError("Card positions must be unique within a column.")
        seen_card_positions.add(card_position_key)
    return board_id


def _read_user(conn: sqlite3.Connection, username: str) -> sqlite3.Row:
    user = conn.execute(
        "SELECT id, username FROM users WHERE username = ?",
        (username,),
    ).fetchone()
    if user is None:
        raise ValueError("User not found.")
    return user


def _read_board(
    conn: sqlite3.Connection, user_id: str, board_id: str | None = None
) -> sqlite3.Row:
    if board_id is None:
        board = conn.execute(
            """
            SELECT id, title
            FROM boards
            WHERE user_id = ?
            ORDER BY created_at ASC, id ASC
            LIMIT 1
            """,
            (user_id,),
        ).fetchone()
    else:
        board = conn.execute(
            "SELECT id, title FROM boards WHERE user_id = ? AND id = ?",
            (user_id, board_id),
        ).fetchone()
    if board is None:
        raise ValueError("Board not found.")
    return board


def _board_exists_for_user(conn: sqlite3.Connection, user_id: str, board_id: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM boards WHERE user_id = ? AND id = ?",
        (user_id, board_id),
    ).fetchone()
    return row is not None


def _read_payload(conn: sqlite3.Connection, username: str, board_id: str | None = None) -> dict:
    user = _read_user(conn, username)
    board = _read_board(conn, user["id"], board_id=board_id)
    columns = conn.execute(
        """
        SELECT id, title, position
        FROM columns
        WHERE board_id = ?
        ORDER BY position ASC
        """,
        (board["id"],),
    ).fetchall()
    cards = conn.execute(
        """
        SELECT id, column_id, title, details, position
        FROM cards
        WHERE board_id = ?
        ORDER BY column_id ASC, position ASC
        """,
        (board["id"],),
    ).fetchall()
    return {
        "schema_version": SCHEMA_VERSION,
        "user": {"id": user["id"], "username": user["username"]},
        "board": {
            "id": board["id"],
            "title": board["title"],
            "columns": [
                {"id": row["id"], "title": row["title"], "position": row["position"]}
                for row in columns
            ],
            "cards": [
                {
                    "id": row["id"],
                    "column_id": row["column_id"],
                    "title": row["title"],
                    "details": row["details"],
                    "position": row["position"],
                }
                for row in cards
            ],
        },
    }


def get_board_payload(
    db_path: str, username: str = DEFAULT_USERNAME, board_id: str | None = None
) -> dict:
    with _connect(db_path) as conn:
        _init_db(conn)
        _seed_default_user_board(conn)
        return _read_payload(conn, username, board_id=board_id)


def list_board_summaries(db_path: str, username: str = DEFAULT_USERNAME) -> list[dict]:
    with _connect(db_path) as conn:
        _init_db(conn)
        _seed_default_user_board(conn)
        user = _read_user(conn, username)
        rows = conn.execute(
            """
            SELECT id, title
            FROM boards
            WHERE user_id = ?
            ORDER BY updated_at DESC, id ASC
            """,
            (user["id"],),
        ).fetchall()
        return [{"id": row["id"], "title": row["title"]} for row in rows]


def _replace_board(conn: sqlite3.Connection, board_id: str, board: dict) -> None:
    conn.execute(
        "UPDATE boards SET title = ?, updated_at = ? WHERE id = ?",
        (board["title"], _now_iso(), board_id),
    )
    conn.execute("DELETE FROM cards WHERE board_id = ?", (board_id,))
    conn.execute("DELETE FROM columns WHERE board_id = ?", (board_id,))
    conn.executemany(
        "INSERT INTO columns (id, board_id, title, position) VALUES (?, ?, ?, ?)",
        [
            (column["id"], board_id, column["title"], column["position"])
            for column in board["columns"]
        ],
    )
    conn.executemany(
        """
        INSERT INTO cards (id, board_id, column_id, title, details, position)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [
            (
                card["id"],
                board_id,
                card["column_id"],
                card["title"],
                card["details"],
                card["position"],
            )
            for card in board["cards"]
        ],
    )


def update_board_payload(
    db_path: str, payload: dict, username: str = DEFAULT_USERNAME
) -> dict:
    with _connect(db_path) as conn:
        _init_db(conn)
        _seed_default_user_board(conn)
        user = _read_user(conn, username)
        target_board_id = _validate_payload_shape(payload, user["id"], user["username"])

        if not _board_exists_for_user(conn, user["id"], target_board_id):
            existing_owner = conn.execute(
                "SELECT user_id FROM boards WHERE id = ?",
                (target_board_id,),
            ).fetchone()
            if existing_owner is not None and existing_owner["user_id"] != user["id"]:
                raise ValueError("board.id already exists.")
            now = _now_iso()
            conn.execute(
                """
                INSERT INTO boards (id, user_id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (target_board_id, user["id"], payload["board"]["title"], now, now),
            )

        _replace_board(conn, target_board_id, payload["board"])
        conn.commit()
        return _read_payload(conn, username, board_id=target_board_id)
