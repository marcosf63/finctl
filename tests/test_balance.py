"""Tests for the finctl balance command."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from typer.testing import CliRunner

import finctl.auth
import finctl.commands.balance
import finctl.database
from finctl.database import init_db, seed_default_categories
from finctl.main import app

RUNNER = CliRunner()

_RECEITA_CAT = "Salário"
_DESPESA_CAT = "Alimentação"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_dir = tmp_path / ".finctl"
    db_dir.mkdir()
    db_path = db_dir / "data.db"

    monkeypatch.setattr(finctl.database, "FINCTL_DIR", db_dir)
    monkeypatch.setattr(finctl.database, "DB_PATH", db_path)
    monkeypatch.setattr(finctl.auth, "SESSION_FILE", db_dir / "session.json")

    init_db()
    return db_path


@pytest.fixture()
def seeded_db(isolated_db: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = isolated_db
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cur = conn.execute(
        "INSERT INTO users (username, password_hash) VALUES (?, ?)",
        ("testuser", "hash"),
    )
    user_id = cur.lastrowid
    conn.commit()
    conn.close()

    seed_default_categories(user_id)

    session = MagicMock()
    session.user_id = user_id
    monkeypatch.setattr(finctl.commands.balance, "require_session", lambda: session)

    return user_id, db_path


def _insert_transaction(
    db_path: Path,
    user_id: int,
    tipo: str,
    categoria: str,
    valor: float,
    data: str,
) -> None:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cat = conn.execute(
        "SELECT id FROM categories WHERE user_id = ? AND LOWER(name) = LOWER(?)",
        (user_id, categoria),
    ).fetchone()
    conn.execute(
        "INSERT INTO transactions (user_id, type, amount, category_id, description, date) "
        "VALUES (?, ?, ?, ?, NULL, ?)",
        (user_id, tipo, valor, cat["id"], data),
    )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestBalance:

    def test_balance_all_time_exits_0(self, seeded_db):
        result = RUNNER.invoke(app, ["balance"])
        assert result.exit_code == 0

    def test_balance_shows_receitas(self, seeded_db):
        user_id, db_path = seeded_db
        _insert_transaction(db_path, user_id, "receita", _RECEITA_CAT, 3000.0, "2026-01-10")
        result = RUNNER.invoke(app, ["balance"])
        assert "3.000,00" in result.output

    def test_balance_shows_despesas(self, seeded_db):
        user_id, db_path = seeded_db
        _insert_transaction(db_path, user_id, "despesa", _DESPESA_CAT, 500.0, "2026-01-15")
        result = RUNNER.invoke(app, ["balance"])
        assert "500,00" in result.output

    def test_balance_shows_saldo(self, seeded_db):
        user_id, db_path = seeded_db
        _insert_transaction(db_path, user_id, "receita", _RECEITA_CAT, 3000.0, "2026-01-10")
        _insert_transaction(db_path, user_id, "despesa", _DESPESA_CAT, 500.0, "2026-01-15")
        result = RUNNER.invoke(app, ["balance"])
        assert "2.500,00" in result.output

    def test_balance_no_transactions_shows_zeros(self, seeded_db):
        result = RUNNER.invoke(app, ["balance"])
        assert result.exit_code == 0
        assert "0,00" in result.output

    def test_balance_shows_todos_os_tempos_label(self, seeded_db):
        result = RUNNER.invoke(app, ["balance"])
        assert "todos os tempos" in result.output.lower()

    def test_balance_with_ano_filter(self, seeded_db):
        user_id, db_path = seeded_db
        _insert_transaction(db_path, user_id, "receita", _RECEITA_CAT, 1000.0, "2025-06-01")
        _insert_transaction(db_path, user_id, "receita", _RECEITA_CAT, 2000.0, "2026-06-01")
        result = RUNNER.invoke(app, ["balance", "--ano", "2026"])
        assert "2.000,00" in result.output
        assert "1.000,00" not in result.output

    def test_balance_ano_shows_year_label(self, seeded_db):
        result = RUNNER.invoke(app, ["balance", "--ano", "2026"])
        assert "2026" in result.output

    def test_balance_positive_saldo(self, seeded_db):
        user_id, db_path = seeded_db
        _insert_transaction(db_path, user_id, "receita", _RECEITA_CAT, 5000.0, "2026-01-01")
        _insert_transaction(db_path, user_id, "despesa", _DESPESA_CAT, 1000.0, "2026-01-02")
        result = RUNNER.invoke(app, ["balance"])
        assert result.exit_code == 0
        assert "4.000,00" in result.output

    def test_balance_negative_saldo(self, seeded_db):
        user_id, db_path = seeded_db
        _insert_transaction(db_path, user_id, "despesa", _DESPESA_CAT, 2000.0, "2026-01-01")
        result = RUNNER.invoke(app, ["balance"])
        assert result.exit_code == 0
        assert "2.000,00" in result.output

    def test_balance_detalhe_without_ano_exits_1(self, seeded_db):
        result = RUNNER.invoke(app, ["balance", "--detalhe"])
        assert result.exit_code == 1

    def test_balance_detalhe_without_ano_shows_error(self, seeded_db):
        result = RUNNER.invoke(app, ["balance", "--detalhe"])
        assert "--detalhe" in result.output or "ano" in result.output.lower()

    def test_balance_detalhe_with_ano_exits_0(self, seeded_db):
        user_id, db_path = seeded_db
        _insert_transaction(db_path, user_id, "receita", _RECEITA_CAT, 1000.0, "2026-03-01")
        result = RUNNER.invoke(app, ["balance", "--ano", "2026", "--detalhe"])
        assert result.exit_code == 0

    def test_balance_detalhe_shows_month_breakdown(self, seeded_db):
        user_id, db_path = seeded_db
        _insert_transaction(db_path, user_id, "receita", _RECEITA_CAT, 1000.0, "2026-03-01")
        _insert_transaction(db_path, user_id, "despesa", _DESPESA_CAT, 400.0, "2026-05-01")
        result = RUNNER.invoke(app, ["balance", "--ano", "2026", "--detalhe"])
        assert "Mar" in result.output
        assert "Mai" in result.output

    def test_balance_detalhe_shows_month_receitas(self, seeded_db):
        user_id, db_path = seeded_db
        _insert_transaction(db_path, user_id, "receita", _RECEITA_CAT, 1500.0, "2026-07-10")
        result = RUNNER.invoke(app, ["balance", "--ano", "2026", "--detalhe"])
        assert "1.500,00" in result.output

    def test_balance_detalhe_shows_month_despesas(self, seeded_db):
        user_id, db_path = seeded_db
        _insert_transaction(db_path, user_id, "despesa", _DESPESA_CAT, 300.0, "2026-07-15")
        result = RUNNER.invoke(app, ["balance", "--ano", "2026", "--detalhe"])
        assert "300,00" in result.output

    def test_balance_detalhe_no_transactions_shows_message(self, seeded_db):
        result = RUNNER.invoke(app, ["balance", "--ano", "2000", "--detalhe"])
        assert result.exit_code == 0
        assert "transaç" in result.output.lower() or "período" in result.output.lower()

    def test_balance_accumulates_across_years(self, seeded_db):
        user_id, db_path = seeded_db
        _insert_transaction(db_path, user_id, "receita", _RECEITA_CAT, 1000.0, "2024-01-01")
        _insert_transaction(db_path, user_id, "receita", _RECEITA_CAT, 2000.0, "2025-01-01")
        _insert_transaction(db_path, user_id, "receita", _RECEITA_CAT, 3000.0, "2026-01-01")
        result = RUNNER.invoke(app, ["balance"])
        assert "6.000,00" in result.output

    def test_balance_ano_excludes_other_years(self, seeded_db):
        user_id, db_path = seeded_db
        _insert_transaction(db_path, user_id, "receita", _RECEITA_CAT, 9999.0, "2024-01-01")
        _insert_transaction(db_path, user_id, "receita", _RECEITA_CAT, 1234.0, "2026-06-01")
        result = RUNNER.invoke(app, ["balance", "--ano", "2026"])
        assert "1.234,00" in result.output
        assert "9.999,00" not in result.output

    def test_balance_shorthand_ano(self, seeded_db):
        user_id, db_path = seeded_db
        _insert_transaction(db_path, user_id, "receita", _RECEITA_CAT, 777.0, "2026-02-01")
        result = RUNNER.invoke(app, ["balance", "-a", "2026"])
        assert result.exit_code == 0
        assert "777,00" in result.output

    def test_balance_shorthand_detalhe(self, seeded_db):
        user_id, db_path = seeded_db
        _insert_transaction(db_path, user_id, "receita", _RECEITA_CAT, 500.0, "2026-04-01")
        result = RUNNER.invoke(app, ["balance", "-a", "2026", "-d"])
        assert result.exit_code == 0
        assert "Abr" in result.output
