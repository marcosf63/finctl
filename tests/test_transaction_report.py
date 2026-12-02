"""
Tests for transaction and report CLI commands:
  finctl add receita / despesa
  finctl list
  finctl delete
  finctl report mes / ano / categorias

Strategy
--------
- Every test runs against an isolated SQLite database in a pytest tmp_path
  directory, so the user's real ~/.finctl/ is never touched.
- `finctl.database.FINCTL_DIR`, `finctl.database.DB_PATH`, and
  `finctl.auth.SESSION_FILE` are monkey-patched before each test via the
  `isolated_db` fixture.
- `finctl.auth.require_session` is patched on each command module that uses it
  (transaction and report) so commands run as a fake user without a real
  session file.
- The `seeded_db` fixture initialises the schema, creates a test user, and
  seeds default categories.
- Helper `_insert_transaction` writes directly to the temp DB for fast test
  setup that bypasses the CLI layer.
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

# Well-known category names from database.DEFAULT_CATEGORIES
_RECEITA_CAT = "Salário"
_RECEITA_CAT2 = "Freelance"
_DESPESA_CAT = "Alimentação"
_DESPESA_CAT2 = "Transporte"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """
    Redirect all database I/O to a temp directory.

    Patches both module-level names used by finctl.database (FINCTL_DIR and
    DB_PATH) and also the SESSION_FILE used by finctl.auth.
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
    4. Patch `finctl.auth.require_session` on the transaction and report command
       modules so all protected commands run as the fake test user.

    Yields (user_id, db_path).
    """
    db_dir, db_path = isolated_db

    import finctl.database as db_module

    db_module.init_db()

    user_id = db_module.create_user("testuser", "hashed_pw_placeholder")
    db_module.seed_default_categories(user_id)

    fake_session = Session(user_id=user_id, username="testuser")

    monkeypatch.setattr("finctl.commands.transaction.require_session", lambda: fake_session)
    monkeypatch.setattr("finctl.commands.report.require_session", lambda: fake_session)

    yield user_id, db_path


# ---------------------------------------------------------------------------
# DB helper utilities
# ---------------------------------------------------------------------------


def _insert_transaction(
    db_path: Path,
    user_id: int,
    *,
    tipo: str,
    categoria: str,
    valor: float,
    data: str,
    descricao: str = "",
) -> int:
    """Insert a transaction directly into the temp DB and return its id."""
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        cat_row = conn.execute(
            "SELECT id FROM categories WHERE user_id = ? AND LOWER(name) = LOWER(?)",
            (user_id, categoria),
        ).fetchone()
        assert cat_row is not None, f"Category '{categoria}' not found in seeded DB"
        cur = conn.execute(
            "INSERT INTO transactions (user_id, type, amount, category_id, description, date)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, tipo, valor, cat_row[0], descricao or None, data),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def _count_transactions(db_path: Path, user_id: int) -> int:
    """Return the number of transactions in the DB for the given user."""
    conn = sqlite3.connect(str(db_path))
    try:
        row = conn.execute(
            "SELECT COUNT(*) FROM transactions WHERE user_id = ?", (user_id,)
        ).fetchone()
        return row[0]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# finctl add tests
# ---------------------------------------------------------------------------


class TestAddTransaction:
    """Tests for `finctl add receita` and `finctl add despesa`."""

    def test_add_receita_exits_0(self, seeded_db):
        """Adding a receita with valid args exits 0."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["add", "receita", "1500.00", _RECEITA_CAT])

        assert result.exit_code == 0

    def test_add_receita_inserts_into_db(self, seeded_db):
        """Adding a receita persists exactly one transaction in the database."""
        user_id, db_path = seeded_db

        RUNNER.invoke(app, ["add", "receita", "1500.00", _RECEITA_CAT])

        assert _count_transactions(db_path, user_id) == 1

    def test_add_receita_shows_success_message(self, seeded_db):
        """Adding a receita prints a success message with the value."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["add", "receita", "1500.00", _RECEITA_CAT])

        assert result.exit_code == 0
        assert "1.500,00" in result.output or "adicionada" in result.output.lower()

    def test_add_despesa_exits_0(self, seeded_db):
        """Adding a despesa with valid args exits 0."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["add", "despesa", "250.00", _DESPESA_CAT])

        assert result.exit_code == 0

    def test_add_despesa_inserts_into_db(self, seeded_db):
        """Adding a despesa persists exactly one transaction in the database."""
        user_id, db_path = seeded_db

        RUNNER.invoke(app, ["add", "despesa", "250.00", _DESPESA_CAT])

        assert _count_transactions(db_path, user_id) == 1

    def test_add_unknown_category_exits_1(self, seeded_db):
        """Adding a transaction with an unknown category exits 1."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["add", "receita", "100.00", "CategoriaInexistente"])

        assert result.exit_code == 1

    def test_add_unknown_category_shows_error(self, seeded_db):
        """Adding with an unknown category prints a 'not found' error message."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["add", "receita", "100.00", "CategoriaInexistente"])

        assert result.exit_code == 1
        output_lower = result.output.lower()
        assert "não encontrada" in output_lower or "categoria" in output_lower

    def test_add_category_type_mismatch_exits_1(self, seeded_db):
        """Adding a receita using a despesa category exits 1."""
        user_id, db_path = seeded_db

        # _DESPESA_CAT is a 'despesa' category; using it for 'receita' is invalid
        result = RUNNER.invoke(app, ["add", "receita", "100.00", _DESPESA_CAT])

        assert result.exit_code == 1

    def test_add_category_type_mismatch_shows_error(self, seeded_db):
        """Type mismatch prints an informative error about incompatible types."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["add", "receita", "100.00", _DESPESA_CAT])

        assert result.exit_code == 1
        output_lower = result.output.lower()
        assert "incompatível" in output_lower or "tipo" in output_lower

    def test_add_despesa_to_receita_category_exits_1(self, seeded_db):
        """Adding a despesa using a receita category exits 1."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["add", "despesa", "100.00", _RECEITA_CAT])

        assert result.exit_code == 1

    def test_add_invalid_date_format_exits_1(self, seeded_db):
        """Passing an invalid date format with --data exits 1."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(
            app,
            ["add", "receita", "1000.00", _RECEITA_CAT, "--data", "15/03/2024"],
        )

        assert result.exit_code == 1

    def test_add_invalid_date_shows_error(self, seeded_db):
        """Invalid date format prints an error message mentioning the format."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(
            app,
            ["add", "receita", "1000.00", _RECEITA_CAT, "--data", "15/03/2024"],
        )

        assert result.exit_code == 1
        output_lower = result.output.lower()
        assert "data" in output_lower or "inválid" in output_lower

    def test_add_with_explicit_data_uses_that_date(self, seeded_db):
        """The --data option overrides the default (today) with the given date."""
        user_id, db_path = seeded_db

        RUNNER.invoke(
            app,
            ["add", "receita", "1000.00", _RECEITA_CAT, "--data", "2024-06-01"],
        )

        conn = sqlite3.connect(str(db_path))
        try:
            row = conn.execute(
                "SELECT date FROM transactions WHERE user_id = ?", (user_id,)
            ).fetchone()
            assert row is not None
            assert row[0] == "2024-06-01"
        finally:
            conn.close()

    def test_add_with_desc_stores_description(self, seeded_db):
        """The --desc option stores the description in the database."""
        user_id, db_path = seeded_db

        RUNNER.invoke(
            app,
            ["add", "receita", "1000.00", _RECEITA_CAT, "--desc", "Pagamento março"],
        )

        conn = sqlite3.connect(str(db_path))
        try:
            row = conn.execute(
                "SELECT description FROM transactions WHERE user_id = ?", (user_id,)
            ).fetchone()
            assert row is not None
            assert row[0] == "Pagamento março"
        finally:
            conn.close()

    def test_add_without_desc_description_is_null(self, seeded_db):
        """When --desc is omitted the description stored in the DB is NULL."""
        user_id, db_path = seeded_db

        RUNNER.invoke(app, ["add", "receita", "1000.00", _RECEITA_CAT])

        conn = sqlite3.connect(str(db_path))
        try:
            row = conn.execute(
                "SELECT description FROM transactions WHERE user_id = ?", (user_id,)
            ).fetchone()
            assert row is not None
            assert row[0] is None
        finally:
            conn.close()


