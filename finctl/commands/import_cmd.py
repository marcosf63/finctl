"""Import command: importa transações a partir de um CSV."""

from __future__ import annotations

import csv
from datetime import date as Date
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from finctl.auth import require_session
from finctl.database import create_transaction, get_category_by_name

app = typer.Typer(help="Importar transações a partir de um arquivo CSV.")
console = Console()

REQUIRED_COLUMNS = {"data", "tipo", "categoria", "valor"}


@app.command()
def cmd_import(
    arquivo: Annotated[
        Path,
        typer.Argument(help="Caminho do arquivo CSV a importar."),
    ],
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run",
            help="Valida o CSV sem gravar nada no banco.",
        ),
    ] = False,
) -> None:
    """Importar transações de um CSV.

    O arquivo deve conter as colunas: data, tipo, categoria, valor, descricao.
    A coluna 'id' é ignorada caso presente (útil para reimportar um export).

    Use --dry-run para validar sem gravar.
    """
    session = require_session()

    if not arquivo.exists():
        console.print(f"[bold red]Arquivo não encontrado:[/bold red] {arquivo}")
        raise typer.Exit(1)

    try:
        fh = arquivo.open(newline="", encoding="utf-8")
    except OSError as exc:
        console.print(f"[bold red]Erro ao abrir arquivo:[/bold red] {exc}")
        raise typer.Exit(1)

    with fh:
        reader = csv.DictReader(fh)

        if reader.fieldnames is None:
            console.print("[bold red]Arquivo CSV vazio ou sem cabeçalho.[/bold red]")
            raise typer.Exit(1)

        missing = REQUIRED_COLUMNS - {c.strip().lower() for c in reader.fieldnames}
        if missing:
            console.print(
                f"[bold red]Colunas obrigatórias ausentes:[/bold red] {', '.join(sorted(missing))}\n"
                "Esperado: data, tipo, categoria, valor, descricao"
            )
            raise typer.Exit(1)

        rows = list(reader)

    if not rows:
        console.print("[yellow]O arquivo CSV não contém transações.[/yellow]")
        raise typer.Exit(0)

    imported = 0
    skipped = 0

    table = Table(
        title=f"{'[dim][dry-run][/dim] ' if dry_run else ''}Importação — {arquivo.name}",
        show_lines=True,
        header_style="bold cyan",
    )
    table.add_column("#", style="dim", justify="right", width=4)
    table.add_column("Data", width=12)
    table.add_column("Tipo", width=10)
    table.add_column("Categoria", min_width=14)
    table.add_column("Valor", justify="right", min_width=12)
    table.add_column("Status")

    for line_num, row in enumerate(rows, start=2):  # linha 1 = cabeçalho
        row = {k.strip().lower(): v.strip() for k, v in row.items()}

        data = row.get("data", "")
        tipo = row.get("tipo", "").lower()
        categoria = row.get("categoria", "")
        valor_raw = row.get("valor", "")
        descricao = row.get("descricao", "") or None

        error_msg: str | None = None

        if tipo not in ("receita", "despesa"):
            error_msg = f"tipo inválido: '{tipo}'"
        elif not data:
            error_msg = "data ausente"
        else:
            try:
                Date.fromisoformat(data)
            except ValueError:
                error_msg = f"data inválida: '{data}' (use AAAA-MM-DD)"

        if error_msg is None:
            try:
                amount = float(valor_raw)
                if amount <= 0:
                    error_msg = f"valor deve ser positivo: '{valor_raw}'"
            except ValueError:
                error_msg = f"valor inválido: '{valor_raw}'"

        cat_row = None
        if error_msg is None:
            cat_row = get_category_by_name(session.user_id, categoria)
            if cat_row is None:
                error_msg = f"categoria não encontrada: '{categoria}'"
            elif cat_row["type"] != tipo:
                error_msg = (
                    f"categoria '{categoria}' é do tipo '{cat_row['type']}', não '{tipo}'"
                )

        if error_msg:
            skipped += 1
            table.add_row(
                str(line_num), data, tipo, categoria, valor_raw,
                f"[red]✘ {error_msg}[/red]",
            )
            continue

        icon = "💰" if tipo == "receita" else "💸"
        color = "green" if tipo == "receita" else "red"

        if not dry_run:
            create_transaction(
                user_id=session.user_id,
                type_=tipo,
                amount=amount,
                category_id=cat_row["id"],
                description=descricao,
                date=data,
            )

        imported += 1
        status = "[green]✔ importado[/green]" if not dry_run else "[dim]✔ válido[/dim]"
        table.add_row(
            str(line_num),
            data,
            f"[{color}]{icon} {tipo}[/{color}]",
            categoria,
            f"[{color}]{amount:.2f}[/{color}]",
            status,
        )

    console.print(table)

    if dry_run:
        console.print(
            f"\n[bold]Dry-run:[/bold] {imported} válida(s), "
            f"[red]{skipped} com erro(s)[/red]. Nada foi gravado."
        )
    else:
        console.print(
            f"\n[bold green]✔ {imported} transaç{'ão' if imported == 1 else 'ões'} "
            f"importada{'s' if imported > 1 else ''}.[/bold green]"
            + (f"  [red]{skipped} ignorada(s) por erro.[/red]" if skipped else "")
        )

    if skipped:
        raise typer.Exit(1)
