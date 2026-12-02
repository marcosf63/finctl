"""SQLite database initialization and query helpers for finctl."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator, Optional

# Default data directory; overridable in tests via environment variable
FINCTL_DIR = Path.home() / ".finctl"
DB_PATH = FINCTL_DIR / "data.db"

# Default categories seeded per new user
DEFAULT_CATEGORIES: list[tuple[str, str]] = [
    ("Salário", "receita"),
    ("Freelance", "receita"),
    ("Alimentação", "despesa"),
    ("Moradia", "despesa"),
    ("Transporte", "despesa"),
    ("Saúde", "despesa"),
    ("Lazer", "despesa"),
    ("Educação", "despesa"),
]


def ensure_dirs() -> None:
    """Create ~/.finctl/ if it does not exist."""
    FINCTL_DIR.mkdir(parents=True, exist_ok=True)


def get_connection() -> sqlite3.Connection:
    """Return a SQLite connection with row_factory set to Row."""
    ensure_dirs()
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def db() -> Generator[sqlite3.Connection, None, None]:
    """Context manager that yields a connection and commits on exit."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create all tables if they do not already exist."""
    ensure_dirs()
    with db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id          INTEGER PRIMARY KEY,
                username    TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at  TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS categories (
                id      INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL,
                name    TEXT NOT NULL,
                type    TEXT NOT NULL CHECK(type IN ('receita', 'despesa')),
                UNIQUE(user_id, name)
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id          INTEGER PRIMARY KEY,
                user_id     INTEGER NOT NULL,
                type        TEXT NOT NULL CHECK(type IN ('receita', 'despesa')),
                amount      REAL NOT NULL,
                category_id INTEGER NOT NULL,
                description TEXT,
                date        TEXT NOT NULL,
                created_at  TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (category_id) REFERENCES categories(id)
            );
            """
        )


# ---------------------------------------------------------------------------
# User queries
# ---------------------------------------------------------------------------


def create_user(username: str, password_hash: str) -> int:
    """Insert a new user and return the new row id."""
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, password_hash),
        )
        return cur.lastrowid  # type: ignore[return-value]


def get_user_by_username(username: str) -> Optional[sqlite3.Row]:
    """Return the user row for *username*, or None."""
    with db() as conn:
        return conn.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()


def get_user_by_id(user_id: int) -> Optional[sqlite3.Row]:
    """Return the user row for *user_id*, or None."""
    with db() as conn:
        return conn.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()


# ---------------------------------------------------------------------------
# Category queries
# ---------------------------------------------------------------------------


def seed_default_categories(user_id: int) -> None:
    """Insert the default categories for a newly created user."""
    with db() as conn:
        conn.executemany(
            "INSERT OR IGNORE INTO categories (user_id, name, type) VALUES (?, ?, ?)",
            [(user_id, name, type_) for name, type_ in DEFAULT_CATEGORIES],
        )


def create_category(user_id: int, name: str, type_: str) -> int:
    """Insert a new category and return its id."""
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO categories (user_id, name, type) VALUES (?, ?, ?)",
            (user_id, name, type_),
        )
        return cur.lastrowid  # type: ignore[return-value]


def get_category_by_name(user_id: int, name: str) -> Optional[sqlite3.Row]:
    """Return the category row matching name (case-insensitive) for user, or None."""
    with db() as conn:
        return conn.execute(
            "SELECT * FROM categories WHERE user_id = ? AND LOWER(name) = LOWER(?)",
            (user_id, name),
        ).fetchone()


def get_category_by_id(user_id: int, category_id: int) -> Optional[sqlite3.Row]:
    """Return the category row for the given id, or None."""
    with db() as conn:
        return conn.execute(
            "SELECT * FROM categories WHERE user_id = ? AND id = ?",
            (user_id, category_id),
        ).fetchone()


def list_categories(user_id: int) -> list[sqlite3.Row]:
    """Return all categories for a user ordered by type then name."""
    with db() as conn:
        return conn.execute(
            "SELECT * FROM categories WHERE user_id = ? ORDER BY type, name",
            (user_id,),
        ).fetchall()


# ---------------------------------------------------------------------------
# Transaction queries
# ---------------------------------------------------------------------------


def create_transaction(
    user_id: int,
    type_: str,
    amount: float,
    category_id: int,
    description: Optional[str],
    date: str,
) -> int:
    """Insert a new transaction and return its id."""
    with db() as conn:
        cur = conn.execute(
            """
            INSERT INTO transactions (user_id, type, amount, category_id, description, date)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, type_, amount, category_id, description, date),
        )
        return cur.lastrowid  # type: ignore[return-value]


