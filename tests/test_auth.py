"""
Tests for the authentication CLI commands: register, login, logout.

Strategy
--------
- Every test runs against an isolated SQLite database in a pytest tmp_path
  directory, so the user's real ~/.finctl/ is never touched.
- `finctl.database.FINCTL_DIR`, `finctl.database.DB_PATH`, and
  `finctl.auth.SESSION_FILE` are monkey-patched before each test via the
  `isolated_db` fixture so that all I/O goes to a temp directory.
- The `auth.require_session` is NOT patched here because these tests exercise
  auth itself; instead, `seeded_db` creates a real user and writes a real
  session file when needed.
- All fixtures are automatically reverted after each test.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner

from finctl.main import app
from finctl.models import Session

# ---------------------------------------------------------------------------
# Module-level runner (stateless — safe to share)
# ---------------------------------------------------------------------------

RUNNER = CliRunner()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """
    Redirect all database I/O and session file I/O to a temp directory.

    Patches the module-level names used by finctl.database and finctl.auth
    so that every helper that calls ensure_dirs() or get_connection() uses
    the temp path.
    """
    db_dir = tmp_path / "finctl"
    db_path = db_dir / "data.db"

    import finctl.database as db_module
    import finctl.auth as auth_module

    monkeypatch.setattr(db_module, "FINCTL_DIR", db_dir)
    monkeypatch.setattr(db_module, "DB_PATH", db_path)
    monkeypatch.setattr(auth_module, "SESSION_FILE", db_dir / "session.json")

    return db_dir, db_path


@pytest.fixture()
def seeded_db(isolated_db, monkeypatch: pytest.MonkeyPatch):
    """
    Build on isolated_db:
    1. Initialise the SQLite schema.
    2. Create a test user with a known plain-text password.
    3. Seed default categories for that user.

    Yields (user_id, db_path, password) so individual tests can interact
    with the DB and issue real login calls.
    """
    db_dir, db_path = isolated_db

    import finctl.database as db_module
    import finctl.auth as auth_module

    db_module.init_db()

    # Create the test user via the real registration path so the password is
    # properly hashed and login_user() can verify it.
    plain_password = "senha123"
    from finctl.models import UserCreate
    user_id = auth_module.register_user(UserCreate(username="testuser", password=plain_password))

    yield user_id, db_path, plain_password


def _write_session(db_dir: Path, user_id: int, username: str) -> Path:
    """Write a valid session.json file to db_dir and return its path."""
    session_file = db_dir / "session.json"
    session_file.parent.mkdir(parents=True, exist_ok=True)
    session_file.write_text(
        json.dumps({"user_id": user_id, "username": username}),
        encoding="utf-8",
    )
    return session_file


# ---------------------------------------------------------------------------
# register tests
# ---------------------------------------------------------------------------


class TestRegister:
    """Tests for `finctl register`."""

    def test_register_valid_input_creates_user_and_exits_0(self, isolated_db):
        """A valid username/password pair creates the user and exits 0."""
        db_dir, db_path = isolated_db

        import finctl.database as db_module
        db_module.init_db()

        result = RUNNER.invoke(
            app,
            ["register"],
            input="newuser\nsecreta123\nsecreta123\n",
        )

        assert result.exit_code == 0
        assert "criada com sucesso" in result.output.lower() or "sucesso" in result.output

    def test_register_duplicate_username_exits_1(self, seeded_db):
        """Registering with an already-taken username exits 1."""
        user_id, db_path, password = seeded_db

        result = RUNNER.invoke(
            app,
            ["register"],
            input="testuser\noutropass\noutropass\n",
        )

        assert result.exit_code == 1
        assert "já existe" in result.output or "erro" in result.output.lower()

    def test_register_mismatched_password_exits_1(self, isolated_db):
        """Registering with non-matching password confirmation exits 1."""
        db_dir, db_path = isolated_db

        import finctl.database as db_module
        db_module.init_db()

        result = RUNNER.invoke(
            app,
            ["register"],
            input="usuario_novo\nsenha_a\nsenha_b\n",
        )

        assert result.exit_code == 1
        assert "não coincidem" in result.output or "coincidem" in result.output

    def test_register_username_too_short_exits_1(self, isolated_db):
        """Username shorter than 3 characters is rejected by the model and exits 1."""
        db_dir, db_path = isolated_db

        import finctl.database as db_module
        db_module.init_db()

        result = RUNNER.invoke(
            app,
            ["register"],
            input="ab\nsenha123\nsenha123\n",
        )

        assert result.exit_code == 1

    def test_register_password_too_short_exits_1(self, isolated_db):
        """Password shorter than 6 characters is rejected and exits 1."""
        db_dir, db_path = isolated_db

        import finctl.database as db_module
        db_module.init_db()

        result = RUNNER.invoke(
            app,
            ["register"],
            input="usuario_ok\nabc\nabc\n",
        )

        assert result.exit_code == 1


# ---------------------------------------------------------------------------
# login tests
# ---------------------------------------------------------------------------


class TestLogin:
    """Tests for `finctl login`."""

    def test_login_valid_credentials_writes_session_and_exits_0(self, seeded_db):
        """Logging in with correct credentials creates the session file and exits 0."""
        user_id, db_path, password = seeded_db

        import finctl.auth as auth_module
        session_file: Path = auth_module.SESSION_FILE

        result = RUNNER.invoke(
            app,
            ["login"],
            input=f"testuser\n{password}\n",
        )

        assert result.exit_code == 0
        assert session_file.exists(), "Session file was not created after login"
        assert "sucesso" in result.output.lower()

    def test_login_valid_credentials_session_contains_user_id(self, seeded_db):
        """The session file written after login contains the correct user_id."""
        user_id, db_path, password = seeded_db

        RUNNER.invoke(app, ["login"], input=f"testuser\n{password}\n")

        import finctl.auth as auth_module
        session = auth_module.load_session()

        assert session is not None
        assert session.user_id == user_id
        assert session.username == "testuser"

    def test_login_wrong_password_exits_1(self, seeded_db):
        """Providing an incorrect password exits 1 with an error message."""
        user_id, db_path, password = seeded_db

        result = RUNNER.invoke(
            app,
            ["login"],
            input="testuser\nsenha_errada\n",
        )

        assert result.exit_code == 1
        assert "inválidos" in result.output or "erro" in result.output.lower()

    def test_login_wrong_password_does_not_write_session(self, seeded_db):
        """A failed login attempt must not create or overwrite the session file."""
        user_id, db_path, password = seeded_db

        import finctl.auth as auth_module
        session_file: Path = auth_module.SESSION_FILE

        RUNNER.invoke(app, ["login"], input="testuser\nsenha_errada\n")

        assert not session_file.exists()

    def test_login_unknown_username_exits_1(self, seeded_db):
        """Logging in with a username that does not exist exits 1."""
        user_id, db_path, password = seeded_db

        result = RUNNER.invoke(
            app,
            ["login"],
            input=f"fantasma\n{password}\n",
        )

        assert result.exit_code == 1
        assert "inválidos" in result.output or "erro" in result.output.lower()


# ---------------------------------------------------------------------------
# logout tests
# ---------------------------------------------------------------------------


class TestLogout:
    """Tests for `finctl logout`."""

    def test_logout_removes_session_file_and_exits_0(self, seeded_db):
        """Logging out deletes the session file and exits 0."""
        user_id, db_path, password = seeded_db

        import finctl.auth as auth_module

        # First create a real session
        RUNNER.invoke(app, ["login"], input=f"testuser\n{password}\n")
        assert auth_module.SESSION_FILE.exists()

        result = RUNNER.invoke(app, ["logout"])

        assert result.exit_code == 0
        assert not auth_module.SESSION_FILE.exists()

    def test_logout_prints_farewell_message(self, seeded_db):
        """Logout prints a farewell message mentioning the username."""
        user_id, db_path, password = seeded_db

        RUNNER.invoke(app, ["login"], input=f"testuser\n{password}\n")

        result = RUNNER.invoke(app, ["logout"])

        assert result.exit_code == 0
        assert "encerrada" in result.output.lower() or "testuser" in result.output

    def test_logout_when_not_logged_in_exits_0(self, isolated_db):
        """Logout without an active session is graceful — exits 0."""
        db_dir, db_path = isolated_db

        import finctl.database as db_module
        db_module.init_db()

        result = RUNNER.invoke(app, ["logout"])

        assert result.exit_code == 0

    def test_logout_when_not_logged_in_shows_message(self, isolated_db):
        """Logout without an active session prints an informational message."""
        db_dir, db_path = isolated_db

        import finctl.database as db_module
        db_module.init_db()

        result = RUNNER.invoke(app, ["logout"])

        assert "nenhuma" in result.output.lower() or "sessão" in result.output.lower()


# ---------------------------------------------------------------------------
# Protected command without session tests
# ---------------------------------------------------------------------------


class TestProtectedCommandWithoutSession:
    """Tests that protected commands exit 1 when no session is active."""

    def test_list_without_session_exits_1(self, isolated_db):
        """Running `finctl list` without being logged in must exit 1."""
        db_dir, db_path = isolated_db

        import finctl.database as db_module
        db_module.init_db()

        result = RUNNER.invoke(app, ["list"])

        assert result.exit_code == 1

    def test_list_without_session_shows_auth_error_message(self, isolated_db):
        """Running `finctl list` without a session shows an authentication error."""
        db_dir, db_path = isolated_db

        import finctl.database as db_module
        db_module.init_db()

        result = RUNNER.invoke(app, ["list"])

        output_lower = result.output.lower()
        assert "autenticado" in output_lower or "login" in output_lower

    def test_category_list_without_session_exits_1(self, isolated_db):
        """Running `finctl category list` without a session exits 1."""
        db_dir, db_path = isolated_db

        import finctl.database as db_module
        db_module.init_db()

        result = RUNNER.invoke(app, ["category", "list"])

        assert result.exit_code == 1

    def test_add_receita_without_session_exits_1(self, isolated_db):
        """Running `finctl add receita` without a session exits 1."""
        db_dir, db_path = isolated_db

        import finctl.database as db_module
        db_module.init_db()

        result = RUNNER.invoke(app, ["add", "receita", "1000", "Salário"])

        assert result.exit_code == 1
