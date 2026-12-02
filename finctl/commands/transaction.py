"""Transaction commands: add receita/despesa, list, delete."""

from __future__ import annotations

from datetime import date as Date
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from finctl.auth import require_session
from finctl.database import (
    create_transaction,
    delete_transaction,
    get_category_by_name,
    get_transaction_by_id,
    list_transactions,
    update_transaction,
)
from finctl.models import TransactionCreate

app = typer.Typer(help="Gerenciar transações financeiras.")
console = Console()


def _fmt_brl(value: float) -> str:
    """Format a float as Brazilian Real: R$ 1.234,56"""
    formatted = f"{value:_.2f}".replace("_", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatted}"


def _today_str() -> str:
    return Date.today().isoformat()


# ---------------------------------------------------------------------------
# finctl add receita / finctl add despesa
# ---------------------------------------------------------------------------

add_app = typer.Typer(help="Adicionar uma nova transação.")
app.add_typer(add_app, name="add")


def _add_transaction(
    type_: str,
    valor: float,
    categoria: str,
    desc: Optional[str],
    data: Optional[str],
) -> None:
    """Shared logic for adding receita or despesa."""
    session = require_session()

    # Resolve date
    transaction_date = data if data else _today_str()

    # Validate date format
    try:
        Date.fromisoformat(transaction_date)
    except ValueError:
        console.print(
            f"[bold red]Data inválida:[/bold red] '{transaction_date}'. "
            "Use o formato [bold]AAAA-MM-DD[/bold] (ex: 2024-03-15)."
        )
        raise typer.Exit(1)

    # Resolve category
    cat_row = get_category_by_name(session.user_id, categoria)
    if cat_row is None:
        console.print(
            f"[bold red]Categoria não encontrada:[/bold red] '{categoria}'. "
            "Execute [bold]finctl category list[/bold] para ver as categorias disponíveis."
        )
        raise typer.Exit(1)

    if cat_row["type"] != type_:
        console.print(
            f"[bold red]Tipo incompatível:[/bold red] A categoria "
            f"[bold]{cat_row['name']}[/bold] é do tipo "
            f"[bold]{cat_row['type']}[/bold], mas você está adicionando uma "
            f"[bold]{type_}[/bold]."
        )
        raise typer.Exit(1)

    try:
        tx_data = TransactionCreate(
            type=type_,  # type: ignore[arg-type]
            amount=valor,
            category_id=cat_row["id"],
            description=desc,
            date=transaction_date,
        )
    except Exception as exc:
        console.print(f"[bold red]Dados inválidos:[/bold red] {exc}")
        raise typer.Exit(1)

    tx_id = create_transaction(
        user_id=session.user_id,
        type_=tx_data.type,
        amount=tx_data.amount,
        category_id=tx_data.category_id,
        description=tx_data.description,
        date=tx_data.date,
    )

    icon = "💰" if type_ == "receita" else "💸"
    color = "green" if type_ == "receita" else "red"
    console.print(
        f"{icon} Transação [bold {color}]{_fmt_brl(tx_data.amount)}[/bold {color}] "
        f"adicionada com sucesso! "
        f"(id=[bold]{tx_id}[/bold], categoria=[bold]{cat_row['name']}[/bold], "
        f"data={tx_data.date})"
    )


@add_app.command("receita")
def cmd_add_receita(
    valor: Annotated[float, typer.Argument(help="Valor da receita (ex: 1500.00).")],
    categoria: Annotated[str, typer.Argument(help="Nome da categoria.")],
    desc: Annotated[
        Optional[str],
        typer.Option("--desc", "-d", help="Descrição opcional da transação."),
    ] = None,
    data: Annotated[
        Optional[str],
        typer.Option(
            "--data",
            help="Data no formato AAAA-MM-DD. Padrão: hoje.",
        ),
    ] = None,
) -> None:
    """Adicionar uma receita."""
    _add_transaction("receita", valor, categoria, desc, data)


@add_app.command("despesa")
def cmd_add_despesa(
    valor: Annotated[float, typer.Argument(help="Valor da despesa (ex: 250.00).")],
    categoria: Annotated[str, typer.Argument(help="Nome da categoria.")],
    desc: Annotated[
        Optional[str],
        typer.Option("--desc", "-d", help="Descrição opcional da transação."),
    ] = None,
    data: Annotated[
        Optional[str],
        typer.Option(
            "--data",
            help="Data no formato AAAA-MM-DD. Padrão: hoje.",
        ),
    ] = None,
) -> None:
    """Adicionar uma despesa."""
    _add_transaction("despesa", valor, categoria, desc, data)


