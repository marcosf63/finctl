"""Report commands: monthly, yearly, and by-category breakdowns."""

from __future__ import annotations

from datetime import date as Date
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from finctl.auth import require_session
from finctl.database import monthly_by_category, monthly_totals, yearly_monthly_totals

app = typer.Typer(help="📊 Gerar relatórios financeiros.")
console = Console()

_MONTH_NAMES = [
    "", "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
]


def _fmt_brl(value: float) -> str:
    """Format a float as Brazilian Real: R$ 1.234,56"""
    formatted = f"{value:_.2f}".replace("_", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatted}"


def _saldo_text(saldo: float) -> Text:
    """Return a Rich Text object for the balance, colored by sign."""
    icon = "📈" if saldo >= 0 else "📉"
    style = "bold green" if saldo >= 0 else "bold red"
    t = Text()
    t.append(f"{icon} {_fmt_brl(saldo)}", style=style)
    return t


# ---------------------------------------------------------------------------
# finctl report mes
# ---------------------------------------------------------------------------


@app.command("mes")
def cmd_mes(
    mes: Annotated[
        Optional[int],
        typer.Option("--mes", "-m", help="Mês (1-12). Padrão: mês atual.", min=1, max=12),
    ] = None,
    ano: Annotated[
        Optional[int],
        typer.Option("--ano", "-a", help="Ano (ex: 2024). Padrão: ano atual."),
    ] = None,
) -> None:
    """📊 Relatório mensal: receitas, despesas, saldo e breakdown por categoria."""
    session = require_session()
    today = Date.today()
    target_month = mes if mes is not None else today.month
    target_year = ano if ano is not None else today.year

    totals = monthly_totals(session.user_id, target_year, target_month)
    cat_rows = monthly_by_category(session.user_id, target_year, target_month)

    total_receitas = totals["receita"]
    total_despesas = totals["despesa"]
    saldo = total_receitas - total_despesas

    month_label = f"{_MONTH_NAMES[target_month]} {target_year}"

    # ---- Summary panel ----
    saldo_color = "bold green" if saldo >= 0 else "bold red"
    saldo_icon = "📈" if saldo >= 0 else "📉"
    summary_lines = (
        f"  💰 [bold]Receitas:[/bold]  [bold green]{_fmt_brl(total_receitas)}[/bold green]\n"
        f"  💸 [bold]Despesas:[/bold]  [bold red]{_fmt_brl(total_despesas)}[/bold red]\n"
        f"  {saldo_icon} [bold]Saldo:[/bold]     [{saldo_color}]{_fmt_brl(saldo)}[/{saldo_color}]"
    )
    console.print(
        Panel(summary_lines, title=f"📊 Resumo — {month_label}", expand=False)
    )

    if not cat_rows:
        console.print("[yellow]Nenhuma transação registrada neste período.[/yellow]")
        return

    # ---- Category breakdown table ----
    table = Table(
        title=f"Breakdown por Categoria — {month_label}",
        show_lines=False,
        header_style="bold cyan",
    )
    table.add_column("Tipo", width=10)
    table.add_column("Categoria", min_width=18)
    table.add_column("Total", justify="right", min_width=16)
    table.add_column("% do tipo", justify="right", width=10)

    for row in cat_rows:
        is_receita = row["type"] == "receita"
        base = total_receitas if is_receita else total_despesas
        pct = (row["total"] / base * 100) if base > 0 else 0.0
        color = "green" if is_receita else "red"
        icon = "💰" if is_receita else "💸"
        table.add_row(
            f"[{color}]{icon} {row['type']}[/{color}]",
            row["category_name"],
            f"[{color}]{_fmt_brl(row['total'])}[/{color}]",
            f"{pct:.1f}%",
        )

    console.print(table)


# ---------------------------------------------------------------------------
# finctl report ano
# ---------------------------------------------------------------------------


