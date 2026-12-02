"""Authentication commands: register, login, logout."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt

from finctl.auth import clear_session, load_session, login_user, register_user
from finctl.models import UserCreate

app = typer.Typer(help="Gerenciar autenticação.")
console = Console()


@app.command("register")
def cmd_register() -> None:
    """Registrar um novo usuário no finctl."""
    console.print(Panel("📝  [bold cyan]Criar nova conta[/bold cyan]", expand=False))

    username = Prompt.ask("[cyan]Nome de usuário[/cyan]")
    password = Prompt.ask("[cyan]Senha[/cyan]", password=True)
    password_confirm = Prompt.ask("[cyan]Confirme a senha[/cyan]", password=True)

    if password != password_confirm:
        console.print("[bold red]As senhas não coincidem.[/bold red]")
        raise typer.Exit(1)

    try:
        data = UserCreate(username=username, password=password)
    except Exception as exc:
        console.print(f"[bold red]Dados inválidos:[/bold red] {exc}")
        raise typer.Exit(1)

    try:
        user_id = register_user(data)
    except ValueError as exc:
        console.print(f"[bold red]Erro:[/bold red] {exc}")
        raise typer.Exit(1)

    console.print(
        f"[bold green]Conta criada com sucesso![/bold green] "
        f"Bem-vindo, [cyan]{data.username}[/cyan] (id={user_id}).\n"
        "Execute [bold]finctl login[/bold] para entrar."
    )


@app.command("login")
def cmd_login() -> None:
    """Autenticar-se com usuário e senha."""
    console.print(Panel("🔐  [bold cyan]Entrar no finctl[/bold cyan]", expand=False))

    # Warn if already logged in
    session = load_session()
    if session is not None:
        console.print(
            f"[yellow]Você já está autenticado como [bold]{session.username}[/bold].[/yellow] "
            "Continuando com novo login..."
        )

    username = Prompt.ask("[cyan]Nome de usuário[/cyan]")
    password = Prompt.ask("[cyan]Senha[/cyan]", password=True)

    try:
        new_session = login_user(username, password)
    except ValueError as exc:
        console.print(f"[bold red]Erro:[/bold red] {exc}")
        raise typer.Exit(1)

    console.print(
        f"[bold green]Login realizado com sucesso![/bold green] "
        f"Olá, [cyan]{new_session.username}[/cyan]."
    )


@app.command("logout")
def cmd_logout() -> None:
    """Encerrar a sessão atual."""
    session = load_session()
    if session is None:
        console.print("[yellow]Nenhuma sessão ativa.[/yellow]")
        return

    cleared = clear_session()
    if cleared:
        console.print(
            f"[bold green]Sessão encerrada.[/bold green] "
            f"Até logo, [cyan]{session.username}[/cyan]."
        )
    else:
        console.print("[yellow]Nenhuma sessão encontrada.[/yellow]")
