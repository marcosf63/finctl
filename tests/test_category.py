"""
Tests for the category management CLI commands: category add, category list.

Strategy
--------
- Every test runs against an isolated SQLite database in a pytest tmp_path
  directory, so the user's real ~/.finctl/ is never touched.
- `finctl.database.FINCTL_DIR`, `finctl.database.DB_PATH`, and
  `finctl.auth.SESSION_FILE` are monkey-patched before each test via the
  `isolated_db` fixture.
- `finctl.auth.require_session` is patched on the `finctl.commands.category`
  module so the commands run as a fake user without any real session file.
- The `seeded_db` fixture initialises the schema, creates a test user, seeds
  default categories, and patches require_session automatically.
- All fixtures use `monkeypatch` and are automatically reverted after each test.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner

from finctl.main import app
from finctl.models import Session

# ---------------------------------------------------------------------------
# Module-level runner
# ---------------------------------------------------------------------------

RUNNER = CliRunner()

# Default category names seeded per new user (from database.DEFAULT_CATEGORIES)
_DEFAULT_RECEITA_CATEGORIES = ["Salário", "Freelance"]
_DEFAULT_DESPESA_CATEGORIES = [
    "Alimentação", "Moradia", "Transporte", "Saúde", "Lazer", "Educação"
]
_ALL_DEFAULT_CATEGORIES = _DEFAULT_RECEITA_CATEGORIES + _DEFAULT_DESPESA_CATEGORIES


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """
    Redirect all database I/O to a temp directory.

    Patches both module-level names used by finctl.database (FINCTL_DIR and
    DB_PATH) so that every helper function that calls ensure_dirs() or
    get_connection() uses the temp path.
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
    2. Create a test user directly (no password hashing needed).
    3. Seed default categories for that user.
    4. Patch `finctl.auth.require_session` on the category command module so
       all commands run as the fake test user.

    Yields (user_id, db_path).
    """
    db_dir, db_path = isolated_db

    import finctl.database as db_module

    db_module.init_db()

    user_id = db_module.create_user("testuser", "hashed_pw_placeholder")
    db_module.seed_default_categories(user_id)

    fake_session = Session(user_id=user_id, username="testuser")

    monkeypatch.setattr("finctl.commands.category.require_session", lambda: fake_session)

    yield user_id, db_path


# ---------------------------------------------------------------------------
# category list tests
# ---------------------------------------------------------------------------


class TestCategoryList:
    """Tests for `finctl category list`."""

    def test_category_list_returns_default_categories(self, seeded_db):
        """After registration, all default categories are shown by category list."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["category", "list"])

        assert result.exit_code == 0
        for name in _ALL_DEFAULT_CATEGORIES:
            assert name in result.output, f"Default category '{name}' not found in output"

    def test_category_list_shows_receita_type(self, seeded_db):
        """category list shows 'receita' as the type for income categories."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["category", "list"])

        assert result.exit_code == 0
        assert "receita" in result.output.lower()

    def test_category_list_shows_despesa_type(self, seeded_db):
        """category list shows 'despesa' as the type for expense categories."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["category", "list"])

        assert result.exit_code == 0
        assert "despesa" in result.output.lower()

    def test_category_list_shows_all_default_receita_categories(self, seeded_db):
        """All default receita categories are present in the list output."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["category", "list"])

        assert result.exit_code == 0
        for name in _DEFAULT_RECEITA_CATEGORIES:
            assert name in result.output, f"Receita category '{name}' missing from list"

    def test_category_list_shows_all_default_despesa_categories(self, seeded_db):
        """All default despesa categories are present in the list output."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["category", "list"])

        assert result.exit_code == 0
        for name in _DEFAULT_DESPESA_CATEGORIES:
            assert name in result.output, f"Despesa category '{name}' missing from list"

    def test_category_list_after_adding_shows_new_category(self, seeded_db):
        """A newly added category appears in the subsequent category list output."""
        user_id, db_path = seeded_db

        RUNNER.invoke(app, ["category", "add", "Investimentos", "receita"])

        result = RUNNER.invoke(app, ["category", "list"])

        assert result.exit_code == 0
        assert "Investimentos" in result.output

    def test_category_list_new_despesa_category_appears(self, seeded_db):
        """A new despesa category is correctly shown after addition."""
        user_id, db_path = seeded_db

        RUNNER.invoke(app, ["category", "add", "Academia", "despesa"])

        result = RUNNER.invoke(app, ["category", "list"])

        assert result.exit_code == 0
        assert "Academia" in result.output


