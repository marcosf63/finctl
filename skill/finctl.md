# Skill: finctl

Use this skill to manage personal finances via the `finctl` CLI. All operations require the user to be authenticated (`finctl login`).

## Authentication

```bash
finctl register          # create new user (interactive: asks username, password, confirm)
finctl login             # authenticate (interactive: asks username, password)
finctl logout            # end current session
```

> Note: `register` and `login` are interactive. If the user is already logged in, skip these steps.

---

## Categories

Before adding transactions, check available categories.

```bash
finctl category list
finctl category add "Investimentos" receita
finctl category add "Assinaturas" despesa
```

Default categories created on registration:

| Category | Type |
|---|---|
| Salário | receita |
| Freelance | receita |
| Alimentação | despesa |
| Moradia | despesa |
| Transporte | despesa |
| Saúde | despesa |
| Lazer | despesa |
| Educação | despesa |

---

## Transactions

### Add

```bash
finctl add receita <valor> "<categoria>" [--desc "<descrição>"] [--data AAAA-MM-DD]
finctl add despesa <valor> "<categoria>" [--desc "<descrição>"] [--data AAAA-MM-DD]
```

Examples:
```bash
finctl add receita 5000.00 "Salário" --desc "Janeiro" --data 2026-01-05
finctl add despesa 150.00 "Alimentação" --desc "Supermercado"
```

Rules:
- `valor` must be positive (e.g., `150.00`)
- `categoria` must exist and match the type (receita/despesa)
- `--data` defaults to today if omitted; format: `AAAA-MM-DD`

### List

```bash
finctl list
finctl list --mes 1 --ano 2026
finctl list --tipo receita
finctl list --categoria "Alimentação"
finctl list --mes 1 --ano 2026 --tipo despesa --categoria "Moradia"
```

### Edit

```bash
finctl edit <id> [--valor <float>] [--categoria "<str>"] [--desc "<str>"] [--data AAAA-MM-DD]
```

At least one option is required. Only provide fields to change.

```bash
finctl edit 42 --valor 1800.00
finctl edit 42 --categoria "Freelance" --desc "Projeto Y"
```

### Delete

```bash
finctl delete <id> --force
```

Always use `--force` to skip interactive confirmation.

---

## Balance

```bash
finctl balance                        # all-time balance
finctl balance --ano 2026             # balance for the year
finctl balance --ano 2026 --detalhe   # monthly breakdown (requires --ano)
```

---

## Reports

```bash
finctl report                        # current month
finctl report --mes 3                # March of current year
finctl report --mes 3 --ano 2026     # March 2026
finctl report --ano 2026             # full year summary
finctl report --categorias           # current month by category
finctl report --mes 3 --categorias   # March by category
```

---

## Export / Import

```bash
# Export to stdout (CSV)
finctl export

# Export with filters
finctl export --mes 12 --ano 2026
finctl export --tipo despesa
finctl export --categoria "Moradia"

# Save to file
finctl export -o relatorio.csv --mes 12 --ano 2026

# Import from CSV (validate first, then import)
finctl import transacoes.csv --dry-run
finctl import transacoes.csv
```

CSV columns: `data` (AAAA-MM-DD), `tipo` (receita|despesa), `categoria`, `valor`, `descricao` (optional). The `id` column is ignored on import.

---

## Workflow guidelines for agents

1. **Before adding transactions**: run `finctl category list` to confirm the category name and type exist.
2. **Ambiguous category**: if unsure which category to use, list categories first and ask the user to confirm.
3. **Delete**: always use `--force` flag; never omit it, as the CLI will block waiting for interactive input.
4. **Dates**: use ISO format `AAAA-MM-DD` (e.g., `2026-03-15`). Omit `--data` to use today.
5. **Monetary values**: always use dot as decimal separator (e.g., `1500.00`, not `1500,00`).
6. **Errors**: if the CLI returns an error (non-zero exit or error message), report it to the user before retrying.
7. **Session**: if a command fails with an authentication error, ask the user to run `finctl login` and retry.
