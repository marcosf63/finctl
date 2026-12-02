# finctl

CLI para controle de finanças pessoais no terminal. Gerencie receitas, despesas, categorias e visualize relatórios detalhados direto da linha de comando.

## Funcionalidades

- Registro e autenticação de usuários com senha criptografada (bcrypt)
- Gerenciamento de categorias personalizadas (receita e despesa)
- Categorias padrão pré-configuradas para cada novo usuário
- Adicionar receitas e despesas com categoria, descrição e data
- Listagem de transações com filtros por mês, ano, tipo e categoria
- Relatório mensal com breakdown por categoria e percentuais
- Relatório anual com resumo mês a mês
- Relatório por categoria com barra visual de percentual
- Valores formatados em Real brasileiro (R$)
- Interface rica no terminal com tabelas e painéis coloridos (Rich)

## Stack Tecnológica

| Tecnologia | Uso |
|---|---|
| **Python 3.11+** | Linguagem base |
| **Typer** | Framework CLI |
| **Rich** | Tabelas, painéis e formatação no terminal |
| **SQLite** | Banco de dados local |
| **bcrypt** | Hash de senhas |
| **Pydantic** | Validação de dados |

## Pré-requisitos

- [uv](https://docs.astral.sh/uv/) instalado

## Instalação

### Instalador automático (recomendado)

Instala o uv, o finctl e a skill nos agentes de IA em um único passo:

**Linux/macOS:**
```bash
bash <(curl -fsSL https://raw.githubusercontent.com/marcosf63/finctl/main/scripts/install.sh)
```

Ou clonando o repositório:
```bash
git clone https://github.com/marcosf63/finctl.git
bash finctl/scripts/install.sh
```

**Windows (PowerShell):**
```powershell
git clone https://github.com/marcosf63/finctl.git
powershell -ExecutionPolicy Bypass -File finctl\scripts\install.ps1
```

O instalador pergunta em quais agentes de IA instalar a skill (Claude Code, Cursor, Windsurf, GitHub Copilot, Continue.dev, Aider, OpenHands/Codex).

### Instalação manual

```bash
# Instalar como uv tool
uv tool install git+https://github.com/marcosf63/finctl.git

# Verificar a instalação
finctl --help
```

Após instalar, o comando `finctl` fica disponível globalmente sem necessidade de ativar ambiente virtual.

### Instalação local (para desenvolvimento)

```bash
git clone https://github.com/marcosf63/finctl.git
cd finctl

uv venv && source .venv/bin/activate
uv pip install -e .
uv sync --dev   # instala pytest
```

## Uso

### Autenticação

Antes de usar qualquer comando, é necessário registrar um usuário e fazer login.

**Registrar um novo usuário:**

```bash
finctl register
```

O comando solicita nome de usuário, senha e confirmação de senha de forma interativa.

**Fazer login:**

```bash
finctl login
```

Solicita nome de usuário e senha. A sessão fica ativa até que o logout seja executado.

**Encerrar a sessão:**

```bash
finctl logout
```

> Os comandos de autenticação também estão disponíveis via `finctl auth register`, `finctl auth login` e `finctl auth logout`.

---

### Categorias

**Listar categorias:**

```bash
finctl category list
```

**Adicionar uma nova categoria:**

```bash
finctl category add "Investimentos" receita
finctl category add "Assinaturas" despesa
```

O primeiro argumento é o nome da categoria e o segundo é o tipo (`receita` ou `despesa`).

---

### Transações

**Adicionar uma receita:**

```bash
finctl add receita 5000.00 "Salário"
finctl add receita 1200.00 "Freelance" --desc "Projeto X" --data 2024-03-15
```

**Adicionar uma despesa:**

```bash
finctl add despesa 850.00 "Moradia"
finctl add despesa 42.90 "Alimentação" --desc "Supermercado" --data 2024-03-10
```

| Argumento/Opção | Descrição |
|---|---|
| `valor` | Valor da transação (ex: `1500.00`) |
| `categoria` | Nome da categoria existente |
| `--desc`, `-d` | Descrição opcional da transação |
| `--data` | Data no formato `AAAA-MM-DD` (padrão: hoje) |

**Listar transações:**

```bash
# Listar todas
finctl list

# Filtrar por mês e ano
finctl list --mes 3 --ano 2024

# Filtrar por tipo
finctl list --tipo receita

# Filtrar por categoria
finctl list --categoria "Alimentação"

# Combinar filtros
finctl list --mes 3 --ano 2024 --tipo despesa --categoria "Moradia"
```

| Opção | Descrição |
|---|---|
| `--mes`, `-m` | Filtrar pelo mês (1-12) |
| `--ano`, `-a` | Filtrar pelo ano |
| `--tipo`, `-t` | Filtrar por tipo: `receita` ou `despesa` |
| `--categoria`, `-c` | Filtrar por nome de categoria |

**Remover uma transação:**

```bash
finctl delete 42
finctl delete 42 --force   # Pula a confirmação
```

**Editar uma transação:**

```bash
# Atualizar apenas o valor
finctl edit 42 --valor 1800.00

# Atualizar apenas a categoria
finctl edit 42 --categoria "Freelance"

# Atualizar apenas a descrição
finctl edit 42 --desc "Projeto Y"

# Atualizar apenas a data
finctl edit 42 --data 2024-06-20

# Atualizar vários campos de uma vez
finctl edit 42 --valor 2500.00 --categoria "Freelance" --desc "Projeto Z" --data 2024-06-25
```

Informe apenas os campos que deseja alterar. Ao menos uma opção deve ser fornecida.

| Opção | Descrição |
|---|---|
| `--valor`, `-v` | Novo valor da transação (deve ser positivo) |
| `--categoria`, `-c` | Nova categoria (deve ser compatível com o tipo da transação) |
| `--desc`, `-d` | Nova descrição |
| `--data` | Nova data no formato `AAAA-MM-DD` |

---

### Relatórios

```bash
finctl report                        # mês atual
finctl report --mes 12               # dezembro do ano atual
finctl report --mes 12 --ano 2026    # dezembro de 2026
finctl report --ano 2026             # resumo anual de 2026
finctl report --categorias           # breakdown por categoria (mês atual)
finctl report --mes 12 --categorias  # categorias de dezembro
```

| Opção | Descrição |
|---|---|
| `--mes`, `-m` | Mês (1-12). Padrão: mês atual |
| `--ano`, `-a` | Ano. Sem `--mes` exibe relatório anual |
| `--categorias`, `-c` | Exibir breakdown por categoria |

---

### Saldo

```bash
finctl balance                        # saldo acumulado de todos os tempos
finctl balance --ano 2026             # saldo do ano
finctl balance --ano 2026 --detalhe   # saldo do ano com breakdown mês a mês
```

| Opção | Descrição |
|---|---|
| `--ano`, `-a` | Filtrar por ano. Padrão: todos os tempos |
| `--detalhe`, `-d` | Exibir breakdown mês a mês (requer `--ano`) |

---

### Exportação

**Exportar para CSV:**

```bash
# Saída no terminal (útil para pipes)
finctl export

# Salvar em arquivo
finctl export -o relatorio.csv

# Com filtros
finctl export -o dezembro.csv --mes 12 --ano 2026
finctl export -o despesas.csv --tipo despesa
finctl export -o moradia.csv --categoria "Moradia"
```

| Opção | Descrição |
|---|---|
| `--saida`, `-o` | Caminho do arquivo CSV de saída. Padrão: stdout |
| `--mes`, `-m` | Filtrar pelo mês (1-12) |
| `--ano`, `-a` | Filtrar pelo ano |
| `--tipo`, `-t` | Filtrar por tipo: `receita` ou `despesa` |
| `--categoria`, `-c` | Filtrar por nome de categoria |

O CSV gerado contém as colunas: `id`, `data`, `tipo`, `categoria`, `valor`, `descricao`.

---

### Importação

**Importar de um CSV:**

```bash
# Validar sem gravar (recomendado antes de importar)
finctl import transacoes.csv --dry-run

# Importar de verdade
finctl import transacoes.csv
```

| Argumento/Opção | Descrição |
|---|---|
| `arquivo` | Caminho do arquivo CSV a importar |
| `--dry-run` | Valida todas as linhas sem gravar nada no banco |

O CSV deve conter as colunas: `data` (AAAA-MM-DD), `tipo` (receita|despesa), `categoria`, `valor`, `descricao` (opcional). A coluna `id` é ignorada — útil para reimportar um arquivo gerado pelo `finctl export`.

Linhas com erro (categoria inexistente, data inválida, valor negativo etc.) são exibidas em vermelho com o motivo; as demais são importadas normalmente. O comando retorna código 1 se houver qualquer linha ignorada.

---

### Skill para agentes de IA

O arquivo [`skill/finctl/SKILL.md`](skill/finctl/SKILL.md) descreve todos os comandos, regras de uso e diretrizes para que um agente de IA opere o `finctl` via CLI de forma autônoma e segura.

---

## Armazenamento de Dados

Todos os dados são armazenados localmente no diretório `~/.finctl/`:

```
~/.finctl/
  data.db       # Banco de dados SQLite
  session.json  # Sessão do usuário autenticado
```

## Categorias Padrão

Ao registrar um novo usuário, as seguintes categorias são criadas automaticamente:

| Categoria | Tipo |
|---|---|
| Salário | receita |
| Freelance | receita |
| Alimentação | despesa |
| Moradia | despesa |
| Transporte | despesa |
| Saúde | despesa |
| Lazer | despesa |
| Educação | despesa |

## Versão

```bash
finctl --version
```

Versão atual: **1.6.0**
