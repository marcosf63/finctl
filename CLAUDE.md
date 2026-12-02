# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Setup

**Uso como uv tool (usuário final):**
```bash
uv tool install git+https://github.com/marcosf63/finctl.git
```

**Desenvolvimento local:**
```bash
uv venv && source .venv/bin/activate
uv pip install -e .          # instala o pacote em modo editável
uv sync --dev                # instala dependências de desenvolvimento (pytest)
```

Ao alterar a versão em `pyproject.toml`, rodar `uv pip install -e .` para atualizar o metadata local, ou `uv tool upgrade finctl` para atualizar a tool instalada.

## Common Commands

```bash
# Rodar todos os testes
python -m pytest tests/

# Rodar um arquivo de testes específico
python -m pytest tests/test_balance.py

# Rodar um teste específico
python -m pytest tests/test_balance.py::TestBalance::test_balance_shows_saldo

# Verificar versão instalada
finctl --version
```

## Architecture

### Entry point
`finctl/main.py` — cria o `app` Typer raiz e registra todos os comandos. Cada comando é implementado em `finctl/commands/` e registrado em `main.py` via `app.command()(module.cmd_func)` ou `app.add_typer(module.app)`.

### Command modules (`finctl/commands/`)
| Arquivo | Comando(s) |
|---|---|
| `auth_cmd.py` | `register`, `login`, `logout` |
| `category.py` | `category add`, `category list` |
| `transaction.py` | `add receita`, `add despesa`, `list`, `delete`, `edit` |
| `report.py` | `report` (com `--mes`, `--ano`, `--categorias`) |
| `balance.py` | `balance` |
| `export.py` | `export` |
| `import_cmd.py` | `import` |

### Data layer
- `finctl/database.py` — todas as queries SQLite. Banco em `~/.finctl/data.db`, sessão em `~/.finctl/session.json`.
- `finctl/auth.py` — bcrypt hashing, leitura/escrita da sessão, `require_session()` (guard usado em todos os comandos protegidos).
- `finctl/models.py` — modelos Pydantic para validação de entrada.

### Version
A versão vive **apenas** em `pyproject.toml`. `finctl/__init__.py` lê via `importlib.metadata.version("finctl")`. Ao versionar, basta alterar `pyproject.toml` e rodar `uv pip install -e .` para atualizar o metadata local.

## Test Isolation Pattern

Todos os testes usam o mesmo padrão de isolamento:

1. `isolated_db` fixture — redireciona `finctl.database.FINCTL_DIR`, `finctl.database.DB_PATH` e `finctl.auth.SESSION_FILE` para `tmp_path` via `monkeypatch`
2. `seeded_db` fixture — cria usuário de teste, semeia categorias padrão e faz patch de `require_session` **no módulo do comando** (ex: `finctl.commands.transaction.require_session`), não em `finctl.auth` diretamente
3. Helpers `_insert_transaction` / `_fetch_transaction_row` — escrevem/leem direto no SQLite para setup rápido sem passar pelo CLI

Testes de autenticação (`test_auth.py`) **não** fazem patch de `require_session` — exercem o fluxo real de bcrypt + arquivo de sessão.

## Scripts de instalação

`scripts/install.sh` (Linux/macOS) e `scripts/install.ps1` (Windows) — instalam uv, finctl como uv tool e a skill nos agentes de IA selecionados pelo usuário. Ao adicionar novos agentes suportados ou alterar caminhos de skill, atualizar **ambos** os scripts.

Agentes suportados (opção numérica → destino):
| # | Agente | Destino (Linux/macOS) |
|---|---|---|
| 1 | Claude Code | `~/.claude/skills/finctl.md` |
| 2 | Cursor | `~/.cursor/rules/finctl.mdc` |
| 3 | Windsurf | `~/.windsurf/memories/finctl.md` |
| 4 | GitHub Copilot | `~/.github/copilot-instructions.md` |
| 5 | Continue.dev | `~/.continue/prompts/finctl.prompt` |
| 6 | Aider | `~/.aider/prompts/finctl.md` |
| 7 | OpenHands/Codex | `~/.openai/skills/finctl.md` |

## Skill para agentes de IA

`skill/finctl/SKILL.md` — instrui agentes de IA a operar o `finctl` via CLI. Cobre autenticação, categorias, transações, saldo, relatórios, export/import e diretrizes de comportamento (ex: sempre usar `--force` no delete, formato de datas, separador decimal).

Ao adicionar ou alterar comandos, atualizar também `skill/finctl.md`.

## Documentation Upkeep

A cada iteração que adicione, remova ou altere funcionalidades:

- **`README.md`** — atualizar a seção correspondente (novo comando, opção alterada, etc.)
- **`CHANGELOG.md`** — registrar as mudanças sob a versão correta no topo do arquivo, seguindo o formato `### Adicionado / Alterado / Removido / Corrigido`

Ao versionar (`pyproject.toml`), atualizar também a versão exibida no `README.md` e adicionar a entrada da nova versão no `CHANGELOG.md`.

## Conventions

- Formatação de valores monetários: `_fmt_brl()` definida localmente em cada módulo de comando (não há utilitário centralizado).
- Tipos de transação: sempre `"receita"` ou `"despesa"` (lowercase, sem acentos).
- Datas: sempre `YYYY-MM-DD` (ISO 8601) no banco e na interface.
- Ao adicionar um novo comando: criar `finctl/commands/<nome>.py`, implementar `cmd_<nome>`, registrar em `finctl/main.py`.
