"""Category management commands: add, list."""

from __future__ import annotations

from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from finctl.auth import require_session
from finctl.database import create_category, get_category_by_name, list_categories
from finctl.models import CategoryCreate

app = typer.Typer(help="Gerenciar categorias de transações.")
console = Console()


@app.command("add")
def cmd_add(
    name: Annotated[str, typer.Argument(help="Nome da nova categoria.")],
    type_: Annotated[
        str,
        typer.Argument(
            metavar="TIPO",
            help="Tipo: [green]receita[/green] ou [red]despesa[/red].",
        ),
    ],
) -> None:
    """Adicionar uma nova categoria."""
    session = require_session()

    type_norm = type_.strip().lower()
    if type_norm not in ("receita", "despesa"):
        console.print(
            "[bold red]Tipo inválido.[/bold red] Use [green]receita[/green] ou [red]despesa[/red]."
        )
        raise typer.Exit(1)

    try:
        data = CategoryCreate(name=name, type=type_norm)  # type: ignore[arg-type]
    except Exception as exc:
        console.print(f"[bold red]Dados inválidos:[/bold red] {exc}")
        raise typer.Exit(1)

    # Check for duplicate
    existing = get_category_by_name(session.user_id, data.name)
    if existing is not None:
        console.print(
            f"[bold yellow]Aviso:[/bold yellow] A categoria "
            f"[bold]{existing['name']}[/bold] já existe."
        )
        raise typer.Exit(1)

    cat_id = create_category(session.user_id, data.name, data.type)
    icon = "💰" if data.type == "receita" else "💸"
    console.print(
        f"{icon} Categoria [bold cyan]{data.name}[/bold cyan] "
        f"([italic]{data.type}[/italic]) criada com id=[bold]{cat_id}[/bold]."
    )


@app.command("list")
def cmd_list() -> None:
    """Listar todas as categorias."""
    session = require_session()

    rows = list_categories(session.user_id)
    if not rows:
        console.print("[yellow]Nenhuma categoria cadastrada.[/yellow]")
        return

    table = Table(title="Categorias", show_lines=False, header_style="bold cyan")
    table.add_column("ID", style="dim", justify="right", width=5)
    table.add_column("Nome", min_width=20)
    table.add_column("Tipo", width=10)

    for row in rows:
        if row["type"] == "receita":
            tipo_display = "[bold green]💰 receita[/bold green]"
        else:
            tipo_display = "[bold red]💸 despesa[/bold red]"
        table.add_row(str(row["id"]), row["name"], tipo_display)

    console.print(table)
