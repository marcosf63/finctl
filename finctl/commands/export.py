"""Export command: exporta transações para CSV."""

from __future__ import annotations

import csv
import sys
from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.console import Console

from finctl.auth import require_session
from finctl.database import list_transactions

app = typer.Typer(help="Exportar transações para CSV.")
console = Console()


@app.callback(invoke_without_command=True)
def cmd_export(
    saida: Annotated[
        Optional[Path],
        typer.Option(
            "--saida",
            "-o",
            help="Caminho do arquivo CSV de saída. Padrão: stdout.",
        ),
    ] = None,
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
    """Exportar transações para CSV.

    Sem --saida, imprime para stdout (útil para pipes).
    """
    session = require_session()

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
        raise typer.Exit(0)

    headers = ["id", "data", "tipo", "categoria", "valor", "descricao"]

    if saida is not None:
        saida.parent.mkdir(parents=True, exist_ok=True)
        fh = saida.open("w", newline="", encoding="utf-8")
        close_fh = True
    else:
        fh = sys.stdout  # type: ignore[assignment]
        close_fh = False

    try:
        writer = csv.DictWriter(fh, fieldnames=headers)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "id": row["id"],
                    "data": row["date"],
                    "tipo": row["type"],
                    "categoria": row["category_name"],
                    "valor": f"{row['amount']:.2f}",
                    "descricao": row["description"] or "",
                }
            )
    finally:
        if close_fh:
            fh.close()

    if saida is not None:
        n = len(rows)
        console.print(
            f"[bold green]✔[/bold green] {n} transaç{'ão' if n == 1 else 'ões'} "
            f"exportada{'s' if n > 1 else ''} para [bold]{saida}[/bold]"
        )