# ---------------------------------------------------------------------------
# finctl list
# ---------------------------------------------------------------------------


@app.command("list")
def cmd_list(
    mes: Annotated[
        Optional[int],
        typer.Option("--mes", "-m", help="Filtrar pelo mês (1-12).", min=1, max=12),
    ] = None,
    ano: Annotated[
        Optional[int],
        typer.Option("--ano", "-a", help="Filtrar pelo ano (ex: 2024)."),
    ] = None,
    tipo: Annotated[
        Optional[str],
        typer.Option("--tipo", "-t", help="Filtrar por tipo: receita ou despesa."),
    ] = None,
    categoria: Annotated[
        Optional[str],
        typer.Option("--categoria", "-c", help="Filtrar por nome de categoria."),
    ] = None,
) -> None:
    """Listar transações com filtros opcionais."""
    session = require_session()

    # Validate tipo
    if tipo is not None:
        tipo = tipo.strip().lower()
        if tipo not in ("receita", "despesa"):
            console.print(
                "[bold red]Tipo inválido.[/bold red] Use [green]receita[/green] ou [red]despesa[/red]."
            )
            raise typer.Exit(1)

    rows = list_transactions(
        user_id=session.user_id,
        month=mes,
        year=ano,
        type_=tipo,
        category_name=categoria,
    )

    if not rows:
        console.print("[yellow]Nenhuma transação encontrada com os filtros informados.[/yellow]")
        return

    # Build title
    parts: list[str] = []
    if ano:
        parts.append(str(ano))
    if mes:
        month_names = [
            "", "Jan", "Fev", "Mar", "Abr", "Mai", "Jun",
            "Jul", "Ago", "Set", "Out", "Nov", "Dez",
        ]
        parts.append(month_names[mes])
    if tipo:
        parts.append(tipo.capitalize())
    if categoria:
        parts.append(categoria)
    title = "Transações" + (" — " + " | ".join(parts) if parts else "")

    table = Table(title=title, show_lines=True, header_style="bold cyan")
    table.add_column("ID", style="dim", justify="right", width=5)
    table.add_column("Data", width=12)
    table.add_column("Tipo", width=10)
    table.add_column("Categoria", min_width=14)
    table.add_column("Valor", justify="right", min_width=14)
    table.add_column("Descrição")

    total_receitas = 0.0
    total_despesas = 0.0

    for row in rows:
        is_receita = row["type"] == "receita"
        icon = "💰" if is_receita else "💸"
        color = "green" if is_receita else "red"
        valor_fmt = f"[{color}]{_fmt_brl(row['amount'])}[/{color}]"
        tipo_fmt = f"[{color}]{icon} {row['type']}[/{color}]"

        table.add_row(
            str(row["id"]),
            row["date"],
            tipo_fmt,
            row["category_name"],
            valor_fmt,
            row["description"] or "[dim]—[/dim]",
        )

        if is_receita:
            total_receitas += row["amount"]
        else:
            total_despesas += row["amount"]

    console.print(table)

    saldo = total_receitas - total_despesas
    saldo_color = "bold green" if saldo >= 0 else "bold red"
    saldo_icon = "📈" if saldo >= 0 else "📉"

    summary = (
        f"  💰 Receitas: [bold green]{_fmt_brl(total_receitas)}[/bold green]   "
        f"💸 Despesas: [bold red]{_fmt_brl(total_despesas)}[/bold red]   "
        f"{saldo_icon} Saldo: [{saldo_color}]{_fmt_brl(saldo)}[/{saldo_color}]"
    )
    console.print(Panel(summary, title="Resumo", expand=False))


# ---------------------------------------------------------------------------
# finctl delete
# ---------------------------------------------------------------------------


