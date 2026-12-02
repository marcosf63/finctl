"""Session management and authentication helpers for finctl."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import bcrypt

from finctl.database import (
    FINCTL_DIR,
    create_user,
    get_user_by_username,
    seed_default_categories,
)
from finctl.models import Session, UserCreate

SESSION_FILE = FINCTL_DIR / "session.json"


# ---------------------------------------------------------------------------
# Password helpers
# ---------------------------------------------------------------------------


def hash_password(plain: str) -> str:
    """Return a bcrypt hash of *plain*."""
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    """Return True if *plain* matches *hashed*."""
    return bcrypt.checkpw(plain.encode(), hashed.encode())


# ---------------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------------


def save_session(user_id: int, username: str) -> None:
    """Persist session data to ~/.finctl/session.json."""
    FINCTL_DIR.mkdir(parents=True, exist_ok=True)
    data = {"user_id": user_id, "username": username}
    SESSION_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    # Restrict permissions so only the owner can read the file
    SESSION_FILE.chmod(0o600)


def load_session() -> Optional[Session]:
    """Load session from disk. Returns None if no session file exists."""
    if not SESSION_FILE.exists():
        return None
    try:
        data = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
        return Session(**data)
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return None


def clear_session() -> bool:
    """Delete session file. Returns True if a file was deleted."""
    if SESSION_FILE.exists():
        SESSION_FILE.unlink()
        return True
    return False


def require_session() -> Session:
    """
    Load and return the current session.

    Raises SystemExit with a friendly message if the user is not logged in.
    """
    from rich.console import Console

    console = Console()
    session = load_session()
    if session is None:
        console.print(
            "[bold red]Você não está autenticado.[/bold red] "
            "Execute [bold]finctl login[/bold] para entrar."
        )
        raise SystemExit(1)
    return session


# ---------------------------------------------------------------------------
# Registration & login
# ---------------------------------------------------------------------------


def register_user(data: UserCreate) -> int:
    """
    Create a new user account.

    Returns the new user id.
    Raises ValueError if the username is already taken.
    """
    from finctl.database import init_db

    init_db()

    existing = get_user_by_username(data.username)
    if existing is not None:
        raise ValueError(f"O usuário '{data.username}' já existe.")

    password_hash = hash_password(data.password)
    user_id = create_user(data.username, password_hash)
    seed_default_categories(user_id)
    return user_id


def login_user(username: str, password: str) -> Session:
    """
    Validate credentials and persist a session.

    Returns the Session object.
    Raises ValueError on bad credentials.
    """
    from finctl.database import init_db

    init_db()

    row = get_user_by_username(username.lower())
    if row is None or not verify_password(password, row["password_hash"]):
        raise ValueError("Usuário ou senha inválidos.")

    save_session(row["id"], row["username"])
    return Session(user_id=row["id"], username=row["username"])