# ---------------------------------------------------------------------------
# finctl list tests
# ---------------------------------------------------------------------------


class TestListTransactions:
    """Tests for `finctl list`."""

    def test_list_shows_all_transactions(self, seeded_db):
        """list without filters shows all inserted transactions."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=1000.0, data="2024-01-10")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=200.0, data="2024-01-15")

        result = RUNNER.invoke(app, ["list"])

        assert result.exit_code == 0
        assert "1.000,00" in result.output or "1000" in result.output
        assert "200,00" in result.output or "200" in result.output

    def test_list_no_transactions_shows_empty_message(self, seeded_db):
        """list with no transactions shows an empty/no-results message."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["list"])

        assert result.exit_code == 0
        output_lower = result.output.lower()
        assert "nenhuma" in output_lower or "encontrada" in output_lower

    def test_list_filter_mes_returns_only_that_month(self, seeded_db):
        """--mes filter returns only transactions from the given month."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=500.0, data="2024-03-05")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=100.0, data="2024-04-10")

        result = RUNNER.invoke(app, ["list", "--mes", "3"])

        assert result.exit_code == 0
        assert "2024-03-05" in result.output
        assert "2024-04-10" not in result.output

    def test_list_filter_ano_returns_only_that_year(self, seeded_db):
        """--ano filter returns only transactions from the given year."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=800.0, data="2023-11-01")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=120.0, data="2024-11-01")

        result = RUNNER.invoke(app, ["list", "--ano", "2024"])

        assert result.exit_code == 0
        assert "2024-11-01" in result.output
        assert "2023-11-01" not in result.output

    def test_list_filter_tipo_receita_shows_only_receitas(self, seeded_db):
        """--tipo receita shows only income transactions."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=2000.0, data="2024-02-01")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=400.0, data="2024-02-05")

        result = RUNNER.invoke(app, ["list", "--tipo", "receita"])

        assert result.exit_code == 0
        assert "2.000,00" in result.output or "2000" in result.output
        # Despesa value must not appear
        assert "400,00" not in result.output and "400.00" not in result.output

    def test_list_filter_tipo_despesa_shows_only_despesas(self, seeded_db):
        """--tipo despesa shows only expense transactions."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=2000.0, data="2024-02-01")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=400.0, data="2024-02-05")

        result = RUNNER.invoke(app, ["list", "--tipo", "despesa"])

        assert result.exit_code == 0
        assert "400,00" in result.output or "400" in result.output
        assert "2.000,00" not in result.output and "2000.00" not in result.output

    def test_list_filter_categoria_shows_only_matching(self, seeded_db):
        """--categoria filters transactions to only the named category."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=1200.0, data="2024-01-05")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=300.0, data="2024-01-10")

        result = RUNNER.invoke(app, ["list", "--categoria", _RECEITA_CAT])

        assert result.exit_code == 0
        assert _RECEITA_CAT in result.output
        # The despesa value must not appear
        assert "300,00" not in result.output and "300.00" not in result.output

    def test_list_shows_category_name_in_output(self, seeded_db):
        """The category name is displayed in the list output."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=500.0, data="2024-05-01")

        result = RUNNER.invoke(app, ["list"])

        assert result.exit_code == 0
        assert _RECEITA_CAT in result.output

    def test_list_shows_description_when_present(self, seeded_db):
        """When a transaction has a description both words appear in the list output.

        Rich may wrap long cell content across multiple lines, so we check that
        each word of the description is present somewhere in the output rather
        than requiring the full phrase on a single line.
        """
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=750.0, data="2024-07-01", descricao="Projeto especial")

        result = RUNNER.invoke(app, ["list"])

        assert result.exit_code == 0
        # Rich may line-wrap cell content; check each word individually
        assert "Projeto" in result.output
        assert "especial" in result.output

    def test_list_shows_summary_panel(self, seeded_db):
        """The list output includes a summary section with totals."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=1000.0, data="2024-01-10")

        result = RUNNER.invoke(app, ["list"])

        assert result.exit_code == 0
        output_lower = result.output.lower()
        assert "receitas" in output_lower or "saldo" in output_lower


# ---------------------------------------------------------------------------
# finctl delete tests
# ---------------------------------------------------------------------------


class TestDeleteTransaction:
    """Tests for `finctl delete`."""

    def test_delete_with_force_removes_transaction(self, seeded_db):
        """delete <id> --force removes the transaction without prompting."""
        user_id, db_path = seeded_db

        tx_id = _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                                    valor=100.0, data="2024-01-01")
        assert _count_transactions(db_path, user_id) == 1

        result = RUNNER.invoke(app, ["delete", str(tx_id), "--force"])

        assert result.exit_code == 0
        assert _count_transactions(db_path, user_id) == 0

    def test_delete_with_force_shows_success_message(self, seeded_db):
        """delete --force prints a success confirmation message."""
        user_id, db_path = seeded_db

        tx_id = _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                                    valor=100.0, data="2024-01-01")

        result = RUNNER.invoke(app, ["delete", str(tx_id), "--force"])

        assert result.exit_code == 0
        assert "removida" in result.output.lower() or str(tx_id) in result.output

    def test_delete_nonexistent_id_exits_1(self, seeded_db):
        """Attempting to delete a non-existent transaction ID exits 1."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["delete", "99999", "--force"])

        assert result.exit_code == 1

    def test_delete_nonexistent_id_shows_error(self, seeded_db):
        """Attempting to delete a non-existent ID prints an error message."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["delete", "99999", "--force"])

        assert result.exit_code == 1
        output_lower = result.output.lower()
        assert "não encontrada" in output_lower or "99999" in result.output

    def test_delete_without_force_input_n_cancels(self, seeded_db):
        """Responding 'n' to the confirmation prompt cancels the deletion."""
        user_id, db_path = seeded_db

        tx_id = _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                                    valor=50.0, data="2024-02-01")

        result = RUNNER.invoke(app, ["delete", str(tx_id)], input="n\n")

        assert result.exit_code == 0
        # Transaction must still exist
        assert _count_transactions(db_path, user_id) == 1
        assert "cancelada" in result.output.lower() or "cancelad" in result.output.lower()

    def test_delete_without_force_input_y_deletes(self, seeded_db):
        """Responding 'y' to the confirmation prompt deletes the transaction."""
        user_id, db_path = seeded_db

        tx_id = _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                                    valor=50.0, data="2024-02-01")

        result = RUNNER.invoke(app, ["delete", str(tx_id)], input="y\n")

        assert result.exit_code == 0
        assert _count_transactions(db_path, user_id) == 0

    def test_delete_does_not_remove_other_user_transactions(self, seeded_db, isolated_db,
                                                             monkeypatch: pytest.MonkeyPatch):
        """A transaction belonging to another user is not deleted."""
        user_id, db_path = seeded_db

        import finctl.database as db_module

        # Create a second user
        other_user_id = db_module.create_user("otheruser", "hashed_pw")
        db_module.seed_default_categories(other_user_id)

        # Insert a transaction for the second user using raw SQL
        conn = sqlite3.connect(str(db_path))
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            cat_row = conn.execute(
                "SELECT id FROM categories WHERE user_id = ? AND LOWER(name) = LOWER(?)",
                (other_user_id, _RECEITA_CAT),
            ).fetchone()
            cur = conn.execute(
                "INSERT INTO transactions (user_id, type, amount, category_id, description, date)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (other_user_id, "receita", 999.0, cat_row[0], None, "2024-01-01"),
            )
            other_tx_id = cur.lastrowid
            conn.commit()
        finally:
            conn.close()

        # testuser tries to delete the other user's transaction
        result = RUNNER.invoke(app, ["delete", str(other_tx_id), "--force"])

        # Should exit 1 (not found for this user) and the row must remain
        assert result.exit_code == 1
        conn2 = sqlite3.connect(str(db_path))
        try:
            row = conn2.execute(
                "SELECT id FROM transactions WHERE id = ? AND user_id = ?",
                (other_tx_id, other_user_id),
            ).fetchone()
            assert row is not None, "Other user's transaction was incorrectly deleted"
        finally:
            conn2.close()


# ---------------------------------------------------------------------------
# finctl report mes tests
# ---------------------------------------------------------------------------


class TestReportMes:
    """Tests for `finctl report mes`."""

    def test_report_mes_shows_receita_total(self, seeded_db):
        """report mes shows the correct total for receitas."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=3000.0, data="2024-05-10")

        result = RUNNER.invoke(app, ["report", "mes", "--mes", "5", "--ano", "2024"])

        assert result.exit_code == 0
        assert "3.000,00" in result.output

    def test_report_mes_shows_despesa_total(self, seeded_db):
        """report mes shows the correct total for despesas."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=750.0, data="2024-05-15")

        result = RUNNER.invoke(app, ["report", "mes", "--mes", "5", "--ano", "2024"])

        assert result.exit_code == 0
        assert "750,00" in result.output

    def test_report_mes_shows_saldo(self, seeded_db):
        """report mes shows the saldo (receitas minus despesas)."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=2000.0, data="2024-05-01")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=500.0, data="2024-05-10")

        result = RUNNER.invoke(app, ["report", "mes", "--mes", "5", "--ano", "2024"])

        assert result.exit_code == 0
        # Saldo = 2000 - 500 = 1500
        assert "1.500,00" in result.output

    def test_report_mes_shows_category_breakdown(self, seeded_db):
        """report mes shows the per-category breakdown table."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=1500.0, data="2024-06-01")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=300.0, data="2024-06-10")

        result = RUNNER.invoke(app, ["report", "mes", "--mes", "6", "--ano", "2024"])

        assert result.exit_code == 0
        assert _RECEITA_CAT in result.output
        assert _DESPESA_CAT in result.output

    def test_report_mes_shows_month_year_heading(self, seeded_db):
        """report mes includes the month name and year in its heading."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=1000.0, data="2024-08-01")

        result = RUNNER.invoke(app, ["report", "mes", "--mes", "8", "--ano", "2024"])

        assert result.exit_code == 0
        # August in Portuguese is "Agosto"
        assert "Agosto" in result.output
        assert "2024" in result.output

    def test_report_mes_positive_saldo_shows_in_output(self, seeded_db):
        """When saldo is positive the output contains a positive balance indicator."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=5000.0, data="2024-07-01")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=1000.0, data="2024-07-05")

        result = RUNNER.invoke(app, ["report", "mes", "--mes", "7", "--ano", "2024"])

        assert result.exit_code == 0
        # Positive saldo = 4000; also check for the upward chart icon in raw output
        assert "4.000,00" in result.output

    def test_report_mes_no_transactions_shows_empty_message(self, seeded_db):
        """report mes with no transactions in the period shows an empty message."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["report", "mes", "--mes", "1", "--ano", "2000"])

        assert result.exit_code == 0
        output_lower = result.output.lower()
        assert "nenhuma" in output_lower or "registrada" in output_lower

    def test_report_mes_multiple_categories_breakdown(self, seeded_db):
        """report mes breakdown shows each category that had transactions."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=1000.0, data="2024-09-01")
        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT2,
                            valor=500.0, data="2024-09-05")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=200.0, data="2024-09-10")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT2,
                            valor=100.0, data="2024-09-15")

        result = RUNNER.invoke(app, ["report", "mes", "--mes", "9", "--ano", "2024"])

        assert result.exit_code == 0
        assert _RECEITA_CAT in result.output
        assert _RECEITA_CAT2 in result.output
        assert _DESPESA_CAT in result.output
        assert _DESPESA_CAT2 in result.output


# ---------------------------------------------------------------------------
# finctl report ano tests
# ---------------------------------------------------------------------------


class TestReportAno:
    """Tests for `finctl report ano`."""

    def test_report_ano_shows_per_month_rows(self, seeded_db):
        """report ano shows one row per month that had transactions."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=1000.0, data="2024-01-10")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=200.0, data="2024-03-15")

        result = RUNNER.invoke(app, ["report", "ano", "--ano", "2024"])

        assert result.exit_code == 0
        # January and March in Portuguese
        assert "Janeiro" in result.output
        assert "Março" in result.output

    def test_report_ano_shows_yearly_total_row(self, seeded_db):
        """report ano shows a yearly totals/TOTAL footer row."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=1500.0, data="2024-02-01")

        result = RUNNER.invoke(app, ["report", "ano", "--ano", "2024"])

        assert result.exit_code == 0
        assert "TOTAL" in result.output

    def test_report_ano_shows_year_in_heading(self, seeded_db):
        """report ano includes the target year in the report heading."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=1000.0, data="2024-06-01")

        result = RUNNER.invoke(app, ["report", "ano", "--ano", "2024"])

        assert result.exit_code == 0
        assert "2024" in result.output

    def test_report_ano_no_transactions_shows_empty_message(self, seeded_db):
        """report ano with no transactions shows an empty-year message."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["report", "ano", "--ano", "2000"])

        assert result.exit_code == 0
        output_lower = result.output.lower()
        assert "nenhuma" in output_lower or "2000" in result.output

    def test_report_ano_receita_total_correct(self, seeded_db):
        """report ano yearly total for receitas is the sum of all months."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=1000.0, data="2024-01-05")
        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=2000.0, data="2024-06-10")

        result = RUNNER.invoke(app, ["report", "ano", "--ano", "2024"])

        assert result.exit_code == 0
        # Yearly total should be 3000
        assert "3.000,00" in result.output

    def test_report_ano_despesa_total_correct(self, seeded_db):
        """report ano yearly total for despesas is the sum across months."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=300.0, data="2024-02-05")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=700.0, data="2024-09-20")

        result = RUNNER.invoke(app, ["report", "ano", "--ano", "2024"])

        assert result.exit_code == 0
        # Yearly despesa total = 1000
        assert "1.000,00" in result.output

    def test_report_ano_does_not_show_other_year_data(self, seeded_db):
        """report ano for 2024 does not include transactions from 2023."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=999.0, data="2023-12-31")
        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=1500.0, data="2024-01-01")

        result = RUNNER.invoke(app, ["report", "ano", "--ano", "2024"])

        assert result.exit_code == 0
        # Only 2024 data: 1500; 999 must not appear in totals
        assert "1.500,00" in result.output
        assert "999,00" not in result.output