@app.command("delete")
def cmd_delete(
    id_: Annotated[int, typer.Argument(metavar="ID", help="ID da transação a remover.")],
    force: Annotated[
        bool,
        typer.Option("--force", "-f", help="Pular confirmação."),
    ] = False,
) -> None:
    """Remover uma transação pelo ID."""
    session = require_session()

    row = get_transaction_by_id(session.user_id, id_)
    if row is None:
        console.print(
            f"[bold red]Transação #{id_} não encontrada.[/bold red]"
        )
        raise typer.Exit(1)

    icon = "💰" if row["type"] == "receita" else "💸"
    color = "green" if row["type"] == "receita" else "red"

    console.print(
        f"{icon} Transação [bold]#{row['id']}[/bold] — "
        f"[{color}]{_fmt_brl(row['amount'])}[/{color}] "
        f"({row['category_name']}, {row['date']})"
    )

    if not force:
        confirmed = typer.confirm("Tem certeza que deseja remover esta transação?")
        if not confirmed:
            console.print("[yellow]Operação cancelada.[/yellow]")
            raise typer.Exit(0)

    deleted = delete_transaction(session.user_id, id_)
    if deleted:
        console.print(f"[bold green]Transação #{id_} removida com sucesso.[/bold green]")
    else:
        console.print(f"[bold red]Não foi possível remover a transação #{id_}.[/bold red]")
        raise typer.Exit(1)


# ---------------------------------------------------------------------------
# finctl edit
# ---------------------------------------------------------------------------


@app.command("edit")
def cmd_edit(
    id_: Annotated[int, typer.Argument(metavar="ID", help="ID da transação a editar.")],
    valor: Annotated[
        Optional[float],
        typer.Option("--valor", "-v", help="Novo valor."),
    ] = None,
    categoria: Annotated[
        Optional[str],
        typer.Option("--categoria", "-c", help="Nova categoria."),
    ] = None,
    desc: Annotated[
        Optional[str],
        typer.Option("--desc", "-d", help="Nova descrição."),
    ] = None,
    data: Annotated[
        Optional[str],
        typer.Option("--data", help="Nova data (AAAA-MM-DD)."),
    ] = None,
) -> None:
    """Editar uma transação existente pelo ID.

    Informe apenas os campos que deseja alterar.
    """
    session = require_session()

    if all(v is None for v in (valor, categoria, desc, data)):
        console.print(
            "[bold red]Informe ao menos um campo para editar:[/bold red] "
            "--valor, --categoria, --desc ou --data."
        )
        raise typer.Exit(1)

    row = get_transaction_by_id(session.user_id, id_)
    if row is None:
        console.print(f"[bold red]Transação #{id_} não encontrada.[/bold red]")
        raise typer.Exit(1)

    # Validate date
    if data is not None:
        try:
            Date.fromisoformat(data)
        except ValueError:
            console.print(
                f"[bold red]Data inválida:[/bold red] '{data}'. Use o formato AAAA-MM-DD."
            )
            raise typer.Exit(1)

    # Validate valor
    if valor is not None and valor <= 0:
        console.print("[bold red]O valor deve ser positivo.[/bold red]")
        raise typer.Exit(1)

    # Resolve new category (must match the transaction type)
    new_category_id: Optional[int] = None
    if categoria is not None:
        cat_row = get_category_by_name(session.user_id, categoria)
        if cat_row is None:
            console.print(
                f"[bold red]Categoria não encontrada:[/bold red] '{categoria}'."
            )
            raise typer.Exit(1)
        if cat_row["type"] != row["type"]:
            console.print(
                f"[bold red]Tipo incompatível:[/bold red] A categoria "
                f"[bold]{cat_row['name']}[/bold] é do tipo [bold]{cat_row['type']}[/bold], "
                f"mas a transação é do tipo [bold]{row['type']}[/bold]."
            )
            raise typer.Exit(1)
        new_category_id = cat_row["id"]

    update_transaction(
        user_id=session.user_id,
        transaction_id=id_,
        amount=valor,
        category_id=new_category_id,
        description=desc,
        date=data,
    )

    # Show updated row
    updated = get_transaction_by_id(session.user_id, id_)
    icon = "💰" if updated["type"] == "receita" else "💸"
    color = "green" if updated["type"] == "receita" else "red"
    console.print(
        f"{icon} Transação [bold]#{id_}[/bold] atualizada: "
        f"[{color}]{_fmt_brl(updated['amount'])}[/{color}] "
        f"[bold]{updated['category_name']}[/bold] {updated['date']}"
        + (f" — {updated['description']}" if updated["description"] else "")
    )
