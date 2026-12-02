"""
Tests for the `finctl export` and `finctl import` CLI commands.

Strategy
--------
- Every test runs against an isolated SQLite database in a pytest tmp_path
  directory, so the user's real ~/.finctl/ is never touched.
- `finctl.database.FINCTL_DIR` and `finctl.database.DB_PATH` are monkey-patched
  before each test via the `isolated_db` fixture.
- `finctl.auth.require_session` is patched to return a fake Session, so no
  actual login is needed.
- The `seeded_db` fixture builds on `isolated_db`: it initialises the schema,
  creates a test user, and seeds the default categories.
- All fixtures use `monkeypatch` and are therefore automatically reverted after
  each test, ensuring full isolation.
"""

from __future__ import annotations

import csv
import io
import sqlite3
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from finctl.main import app
from finctl.models import Session

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

RUNNER = CliRunner()

# Categories that belong to the DEFAULT_CATEGORIES list in database.py
_RECEITA_CATEGORY = "Salário"
_DESPESA_CATEGORY = "Alimentação"


def _make_csv_content(*rows: dict) -> str:
    """Build a CSV string from a list of dicts. Keys become the header row."""
    if not rows:
        return ""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def _valid_receita_row(**overrides) -> dict:
    base = {
        "data": "2024-03-15",
        "tipo": "receita",
        "categoria": _RECEITA_CATEGORY,
        "valor": "1500.00",
        "descricao": "Salário março",
    }
    base.update(overrides)
    return base