# ---------------------------------------------------------------------------
# finctl report categorias tests
# ---------------------------------------------------------------------------


class TestReportCategorias:
    """Tests for `finctl report categorias`."""

    def test_report_categorias_shows_category_names(self, seeded_db):
        """report categorias shows the names of categories that had transactions."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=1000.0, data="2024-04-01")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=250.0, data="2024-04-05")

        result = RUNNER.invoke(app, ["report", "categorias", "--mes", "4", "--ano", "2024"])

        assert result.exit_code == 0
        assert _RECEITA_CAT in result.output
        assert _DESPESA_CAT in result.output

    def test_report_categorias_shows_totals(self, seeded_db):
        """report categorias shows the monetary totals per category."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=1200.0, data="2024-04-01")

        result = RUNNER.invoke(app, ["report", "categorias", "--mes", "4", "--ano", "2024"])

        assert result.exit_code == 0
        assert "1.200,00" in result.output

    def test_report_categorias_shows_percentages(self, seeded_db):
        """report categorias shows percentage values in the output."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=1000.0, data="2024-04-01")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=500.0, data="2024-04-10")

        result = RUNNER.invoke(app, ["report", "categorias", "--mes", "4", "--ano", "2024"])

        assert result.exit_code == 0
        # 100% share when each category is the only one of its type
        assert "100.0%" in result.output

    def test_report_categorias_shows_summary_footer(self, seeded_db):
        """report categorias includes a summary footer with receitas, despesas, saldo."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=2000.0, data="2024-10-01")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=800.0, data="2024-10-10")

        result = RUNNER.invoke(app, ["report", "categorias", "--mes", "10", "--ano", "2024"])

        assert result.exit_code == 0
        output_lower = result.output.lower()
        assert "receitas" in output_lower
        assert "despesas" in output_lower
        assert "saldo" in output_lower

    def test_report_categorias_no_transactions_shows_empty_message(self, seeded_db):
        """report categorias with no data shows a no-transactions message."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["report", "categorias", "--mes", "1", "--ano", "2000"])

        assert result.exit_code == 0
        output_lower = result.output.lower()
        assert "nenhuma" in output_lower or "registrada" in output_lower

    def test_report_categorias_shows_month_label(self, seeded_db):
        """report categorias includes the month name and year in its heading."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=500.0, data="2024-11-01")

        result = RUNNER.invoke(app, ["report", "categorias", "--mes", "11", "--ano", "2024"])

        assert result.exit_code == 0
        # November in Portuguese is "Novembro"
        assert "Novembro" in result.output
        assert "2024" in result.output

    def test_report_categorias_multiple_categories_all_shown(self, seeded_db):
        """All categories that had transactions in the period appear in the report."""
        user_id, db_path = seeded_db

        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
                            valor=1000.0, data="2024-12-01")
        _insert_transaction(db_path, user_id, tipo="receita", categoria=_RECEITA_CAT2,
                            valor=400.0, data="2024-12-05")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=300.0, data="2024-12-10")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT2,
                            valor=150.0, data="2024-12-15")

        result = RUNNER.invoke(app, ["report", "categorias", "--mes", "12", "--ano", "2024"])

        assert result.exit_code == 0
        for cat in (_RECEITA_CAT, _RECEITA_CAT2, _DESPESA_CAT, _DESPESA_CAT2):
            assert cat in result.output, f"Category '{cat}' missing from categorias report"

    def test_report_categorias_percentage_adds_up_to_100_per_type(self, seeded_db):
        """The sum of percentages per type should be 100% when rounded correctly."""
        user_id, db_path = seeded_db

        # Two despesa categories: 600 + 400 = 1000 total despesas
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
                            valor=600.0, data="2024-03-01")
        _insert_transaction(db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT2,
                            valor=400.0, data="2024-03-05")

        result = RUNNER.invoke(app, ["report", "categorias", "--mes", "3", "--ano", "2024"])

        assert result.exit_code == 0
        # 600/1000 = 60.0%, 400/1000 = 40.0%
        assert "60.0%" in result.output
        assert "40.0%" in result.output