def list_transactions(
    user_id: int,
    month: Optional[int] = None,
    year: Optional[int] = None,
    type_: Optional[str] = None,
    category_name: Optional[str] = None,
) -> list[sqlite3.Row]:
    """Return transactions matching the given filters, joined with category name."""
    query = """
        SELECT t.*, c.name AS category_name
        FROM transactions t
        JOIN categories c ON c.id = t.category_id
        WHERE t.user_id = ?
    """
    params: list = [user_id]

    if year is not None:
        query += " AND CAST(strftime('%Y', t.date) AS INTEGER) = ?"
        params.append(year)
    if month is not None:
        query += " AND CAST(strftime('%m', t.date) AS INTEGER) = ?"
        params.append(month)
    if type_ is not None:
        query += " AND t.type = ?"
        params.append(type_)
    if category_name is not None:
        query += " AND LOWER(c.name) = LOWER(?)"
        params.append(category_name)

    query += " ORDER BY t.date DESC, t.id DESC"

    with db() as conn:
        return conn.execute(query, params).fetchall()


def get_transaction_by_id(user_id: int, transaction_id: int) -> Optional[sqlite3.Row]:
    """Return transaction row for *transaction_id* belonging to *user_id*, or None."""
    with db() as conn:
        return conn.execute(
            """
            SELECT t.*, c.name AS category_name
            FROM transactions t
            JOIN categories c ON c.id = t.category_id
            WHERE t.user_id = ? AND t.id = ?
            """,
            (user_id, transaction_id),
        ).fetchone()


def update_transaction(
    user_id: int,
    transaction_id: int,
    amount: Optional[float] = None,
    category_id: Optional[int] = None,
    description: Optional[str] = None,
    date: Optional[str] = None,
) -> bool:
    """Update fields of an existing transaction. Returns True if a row was updated."""
    fields: list[str] = []
    params: list = []

    if amount is not None:
        fields.append("amount = ?")
        params.append(amount)
    if category_id is not None:
        fields.append("category_id = ?")
        params.append(category_id)
    if description is not None:
        fields.append("description = ?")
        params.append(description)
    if date is not None:
        fields.append("date = ?")
        params.append(date)

    if not fields:
        return False

    params.extend([user_id, transaction_id])
    with db() as conn:
        cur = conn.execute(
            f"UPDATE transactions SET {', '.join(fields)} WHERE user_id = ? AND id = ?",
            params,
        )
        return cur.rowcount > 0


def delete_transaction(user_id: int, transaction_id: int) -> bool:
    """Delete a transaction. Returns True if a row was deleted."""
    with db() as conn:
        cur = conn.execute(
            "DELETE FROM transactions WHERE user_id = ? AND id = ?",
            (user_id, transaction_id),
        )
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Report queries
# ---------------------------------------------------------------------------


def monthly_totals(user_id: int, year: int, month: int) -> dict[str, float]:
    """Return {'receita': X, 'despesa': Y} totals for the given month."""
    with db() as conn:
        rows = conn.execute(
            """
            SELECT type, COALESCE(SUM(amount), 0) AS total
            FROM transactions
            WHERE user_id = ?
              AND CAST(strftime('%Y', date) AS INTEGER) = ?
              AND CAST(strftime('%m', date) AS INTEGER) = ?
            GROUP BY type
            """,
            (user_id, year, month),
        ).fetchall()
    result = {"receita": 0.0, "despesa": 0.0}
    for row in rows:
        result[row["type"]] = row["total"]
    return result


def monthly_by_category(user_id: int, year: int, month: int) -> list[sqlite3.Row]:
    """Return per-category totals for the given month."""
    with db() as conn:
        return conn.execute(
            """
            SELECT c.name AS category_name, t.type, SUM(t.amount) AS total
            FROM transactions t
            JOIN categories c ON c.id = t.category_id
            WHERE t.user_id = ?
              AND CAST(strftime('%Y', t.date) AS INTEGER) = ?
              AND CAST(strftime('%m', t.date) AS INTEGER) = ?
            GROUP BY c.id, t.type
            ORDER BY t.type, total DESC
            """,
            (user_id, year, month),
        ).fetchall()


def yearly_monthly_totals(user_id: int, year: int) -> list[sqlite3.Row]:
    """Return one row per month in *year* with receita/despesa totals."""
    with db() as conn:
        return conn.execute(
            """
            SELECT
                CAST(strftime('%m', date) AS INTEGER) AS month,
                SUM(CASE WHEN type = 'receita' THEN amount ELSE 0 END) AS total_receitas,
                SUM(CASE WHEN type = 'despesa' THEN amount ELSE 0 END) AS total_despesas
            FROM transactions
            WHERE user_id = ?
              AND CAST(strftime('%Y', date) AS INTEGER) = ?
            GROUP BY month
            ORDER BY month
            """,
            (user_id, year),
        ).fetchall()


def balance_totals(
    user_id: int,
    year: Optional[int] = None,
) -> dict[str, float]:
    """Return {'receita': X, 'despesa': Y} totals, optionally filtered by year."""
    query = """
        SELECT type, COALESCE(SUM(amount), 0) AS total
        FROM transactions
        WHERE user_id = ?
    """
    params: list = [user_id]

    if year is not None:
        query += " AND CAST(strftime('%Y', date) AS INTEGER) = ?"
        params.append(year)

    query += " GROUP BY type"

    result = {"receita": 0.0, "despesa": 0.0}
    with db() as conn:
        for row in conn.execute(query, params).fetchall():
            result[row["type"]] = row["total"]
    return result