@app.command("ano")
def cmd_ano(
    ano: Annotated[
        Optional[int],
        typer.Option("--ano", "-a", help="Ano (ex: 2024). Padrão: ano atual."),
    ] = None,
) -> None:
    """📊 Relatório anual: resumo mês a mês."""
    session = require_session()
    target_year = ano if ano is not None else Date.today().year

    rows = yearly_monthly_totals(session.user_id, target_year)

    console.print(
        Panel(
            f"  📅 Ano: [bold cyan]{target_year}[/bold cyan]",
            title="📊 Relatório Anual",
            expand=False,
        )
    )

    if not rows:
        console.print(
            f"[yellow]Nenhuma transação registrada em {target_year}.[/yellow]"
        )
        return

    table = Table(
        title=f"Resumo Mensal — {target_year}",
        show_lines=True,
        header_style="bold cyan",
    )
    table.add_column("Mês", min_width=12)
    table.add_column("💰 Receitas", justify="right", min_width=16)
    table.add_column("💸 Despesas", justify="right", min_width=16)
    table.add_column("Saldo", justify="right", min_width=16)

    year_receitas = 0.0
    year_despesas = 0.0

    for row in rows:
        saldo = row["total_receitas"] - row["total_despesas"]
        saldo_color = "bold green" if saldo >= 0 else "bold red"
        saldo_icon = "📈" if saldo >= 0 else "📉"
        year_receitas += row["total_receitas"]
        year_despesas += row["total_despesas"]

        table.add_row(
            _MONTH_NAMES[row["month"]],
            f"[green]{_fmt_brl(row['total_receitas'])}[/green]",
            f"[red]{_fmt_brl(row['total_despesas'])}[/red]",
            f"[{saldo_color}]{saldo_icon} {_fmt_brl(saldo)}[/{saldo_color}]",
        )

    # Totals footer row
    year_saldo = year_receitas - year_despesas
    year_saldo_color = "bold green" if year_saldo >= 0 else "bold red"
    year_saldo_icon = "📈" if year_saldo >= 0 else "📉"
    table.add_section()
    table.add_row(
        "[bold]TOTAL[/bold]",
        f"[bold green]{_fmt_brl(year_receitas)}[/bold green]",
        f"[bold red]{_fmt_brl(year_despesas)}[/bold red]",
        f"[{year_saldo_color}]{year_saldo_icon} {_fmt_brl(year_saldo)}[/{year_saldo_color}]",
    )

    console.print(table)


# ---------------------------------------------------------------------------
# finctl report categorias
# ---------------------------------------------------------------------------


@app.command("categorias")
def cmd_categorias(
    mes: Annotated[
        Optional[int],
        typer.Option("--mes", "-m", help="Mês (1-12). Padrão: mês atual.", min=1, max=12),
    ] = None,
    ano: Annotated[
        Optional[int],
        typer.Option("--ano", "-a", help="Ano (ex: 2024). Padrão: ano atual."),
    ] = None,
) -> None:
    """📊 Gastos e receitas por categoria com percentual do total."""
    session = require_session()
    today = Date.today()
    target_month = mes if mes is not None else today.month
    target_year = ano if ano is not None else today.year

    totals = monthly_totals(session.user_id, target_year, target_month)
    cat_rows = monthly_by_category(session.user_id, target_year, target_month)

    month_label = f"{_MONTH_NAMES[target_month]} {target_year}"

    console.print(
        Panel(
            f"  📅 Período: [bold cyan]{month_label}[/bold cyan]",
            title="📊 Relatório por Categoria",
            expand=False,
        )
    )

    if not cat_rows:
        console.print("[yellow]Nenhuma transação registrada neste período.[/yellow]")
        return

    total_receitas = totals["receita"]
    total_despesas = totals["despesa"]
    grand_total = total_receitas + total_despesas

    table = Table(
        title=f"Categorias — {month_label}",
        show_lines=True,
        header_style="bold cyan",
    )
    table.add_column("Tipo", width=10)
    table.add_column("Categoria", min_width=18)
    table.add_column("Total", justify="right", min_width=16)
    table.add_column("% do tipo", justify="right", width=10)
    table.add_column("% do total", justify="right", width=11)

    for row in cat_rows:
        is_receita = row["type"] == "receita"
        base = total_receitas if is_receita else total_despesas
        pct_type = (row["total"] / base * 100) if base > 0 else 0.0
        pct_total = (row["total"] / grand_total * 100) if grand_total > 0 else 0.0
        color = "green" if is_receita else "red"
        icon = "💰" if is_receita else "💸"

        # Build a small ASCII bar (max 10 chars)
        bar_len = int(pct_type / 10)
        bar = "█" * bar_len + "░" * (10 - bar_len)

        table.add_row(
            f"[{color}]{icon} {row['type']}[/{color}]",
            row["category_name"],
            f"[{color}]{_fmt_brl(row['total'])}[/{color}]",
            f"{bar}  {pct_type:.1f}%",
            f"{pct_total:.1f}%",
        )

    console.print(table)

    # Summary footer
    saldo = total_receitas - total_despesas
    saldo_color = "bold green" if saldo >= 0 else "bold red"
    saldo_icon = "📈" if saldo >= 0 else "📉"
    footer = (
        f"  💰 Receitas: [bold green]{_fmt_brl(total_receitas)}[/bold green]   "
        f"💸 Despesas: [bold red]{_fmt_brl(total_despesas)}[/bold red]   "
        f"{saldo_icon} Saldo: [{saldo_color}]{_fmt_brl(saldo)}[/{saldo_color}]"
    )
    console.print(Panel(footer, title="Totais", expand=False))
