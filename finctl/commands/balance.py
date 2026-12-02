"""Balance command: exibe o saldo atual (receitas - despesas)."""

from __future__ import annotations

from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from finctl.auth import require_session
from finctl.database import balance_totals, yearly_monthly_totals

app = typer.Typer(help="Exibir saldo atual.")
console = Console()


def _fmt_brl(value: float) -> str:
    formatted = f"{value:_.2f}".replace("_", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatted}"


_MONTH_NAMES = [
    "", "Jan", "Fev", "Mar", "Abr", "Mai", "Jun",
    "Jul", "Ago", "Set", "Out", "Nov", "Dez",
]


@app.callback(invoke_without_command=True)
def cmd_balance(
    ano: Annotated[
        Optional[int],
        typer.Option("--ano", "-a", help="Filtrar por ano. Padrão: todos os tempos."),
    ] = None,
    detalhe: Annotated[
        bool,
        typer.Option("--detalhe", "-d", help="Mostrar breakdown mês a mês (requer --ano)."),
    ] = False,
) -> None:
    """Exibir saldo atual: total de receitas menos total de despesas.

    Sem filtros mostra o saldo acumulado de todos os tempos.
    Use --ano para filtrar por ano e --detalhe para ver mês a mês.
    """
    session = require_session()

    if detalhe and ano is None:
        console.print(
            "[bold red]--detalhe requer --ano.[/bold red] "
            "Ex: finctl balance --ano 2026 --detalhe"
        )
        raise typer.Exit(1)

    totals = balance_totals(user_id=session.user_id, year=ano)
    receitas = totals["receita"]
    despesas = totals["despesa"]
    saldo = receitas - despesas

    periodo = str(ano) if ano else "todos os tempos"
    saldo_color = "bold green" if saldo >= 0 else "bold red"
    saldo_icon = "📈" if saldo >= 0 else "📉"

    summary = (
        f"  💰 Receitas:  [bold green]{_fmt_brl(receitas)}[/bold green]\n"
        f"  💸 Despesas:  [bold red]{_fmt_brl(despesas)}[/bold red]\n"
        f"  {saldo_icon} Saldo:     [{saldo_color}]{_fmt_brl(saldo)}[/{saldo_color}]"
    )
    console.print(Panel(summary, title=f"💳 Saldo — {periodo}", expand=False))

    if detalhe:
        rows = yearly_monthly_totals(user_id=session.user_id, year=ano)
        if not rows:
            console.print("[yellow]Sem transações no período.[/yellow]")
            return

        table = Table(title=f"Mês a mês — {ano}", header_style="bold cyan", show_lines=True)
        table.add_column("Mês", width=10)
        table.add_column("Receitas", justify="right", min_width=14)
        table.add_column("Despesas", justify="right", min_width=14)
        table.add_column("Saldo", justify="right", min_width=14)

        for row in rows:
            mes_saldo = row["total_receitas"] - row["total_despesas"]
            saldo_style = "green" if mes_saldo >= 0 else "red"
            table.add_row(
                _MONTH_NAMES[row["month"]],
                f"[green]{_fmt_brl(row['total_receitas'])}[/green]",
                f"[red]{_fmt_brl(row['total_despesas'])}[/red]",
                f"[{saldo_style}]{_fmt_brl(mes_saldo)}[/{saldo_style}]",
            )

        console.print(table)