# ---------------------------------------------------------------------------
# category add tests
# ---------------------------------------------------------------------------


class TestCategoryAdd:
    """Tests for `finctl category add`."""

    def test_category_add_receita_exits_0(self, seeded_db):
        """Adding a new receita category exits 0."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["category", "add", "Dividendos", "receita"])

        assert result.exit_code == 0

    def test_category_add_receita_shows_success_message(self, seeded_db):
        """Adding a new receita category prints a success message."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["category", "add", "Dividendos", "receita"])

        assert result.exit_code == 0
        assert "Dividendos" in result.output

    def test_category_add_receita_persists_in_db(self, seeded_db):
        """Adding a receita category stores it in the database."""
        user_id, db_path = seeded_db

        import finctl.database as db_module

        RUNNER.invoke(app, ["category", "add", "Dividendos", "receita"])

        row = db_module.get_category_by_name(user_id, "Dividendos")
        assert row is not None
        assert row["type"] == "receita"

    def test_category_add_despesa_exits_0(self, seeded_db):
        """Adding a new despesa category exits 0."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["category", "add", "Streaming", "despesa"])

        assert result.exit_code == 0

    def test_category_add_despesa_persists_in_db(self, seeded_db):
        """Adding a despesa category stores it in the database with correct type."""
        user_id, db_path = seeded_db

        import finctl.database as db_module

        RUNNER.invoke(app, ["category", "add", "Streaming", "despesa"])

        row = db_module.get_category_by_name(user_id, "Streaming")
        assert row is not None
        assert row["type"] == "despesa"

    def test_category_add_duplicate_name_exits_1(self, seeded_db):
        """Adding a category with an existing name exits 1."""
        user_id, db_path = seeded_db

        # "Salário" is already seeded as a default receita category
        result = RUNNER.invoke(app, ["category", "add", "Salário", "receita"])

        assert result.exit_code == 1

    def test_category_add_duplicate_name_shows_warning(self, seeded_db):
        """Adding a duplicate category prints a warning message."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["category", "add", "Salário", "receita"])

        assert result.exit_code == 1
        output_lower = result.output.lower()
        assert "já existe" in output_lower or "aviso" in output_lower

    def test_category_add_invalid_type_exits_1(self, seeded_db):
        """Passing an unrecognised type exits 1."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["category", "add", "Misc", "ganho"])

        assert result.exit_code == 1

    def test_category_add_invalid_type_shows_error_message(self, seeded_db):
        """Passing an unrecognised type shows an error message."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["category", "add", "Misc", "ganho"])

        assert result.exit_code == 1
        output_lower = result.output.lower()
        assert "inválido" in output_lower or "tipo" in output_lower

    def test_category_add_invalid_type_uppercase_exits_1(self, seeded_db):
        """Type argument is case-normalised; completely wrong value still exits 1."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["category", "add", "Misc", "INCOME"])

        assert result.exit_code == 1

    def test_category_add_type_receita_case_insensitive(self, seeded_db):
        """Type 'RECEITA' (uppercase) is accepted and normalised to 'receita'."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["category", "add", "Aluguel_recebido", "RECEITA"])

        assert result.exit_code == 0

    def test_category_add_type_despesa_case_insensitive(self, seeded_db):
        """Type 'DESPESA' (uppercase) is accepted and normalised to 'despesa'."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["category", "add", "Internet", "DESPESA"])

        assert result.exit_code == 0

    def test_category_add_increments_list_count(self, seeded_db):
        """After adding a new category the list contains one more entry."""
        user_id, db_path = seeded_db

        import finctl.database as db_module

        before = len(db_module.list_categories(user_id))

        RUNNER.invoke(app, ["category", "add", "Nova_Categoria", "despesa"])

        after = len(db_module.list_categories(user_id))
        assert after == before + 1

    @pytest.mark.parametrize("name,type_", [
        ("Aluguel", "receita"),
        ("Farmácia", "despesa"),
        ("Bônus", "receita"),
        ("Pet", "despesa"),
    ])
    def test_category_add_various_valid_inputs(self, seeded_db, name, type_):
        """Parametrised test: a range of valid name/type combinations all exit 0."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["category", "add", name, type_])

        assert result.exit_code == 0