def _valid_despesa_row(**overrides) -> dict:
    base = {
        "data": "2024-03-20",
        "tipo": "despesa",
        "categoria": _DESPESA_CATEGORY,
        "valor": "250.00",
        "descricao": "Supermercado",
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """
    Redirect all database I/O to a temp directory.

    Patches both module-level names used by finctl.database (FINCTL_DIR and
    DB_PATH) so that every helper function that calls `ensure_dirs()` or
    `get_connection()` uses the temp path.
    """
    db_dir = tmp_path / "finctl"
    db_path = db_dir / "data.db"

    import finctl.database as db_module
    import finctl.auth as auth_module

    monkeypatch.setattr(db_module, "FINCTL_DIR", db_dir)
    monkeypatch.setattr(db_module, "DB_PATH", db_path)
    # auth.py also imports FINCTL_DIR directly at module level for SESSION_FILE
    monkeypatch.setattr(auth_module, "SESSION_FILE", db_dir / "session.json")

    return db_dir, db_path


@pytest.fixture()
def seeded_db(isolated_db, monkeypatch: pytest.MonkeyPatch):
    """
    Build on isolated_db:
    1. Initialise the SQLite schema.
    2. Create a test user.
    3. Seed default categories for that user.
    4. Patch `finctl.auth.require_session` so commands run as that user.

    Yields the user_id so individual tests can insert additional data.
    """
    db_dir, db_path = isolated_db

    import finctl.database as db_module

    db_module.init_db()

    # Create the test user directly (no password hashing needed for tests)
    user_id = db_module.create_user("testuser", "hashed_pw_placeholder")
    db_module.seed_default_categories(user_id)

    fake_session = Session(user_id=user_id, username="testuser")

    # Patch require_session in every module that imports it
    monkeypatch.setattr("finctl.commands.export.require_session", lambda: fake_session)
    monkeypatch.setattr("finctl.commands.import_cmd.require_session", lambda: fake_session)

    yield user_id, db_path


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


def _insert_transaction(
    db_path: Path,
    user_id: int,
    *,
    tipo: str,
    categoria: str,
    valor: float,
    data: str,
    descricao: str = "",
) -> None:
    """Helper: insert a transaction directly into the temp DB."""
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        cat_row = conn.execute(
            "SELECT id FROM categories WHERE user_id = ? AND LOWER(name) = LOWER(?)",
            (user_id, categoria),
        ).fetchone()
        assert cat_row is not None, f"Category '{categoria}' not found in seeded DB"
        conn.execute(
            "INSERT INTO transactions (user_id, type, amount, category_id, description, date)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, tipo, valor, cat_row[0], descricao or None, data),
        )
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Export tests
# ---------------------------------------------------------------------------


class TestExport:
    """Tests for `finctl export`."""

    def test_export_all_to_stdout(self, seeded_db):
        """Export all transactions to stdout and verify CSV content."""
        user_id, db_path = seeded_db

        _insert_transaction(
            db_path, user_id,
            tipo="receita", categoria=_RECEITA_CATEGORY,
            valor=1000.0, data="2024-01-10", descricao="Jan salary",
        )
        _insert_transaction(
            db_path, user_id,
            tipo="despesa", categoria=_DESPESA_CATEGORY,
            valor=200.0, data="2024-01-15", descricao="Groceries",
        )

        result = RUNNER.invoke(app, ["export"])

        assert result.exit_code == 0
        output = result.output
        # Header row must be present
        assert "id,data,tipo,categoria,valor,descricao" in output
        # Both rows present
        assert "receita" in output
        assert "despesa" in output
        assert "1000.00" in output
        assert "200.00" in output

    def test_export_to_file(self, seeded_db, tmp_path: Path):
        """Export to --saida creates the file with correct CSV content."""
        user_id, db_path = seeded_db

        _insert_transaction(
            db_path, user_id,
            tipo="receita", categoria=_RECEITA_CATEGORY,
            valor=500.0, data="2024-05-01", descricao="Freelance",
        )

        out_file = tmp_path / "export_out.csv"
        result = RUNNER.invoke(app, ["export", "--saida", str(out_file)])

        assert result.exit_code == 0
        assert out_file.exists(), "Output file was not created"

        content = out_file.read_text(encoding="utf-8")
        assert "id,data,tipo,categoria,valor,descricao" in content
        assert "500.00" in content
        assert "receita" in content

    def test_export_to_file_success_message(self, seeded_db, tmp_path: Path):
        """A success message is printed when exporting to a file."""
        user_id, db_path = seeded_db

        _insert_transaction(
            db_path, user_id,
            tipo="receita", categoria=_RECEITA_CATEGORY,
            valor=100.0, data="2024-05-01",
        )

        out_file = tmp_path / "out.csv"
        result = RUNNER.invoke(app, ["export", "--saida", str(out_file)])

        assert result.exit_code == 0
        # Rich strips markup; look for the file path mention
        assert str(out_file) in result.output

    def test_export_filter_mes(self, seeded_db):
        """--mes filter returns only transactions from that month."""
        user_id, db_path = seeded_db

        _insert_transaction(
            db_path, user_id,
            tipo="receita", categoria=_RECEITA_CATEGORY,
            valor=1000.0, data="2024-03-05",
        )
        _insert_transaction(
            db_path, user_id,
            tipo="despesa", categoria=_DESPESA_CATEGORY,
            valor=50.0, data="2024-04-10",
        )

        result = RUNNER.invoke(app, ["export", "--mes", "3"])

        assert result.exit_code == 0
        output = result.output
        assert "2024-03-05" in output
        assert "2024-04-10" not in output

    def test_export_filter_ano(self, seeded_db):
        """--ano filter returns only transactions from that year."""
        user_id, db_path = seeded_db

        _insert_transaction(
            db_path, user_id,
            tipo="receita", categoria=_RECEITA_CATEGORY,
            valor=800.0, data="2023-11-01",
        )
        _insert_transaction(
            db_path, user_id,
            tipo="despesa", categoria=_DESPESA_CATEGORY,
            valor=120.0, data="2024-11-01",
        )

        result = RUNNER.invoke(app, ["export", "--ano", "2024"])

        assert result.exit_code == 0
        output = result.output
        assert "2024-11-01" in output
        assert "2023-11-01" not in output

    def test_export_filter_mes_and_ano(self, seeded_db):
        """Combining --mes and --ano narrows results to exactly that month/year."""
        user_id, db_path = seeded_db

        _insert_transaction(
            db_path, user_id,
            tipo="receita", categoria=_RECEITA_CATEGORY,
            valor=900.0, data="2024-06-15",
        )
        _insert_transaction(
            db_path, user_id,
            tipo="despesa", categoria=_DESPESA_CATEGORY,
            valor=60.0, data="2024-07-20",
        )
        _insert_transaction(
            db_path, user_id,
            tipo="despesa", categoria=_DESPESA_CATEGORY,
            valor=70.0, data="2023-06-10",
        )

        result = RUNNER.invoke(app, ["export", "--mes", "6", "--ano", "2024"])

        assert result.exit_code == 0
        output = result.output
        assert "2024-06-15" in output
        assert "2024-07-20" not in output
        assert "2023-06-10" not in output

    def test_export_filter_tipo_receita(self, seeded_db):
        """--tipo receita returns only income rows."""
        user_id, db_path = seeded_db

        _insert_transaction(
            db_path, user_id,
            tipo="receita", categoria=_RECEITA_CATEGORY,
            valor=2000.0, data="2024-02-01",
        )
        _insert_transaction(
            db_path, user_id,
            tipo="despesa", categoria=_DESPESA_CATEGORY,
            valor=400.0, data="2024-02-05",
        )

        result = RUNNER.invoke(app, ["export", "--tipo", "receita"])

        assert result.exit_code == 0
        output = result.output
        assert "receita" in output
        assert "2000.00" in output
        # Despesa row's value must not appear
        assert "400.00" not in output

    def test_export_filter_tipo_despesa(self, seeded_db):
        """--tipo despesa returns only expense rows."""
        user_id, db_path = seeded_db

        _insert_transaction(
            db_path, user_id,
            tipo="receita", categoria=_RECEITA_CATEGORY,
            valor=2000.0, data="2024-02-01",
        )
        _insert_transaction(
            db_path, user_id,
            tipo="despesa", categoria=_DESPESA_CATEGORY,
            valor=400.0, data="2024-02-05",
        )

        result = RUNNER.invoke(app, ["export", "--tipo", "despesa"])

        assert result.exit_code == 0
        output = result.output
        assert "400.00" in output
        assert "2000.00" not in output

    def test_export_filter_categoria(self, seeded_db):
        """--categoria filters by category name (case-insensitive)."""
        user_id, db_path = seeded_db

        _insert_transaction(
            db_path, user_id,
            tipo="receita", categoria=_RECEITA_CATEGORY,
            valor=1200.0, data="2024-01-05",
        )
        _insert_transaction(
            db_path, user_id,
            tipo="despesa", categoria=_DESPESA_CATEGORY,
            valor=300.0, data="2024-01-10",
        )

        result = RUNNER.invoke(app, ["export", "--categoria", _RECEITA_CATEGORY])

        assert result.exit_code == 0
        output = result.output
        assert "1200.00" in output
        assert "300.00" not in output

    def test_export_no_matching_transactions_exits_0(self, seeded_db):
        """When no rows match the filters, exit 0 with a yellow warning."""
        user_id, db_path = seeded_db
        # DB is empty — no transactions at all

        result = RUNNER.invoke(app, ["export", "--mes", "12"])

        assert result.exit_code == 0
        # Rich may strip markup; check for key words regardless
        assert "Nenhuma" in result.output or "nenhuma" in result.output.lower()

    def test_export_invalid_tipo_exits_1(self, seeded_db):
        """Passing an invalid --tipo value exits with code 1."""
        result = RUNNER.invoke(app, ["export", "--tipo", "invalido"])

        assert result.exit_code == 1
        assert "inválido" in result.output.lower() or "Tipo" in result.output

    def test_export_csv_columns(self, seeded_db):
        """CSV stdout output has exactly the expected column names."""
        user_id, db_path = seeded_db

        _insert_transaction(
            db_path, user_id,
            tipo="receita", categoria=_RECEITA_CATEGORY,
            valor=100.0, data="2024-09-09",
        )

        result = RUNNER.invoke(app, ["export"])

        assert result.exit_code == 0
        # Parse the first line of CSV output from stdout
        lines = [l for l in result.output.splitlines() if "," in l]
        assert lines, "No CSV lines found in output"
        header = lines[0]
        for col in ("id", "data", "tipo", "categoria", "valor", "descricao"):
            assert col in header

    def test_export_valor_format(self, seeded_db):
        """Exported valor is formatted with two decimal places."""
        user_id, db_path = seeded_db

        _insert_transaction(
            db_path, user_id,
            tipo="despesa", categoria=_DESPESA_CATEGORY,
            valor=99.9, data="2024-04-04",
        )

        result = RUNNER.invoke(app, ["export"])

        assert result.exit_code == 0
        assert "99.90" in result.output


# ---------------------------------------------------------------------------
# Import tests
# ---------------------------------------------------------------------------


class TestImport:
    """Tests for `finctl import`."""

    def test_import_valid_csv(self, seeded_db, tmp_path: Path):
        """A valid CSV file inserts all rows and exits 0."""
        user_id, db_path = seeded_db

        content = _make_csv_content(
            _valid_receita_row(),
            _valid_despesa_row(),
        )
        csv_file = tmp_path / "valid.csv"
        csv_file.write_text(content, encoding="utf-8")

        result = RUNNER.invoke(app, ["import", str(csv_file)])

        assert result.exit_code == 0
        assert _count_transactions(db_path, user_id) == 2

    def test_import_dry_run_does_not_write(self, seeded_db, tmp_path: Path):
        """--dry-run validates without writing anything to the DB."""
        user_id, db_path = seeded_db

        content = _make_csv_content(_valid_receita_row(), _valid_despesa_row())
        csv_file = tmp_path / "dry.csv"
        csv_file.write_text(content, encoding="utf-8")

        result = RUNNER.invoke(app, ["import", "--dry-run", str(csv_file)])

        assert result.exit_code == 0
        assert _count_transactions(db_path, user_id) == 0
        # Output should mention dry-run
        assert "dry-run" in result.output.lower() or "Dry-run" in result.output

    def test_import_missing_required_columns_exits_1(self, seeded_db, tmp_path: Path):
        """CSV missing required columns (tipo, categoria) exits 1 immediately."""
        user_id, db_path = seeded_db

        # CSV with only 'data' and 'valor' — missing 'tipo' and 'categoria'
        content = "data,valor\n2024-01-01,100.00\n"
        csv_file = tmp_path / "missing_cols.csv"
        csv_file.write_text(content, encoding="utf-8")

        result = RUNNER.invoke(app, ["import", str(csv_file)])

        assert result.exit_code == 1
        assert _count_transactions(db_path, user_id) == 0
        assert "ausentes" in result.output or "obrigatórias" in result.output

    def test_import_invalid_date_format_skips_row(self, seeded_db, tmp_path: Path):
        """A row with an invalid date is skipped; exit code is 1."""
        user_id, db_path = seeded_db

        content = _make_csv_content(
            _valid_receita_row(data="15/03/2024"),  # wrong format
        )
        csv_file = tmp_path / "bad_date.csv"
        csv_file.write_text(content, encoding="utf-8")

        result = RUNNER.invoke(app, ["import", str(csv_file)])

        assert result.exit_code == 1
        assert _count_transactions(db_path, user_id) == 0

    def test_import_unknown_category_skips_row(self, seeded_db, tmp_path: Path):
        """A row referencing a non-existent category is skipped; exit code is 1."""
        user_id, db_path = seeded_db

        content = _make_csv_content(
            _valid_receita_row(categoria="CategoriaQueNaoExiste"),
        )
        csv_file = tmp_path / "bad_cat.csv"
        csv_file.write_text(content, encoding="utf-8")

        result = RUNNER.invoke(app, ["import", str(csv_file)])

        assert result.exit_code == 1
        assert _count_transactions(db_path, user_id) == 0
        assert "categoria" in result.output.lower()

    def test_import_category_type_mismatch_skips_row(self, seeded_db, tmp_path: Path):
        """
        A row where the category's type differs from the row's tipo is skipped.

        _RECEITA_CATEGORY is a 'receita' category; using it with tipo='despesa'
        must be rejected.
        """
        user_id, db_path = seeded_db

        content = _make_csv_content(
            # _RECEITA_CATEGORY belongs to 'receita', but row says 'despesa'
            _valid_despesa_row(categoria=_RECEITA_CATEGORY),
        )
        csv_file = tmp_path / "mismatch.csv"
        csv_file.write_text(content, encoding="utf-8")

        result = RUNNER.invoke(app, ["import", str(csv_file)])

        assert result.exit_code == 1
        assert _count_transactions(db_path, user_id) == 0

    def test_import_negative_valor_skips_row(self, seeded_db, tmp_path: Path):
        """A row with a negative valor is skipped; exit code is 1."""
        user_id, db_path = seeded_db

        content = _make_csv_content(
            _valid_receita_row(valor="-100.00"),
        )
        csv_file = tmp_path / "negative.csv"
        csv_file.write_text(content, encoding="utf-8")

        result = RUNNER.invoke(app, ["import", str(csv_file)])

        assert result.exit_code == 1
        assert _count_transactions(db_path, user_id) == 0

    def test_import_zero_valor_skips_row(self, seeded_db, tmp_path: Path):
        """A row with valor == 0 is skipped (must be positive)."""
        user_id, db_path = seeded_db

        content = _make_csv_content(
            _valid_receita_row(valor="0"),
        )
        csv_file = tmp_path / "zero.csv"
        csv_file.write_text(content, encoding="utf-8")

        result = RUNNER.invoke(app, ["import", str(csv_file)])

        assert result.exit_code == 1
        assert _count_transactions(db_path, user_id) == 0

    def test_import_non_numeric_valor_skips_row(self, seeded_db, tmp_path: Path):
        """A row with a non-numeric valor is skipped; exit code is 1."""
        user_id, db_path = seeded_db

        content = _make_csv_content(
            _valid_despesa_row(valor="abc"),
        )
        csv_file = tmp_path / "bad_valor.csv"
        csv_file.write_text(content, encoding="utf-8")

        result = RUNNER.invoke(app, ["import", str(csv_file)])

        assert result.exit_code == 1
        assert _count_transactions(db_path, user_id) == 0

    def test_import_nonexistent_file_exits_1(self, seeded_db, tmp_path: Path):
        """Trying to import a file that does not exist exits with code 1."""
        result = RUNNER.invoke(app, ["import", str(tmp_path / "ghost.csv")])

        assert result.exit_code == 1
        assert "não encontrado" in result.output or "not found" in result.output.lower()

    def test_import_mixed_valid_and_invalid_rows(self, seeded_db, tmp_path: Path):
        """
        Only valid rows are inserted when a CSV contains a mix.

        The command exits 1 (because of the skipped row) but the two valid
        rows must be in the database.
        """
        user_id, db_path = seeded_db

        content = _make_csv_content(
            _valid_receita_row(data="2024-05-01", valor="100.00"),
            _valid_despesa_row(data="2024-05-02", valor="50.00"),
            _valid_receita_row(data="31-12-2024", valor="200.00"),  # bad date
        )
        csv_file = tmp_path / "mixed.csv"
        csv_file.write_text(content, encoding="utf-8")

        result = RUNNER.invoke(app, ["import", str(csv_file)])

        assert result.exit_code == 1
        assert _count_transactions(db_path, user_id) == 2

    def test_import_mixed_dry_run_no_writes(self, seeded_db, tmp_path: Path):
        """Even with valid rows, --dry-run never writes to the DB."""
        user_id, db_path = seeded_db

        content = _make_csv_content(
            _valid_receita_row(),
            _valid_despesa_row(),
            _valid_receita_row(data="bad-date"),  # one invalid row
        )
        csv_file = tmp_path / "mixed_dry.csv"
        csv_file.write_text(content, encoding="utf-8")

        result = RUNNER.invoke(app, ["import", "--dry-run", str(csv_file)])

        # Exit 1 because of the bad row, but zero writes
        assert result.exit_code == 1
        assert _count_transactions(db_path, user_id) == 0

    # -----------------------------------------------------------------------
    # Round-trip test
    # -----------------------------------------------------------------------

    def test_roundtrip_export_then_import(self, seeded_db, tmp_path: Path):
        """
        Round-trip: export transactions to CSV, then import the same file back
        and verify the DB ends up with the original rows duplicated (since
        import always inserts new rows with new IDs).

        The 'id' column in the exported CSV is ignored by import, so this
        exercises the full export→import pipeline without conflicts.
        """
        user_id, db_path = seeded_db

        # Seed three transactions
        _insert_transaction(
            db_path, user_id,
            tipo="receita", categoria=_RECEITA_CATEGORY,
            valor=1500.0, data="2024-06-01", descricao="Salário",
        )
        _insert_transaction(
            db_path, user_id,
            tipo="despesa", categoria=_DESPESA_CATEGORY,
            valor=300.0, data="2024-06-10", descricao="Feira",
        )
        _insert_transaction(
            db_path, user_id,
            tipo="despesa", categoria="Transporte",
            valor=120.0, data="2024-06-15", descricao="Uber",
        )

        # --- Export ---
        export_file = tmp_path / "export.csv"
        export_result = RUNNER.invoke(app, ["export", "--saida", str(export_file)])
        assert export_result.exit_code == 0
        assert export_file.exists()

        initial_count = _count_transactions(db_path, user_id)
        assert initial_count == 3

        # --- Import the exported file ---
        import_result = RUNNER.invoke(app, ["import", str(export_file)])
        assert import_result.exit_code == 0

        final_count = _count_transactions(db_path, user_id)
        # Each of the 3 original rows is imported again → 3 + 3 = 6
        assert final_count == 6

    # -----------------------------------------------------------------------
    # Edge cases
    # -----------------------------------------------------------------------

    def test_import_csv_with_id_column_is_ignored(self, seeded_db, tmp_path: Path):
        """
        The 'id' column present in exported CSVs must be silently ignored
        (the import code does not use it).
        """
        user_id, db_path = seeded_db

        content = _make_csv_content(
            {
                "id": "999",
                "data": "2024-07-01",
                "tipo": "receita",
                "categoria": _RECEITA_CATEGORY,
                "valor": "500.00",
                "descricao": "Test",
            }
        )
        csv_file = tmp_path / "with_id.csv"
        csv_file.write_text(content, encoding="utf-8")

        result = RUNNER.invoke(app, ["import", str(csv_file)])

        assert result.exit_code == 0
        assert _count_transactions(db_path, user_id) == 1

    def test_import_whitespace_in_values(self, seeded_db, tmp_path: Path):
        """Leading/trailing whitespace in CSV cells is stripped before validation."""
        user_id, db_path = seeded_db

        content = (
            "data,tipo,categoria,valor,descricao\n"
            f" 2024-08-01 , receita , {_RECEITA_CATEGORY} , 100.00 , test \n"
        )
        csv_file = tmp_path / "whitespace.csv"
        csv_file.write_text(content, encoding="utf-8")

        result = RUNNER.invoke(app, ["import", str(csv_file)])

        assert result.exit_code == 0
        assert _count_transactions(db_path, user_id) == 1

    def test_import_invalid_tipo_skips_row(self, seeded_db, tmp_path: Path):
        """A row with an unrecognised tipo value is skipped; exit code is 1."""
        user_id, db_path = seeded_db

        content = _make_csv_content(
            _valid_receita_row(tipo="ganho"),  # not 'receita' or 'despesa'
        )
        csv_file = tmp_path / "bad_tipo.csv"
        csv_file.write_text(content, encoding="utf-8")

        result = RUNNER.invoke(app, ["import", str(csv_file)])

        assert result.exit_code == 1
        assert _count_transactions(db_path, user_id) == 0

    def test_import_multiple_valid_rows_count(self, seeded_db, tmp_path: Path):
        """Five valid rows are all inserted into the database."""
        user_id, db_path = seeded_db

        rows = [
            _valid_receita_row(data=f"2024-0{i+1}-01", valor=f"{(i+1)*100:.2f}")
            for i in range(5)
        ]
        content = _make_csv_content(*rows)
        csv_file = tmp_path / "five_rows.csv"
        csv_file.write_text(content, encoding="utf-8")

        result = RUNNER.invoke(app, ["import", str(csv_file)])

        assert result.exit_code == 0
        assert _count_transactions(db_path, user_id) == 5

    def test_import_single_valid_row(self, seeded_db, tmp_path: Path):
        """Importing a CSV with a single valid row works correctly."""
        user_id, db_path = seeded_db

        content = _make_csv_content(_valid_despesa_row())
        csv_file = tmp_path / "one_row.csv"
        csv_file.write_text(content, encoding="utf-8")

        result = RUNNER.invoke(app, ["import", str(csv_file)])

        assert result.exit_code == 0
        assert _count_transactions(db_path, user_id) == 1