# ---------------------------------------------------------------------------
# finctl edit tests
# ---------------------------------------------------------------------------


def _fetch_transaction_row(db_path, user_id: int, tx_id: int) -> dict:
    """Return a transaction row as a plain dict for direct DB assertions."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            """
            SELECT t.*, c.name AS category_name
            FROM transactions t
            JOIN categories c ON c.id = t.category_id
            WHERE t.user_id = ? AND t.id = ?
            """,
            (user_id, tx_id),
        ).fetchone()
        return dict(row) if row is not None else {}
    finally:
        conn.close()


class TestEditTransaction:
    """Tests for `finctl edit <id> [--valor] [--categoria] [--desc] [--data]`."""

    # ------------------------------------------------------------------
    # Happy-path: individual field updates
    # ------------------------------------------------------------------

    def test_edit_valor_exits_0(self, seeded_db):
        """edit <id> --valor with a valid positive amount exits 0."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
            valor=1000.0, data="2024-01-10",
        )

        result = RUNNER.invoke(app, ["edit", str(tx_id), "--valor", "2000.00"])

        assert result.exit_code == 0

    def test_edit_valor_shows_success_message(self, seeded_db):
        """edit --valor prints the updated transaction info."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
            valor=1000.0, data="2024-01-10",
        )

        result = RUNNER.invoke(app, ["edit", str(tx_id), "--valor", "2000.00"])

        assert result.exit_code == 0
        assert "atualizada" in result.output.lower() or str(tx_id) in result.output

    def test_edit_valor_persists_in_db(self, seeded_db):
        """edit --valor actually changes the amount stored in the database."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
            valor=1000.0, data="2024-01-10",
        )

        RUNNER.invoke(app, ["edit", str(tx_id), "--valor", "3500.50"])

        row = _fetch_transaction_row(db_path, user_id, tx_id)
        assert row["amount"] == 3500.50

    def test_edit_categoria_exits_0(self, seeded_db):
        """edit <id> --categoria with a compatible category exits 0."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
            valor=500.0, data="2024-02-05",
        )

        result = RUNNER.invoke(app, ["edit", str(tx_id), "--categoria", _RECEITA_CAT2])

        assert result.exit_code == 0

    def test_edit_categoria_persists_in_db(self, seeded_db):
        """edit --categoria changes the category stored in the database."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
            valor=500.0, data="2024-02-05",
        )

        RUNNER.invoke(app, ["edit", str(tx_id), "--categoria", _RECEITA_CAT2])

        row = _fetch_transaction_row(db_path, user_id, tx_id)
        assert row["category_name"].lower() == _RECEITA_CAT2.lower()

    def test_edit_desc_exits_0(self, seeded_db):
        """edit <id> --desc with a new description exits 0."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
            valor=200.0, data="2024-03-01",
        )

        result = RUNNER.invoke(app, ["edit", str(tx_id), "--desc", "Almoço executivo"])

        assert result.exit_code == 0

    def test_edit_desc_persists_in_db(self, seeded_db):
        """edit --desc stores the new description in the database."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
            valor=200.0, data="2024-03-01",
        )

        RUNNER.invoke(app, ["edit", str(tx_id), "--desc", "Almoço executivo"])

        row = _fetch_transaction_row(db_path, user_id, tx_id)
        assert row["description"] == "Almoço executivo"

    def test_edit_data_exits_0(self, seeded_db):
        """edit <id> --data with a valid ISO date exits 0."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
            valor=150.0, data="2024-04-01",
        )

        result = RUNNER.invoke(app, ["edit", str(tx_id), "--data", "2024-04-15"])

        assert result.exit_code == 0

    def test_edit_data_persists_in_db(self, seeded_db):
        """edit --data updates the date stored in the database."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
            valor=150.0, data="2024-04-01",
        )

        RUNNER.invoke(app, ["edit", str(tx_id), "--data", "2024-04-15"])

        row = _fetch_transaction_row(db_path, user_id, tx_id)
        assert row["date"] == "2024-04-15"

    # ------------------------------------------------------------------
    # Happy-path: multiple fields at once
    # ------------------------------------------------------------------

    def test_edit_multiple_fields_exits_0(self, seeded_db):
        """edit with several flags provided at once exits 0."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
            valor=1000.0, data="2024-05-01",
        )

        result = RUNNER.invoke(
            app,
            [
                "edit", str(tx_id),
                "--valor", "1800.00",
                "--categoria", _RECEITA_CAT2,
                "--desc", "Projeto novo",
                "--data", "2024-05-20",
            ],
        )

        assert result.exit_code == 0

    def test_edit_multiple_fields_all_persist_in_db(self, seeded_db):
        """When several fields are edited at once, all changes are stored."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
            valor=1000.0, data="2024-05-01",
        )

        RUNNER.invoke(
            app,
            [
                "edit", str(tx_id),
                "--valor", "1800.00",
                "--categoria", _RECEITA_CAT2,
                "--desc", "Projeto novo",
                "--data", "2024-05-20",
            ],
        )

        row = _fetch_transaction_row(db_path, user_id, tx_id)
        assert row["amount"] == 1800.00
        assert row["category_name"].lower() == _RECEITA_CAT2.lower()
        assert row["description"] == "Projeto novo"
        assert row["date"] == "2024-05-20"

    # ------------------------------------------------------------------
    # Error cases
    # ------------------------------------------------------------------

    def test_edit_no_fields_exits_1(self, seeded_db):
        """edit with no optional fields provided exits 1."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
            valor=500.0, data="2024-06-01",
        )

        result = RUNNER.invoke(app, ["edit", str(tx_id)])

        assert result.exit_code == 1

    def test_edit_no_fields_shows_error_message(self, seeded_db):
        """edit with no fields prints an informative error about required options."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
            valor=500.0, data="2024-06-01",
        )

        result = RUNNER.invoke(app, ["edit", str(tx_id)])

        assert result.exit_code == 1
        output_lower = result.output.lower()
        assert "campo" in output_lower or "editar" in output_lower or "--valor" in output_lower

    def test_edit_nonexistent_id_exits_1(self, seeded_db):
        """edit with an ID that does not exist exits 1."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["edit", "99999", "--valor", "100.00"])

        assert result.exit_code == 1

    def test_edit_nonexistent_id_shows_error(self, seeded_db):
        """edit with a missing ID prints a 'not found' message."""
        user_id, db_path = seeded_db

        result = RUNNER.invoke(app, ["edit", "99999", "--valor", "100.00"])

        assert result.exit_code == 1
        output_lower = result.output.lower()
        assert "não encontrada" in output_lower or "99999" in result.output

    def test_edit_invalid_date_exits_1(self, seeded_db):
        """edit --data with a non-ISO date string exits 1."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
            valor=100.0, data="2024-07-01",
        )

        result = RUNNER.invoke(app, ["edit", str(tx_id), "--data", "01/07/2024"])

        assert result.exit_code == 1

    def test_edit_invalid_date_shows_error(self, seeded_db):
        """edit with a bad date format prints an error mentioning the format."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
            valor=100.0, data="2024-07-01",
        )

        result = RUNNER.invoke(app, ["edit", str(tx_id), "--data", "01/07/2024"])

        assert result.exit_code == 1
        output_lower = result.output.lower()
        assert "data" in output_lower or "inválid" in output_lower

    def test_edit_negative_valor_exits_1(self, seeded_db):
        """edit --valor with a negative number exits 1."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
            valor=500.0, data="2024-08-01",
        )

        result = RUNNER.invoke(app, ["edit", str(tx_id), "--valor", "-100.00"])

        assert result.exit_code == 1

    def test_edit_negative_valor_shows_error(self, seeded_db):
        """edit --valor with a negative number prints an error about positive values."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
            valor=500.0, data="2024-08-01",
        )

        result = RUNNER.invoke(app, ["edit", str(tx_id), "--valor", "-100.00"])

        assert result.exit_code == 1
        output_lower = result.output.lower()
        assert "positivo" in output_lower or "valor" in output_lower

    def test_edit_zero_valor_exits_1(self, seeded_db):
        """edit --valor 0 exits 1 because zero is not a positive amount."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
            valor=500.0, data="2024-08-10",
        )

        result = RUNNER.invoke(app, ["edit", str(tx_id), "--valor", "0"])

        assert result.exit_code == 1

    def test_edit_unknown_categoria_exits_1(self, seeded_db):
        """edit --categoria with an unknown name exits 1."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
            valor=400.0, data="2024-09-01",
        )

        result = RUNNER.invoke(app, ["edit", str(tx_id), "--categoria", "CategoriaFantasma"])

        assert result.exit_code == 1

    def test_edit_unknown_categoria_shows_error(self, seeded_db):
        """edit with an unknown category name prints a 'not found' error."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
            valor=400.0, data="2024-09-01",
        )

        result = RUNNER.invoke(app, ["edit", str(tx_id), "--categoria", "CategoriaFantasma"])

        assert result.exit_code == 1
        output_lower = result.output.lower()
        assert "não encontrada" in output_lower or "categoria" in output_lower

    def test_edit_categoria_type_mismatch_exits_1(self, seeded_db):
        """edit --categoria with a category whose type differs from the transaction exits 1."""
        user_id, db_path = seeded_db
        # Transaction is a receita; _DESPESA_CAT is despesa — incompatible
        tx_id = _insert_transaction(
            db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
            valor=600.0, data="2024-10-01",
        )

        result = RUNNER.invoke(app, ["edit", str(tx_id), "--categoria", _DESPESA_CAT])

        assert result.exit_code == 1

    def test_edit_categoria_type_mismatch_shows_error(self, seeded_db):
        """Type-mismatched category edit prints an informative incompatibility error."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="receita", categoria=_RECEITA_CAT,
            valor=600.0, data="2024-10-01",
        )

        result = RUNNER.invoke(app, ["edit", str(tx_id), "--categoria", _DESPESA_CAT])

        assert result.exit_code == 1
        output_lower = result.output.lower()
        assert "incompatível" in output_lower or "tipo" in output_lower

    def test_edit_does_not_change_unrelated_fields(self, seeded_db):
        """Editing only --valor leaves date, category, and description unchanged."""
        user_id, db_path = seeded_db
        tx_id = _insert_transaction(
            db_path, user_id, tipo="despesa", categoria=_DESPESA_CAT,
            valor=300.0, data="2024-11-05", descricao="Original",
        )

        RUNNER.invoke(app, ["edit", str(tx_id), "--valor", "450.00"])

        row = _fetch_transaction_row(db_path, user_id, tx_id)
        assert row["amount"] == 450.00
        # Other fields must remain intact
        assert row["date"] == "2024-11-05"
        assert row["description"] == "Original"
        assert row["category_name"].lower() == _DESPESA_CAT.lower()
