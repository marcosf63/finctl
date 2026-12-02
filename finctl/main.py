"""
finctl — CLI para controle de finanças pessoais.

Setup (using uv):
    uv venv
    source .venv/bin/activate   # Linux/macOS
    .venv\\Scripts\\activate      # Windows
    uv pip install -e .
    finctl --help
"""

from __future__ import annotations

import typer
from rich.console import Console

from finctl import __version__
from finctl.commands import auth_cmd, balance, category, export, import_cmd, report, transaction
from finctl.database import init_db

app = typer.Typer(
    name="finctl",
    help=(
        "💰 [bold cyan]finctl[/bold cyan] — Controle de finanças pessoais no terminal.\n\n"
        "Gerencie receitas, despesas, categorias e visualize relatórios detalhados."
    ),
    no_args_is_help=True,
    rich_markup_mode="rich",
    pretty_exceptions_show_locals=False,
)

console = Console()


# ---------------------------------------------------------------------------
# Initialise DB on every invocation (cheap no-op if tables already exist)
# ---------------------------------------------------------------------------


@app.callback(invoke_without_command=True)
def _startup(
    ctx: typer.Context,
    version: bool = typer.Option(
        False,
        "--version",
        "-V",
        help="Exibir versão do finctl e sair.",
        is_eager=True,
    ),
) -> None:
    """Inicializar banco de dados e processar flags globais."""
    if version:
        console.print(f"finctl versão [bold cyan]{__version__}[/bold cyan]")
        raise typer.Exit(0)

    # Ensure the DB and directory always exist
    init_db()


# ---------------------------------------------------------------------------
# Top-level auth commands (register, login, logout live at root level)
# ---------------------------------------------------------------------------

app.add_typer(
    auth_cmd.app,
    name="auth",
    help="Autenticação (registro, login, logout).",
    # Also expose register/login/logout at the top level for convenience
)

# Convenience aliases at top level
app.command("register", help="Registrar um novo usuário.")(
    auth_cmd.cmd_register
)
app.command("login", help="Autenticar-se com usuário e senha.")(
    auth_cmd.cmd_login
)
app.command("logout", help="Encerrar a sessão atual.")(
    auth_cmd.cmd_logout
)

# ---------------------------------------------------------------------------
# Category commands: finctl category add / finctl category list
# ---------------------------------------------------------------------------

app.add_typer(
    category.app,
    name="category",
    help="Gerenciar categorias de transações.",
)

# ---------------------------------------------------------------------------
# Transaction commands: finctl add receita/despesa, finctl list, finctl delete
# ---------------------------------------------------------------------------

app.add_typer(
    transaction.app,
    name="transaction",
    help="Gerenciar transações (alias: use finctl add / finctl list / finctl delete).",
)

# Expose add/list/delete at the top level
app.add_typer(
    transaction.add_app,
    name="add",
    help="Adicionar uma nova receita ou despesa.",
)

app.command("list", help="Listar transações com filtros opcionais.")(
    transaction.cmd_list
)
app.command("delete", help="Remover uma transação pelo ID.")(
    transaction.cmd_delete
)

app.command("edit", help="✏️  Editar uma transação existente.")(
    transaction.cmd_edit
)

# ---------------------------------------------------------------------------
# Report commands: finctl report mes / ano / categorias
# ---------------------------------------------------------------------------

app.add_typer(
    report.app,
    name="report",
    help="📊 Gerar relatórios financeiros.",
)

app.add_typer(
    balance.app,
    name="balance",
    help="💳 Exibir saldo atual (receitas − despesas).",
)

# ---------------------------------------------------------------------------
# Export command: finctl export
# ---------------------------------------------------------------------------

app.add_typer(
    export.app,
    name="export",
    help="📤 Exportar transações para CSV.",
)

app.command("import", help="📥 Importar transações a partir de um CSV.")(
    import_cmd.cmd_import
)


if __name__ == "__main__":
    app()
