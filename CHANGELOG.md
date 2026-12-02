# Changelog

Todas as mudanças notáveis neste projeto são documentadas aqui.

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/),
seguindo [Semantic Versioning](https://semver.org/lang/pt-BR/).

---

## [1.6.0] - 2026-12-02

### Corrigido
- Destino da skill padronizado para `finctl/SKILL.md` em todos os agentes nos scripts `install.sh` e `install.ps1` (antes apenas Claude Code usava o formato de diretório)

---

## [1.5.0] - 2026-12-02

### Alterado
- Skill reorganizada para `skill/finctl/SKILL.md` (estrutura padrão com diretório nomeado e arquivo `SKILL.md`)
- Scripts `install.sh` e `install.ps1` atualizados para o novo caminho

---

## [1.4.0] - 2026-12-02

### Adicionado
- `CLAUDE.md` atualizado com seção de scripts de instalação e tabela de agentes suportados

---

## [1.3.0] - 2026-12-02

### Adicionado
- `CLAUDE.md` atualizado com seção de scripts de instalação e tabela de agentes suportados

---

## [1.2.0] - 2026-12-02

### Adicionado
- `scripts/install.sh` — instalador automático para Linux/macOS: instala uv, finctl como uv tool e a skill nos agentes de IA selecionados pelo usuário
- `scripts/install.ps1` — instalador automático para Windows (PowerShell): mesma funcionalidade
- Agentes suportados: Claude Code, Cursor, Windsurf, GitHub Copilot, Continue.dev, Aider, OpenHands/Codex e caminho customizado
- README atualizado com instruções de instalação automática

---

## [1.1.0] - 2026-12-02

### Adicionado
- Seção `## Skill para agentes de IA` no `CLAUDE.md` documentando `skill/finctl.md`

---

## [1.0.0] - 2026-12-02

### Adicionado
- `skill/finctl.md`: skill para agentes de IA operarem o `finctl` via CLI — documenta todos os comandos, sintaxe exata, regras de uso e diretrizes de comportamento para agentes

---

## [0.9.0] - 2026-12-02

### Alterado
- Instalação via `uv tool install` — `finctl` agora é uma uv tool e fica disponível globalmente sem ativar ambiente virtual
- README atualizado com instruções de instalação como uv tool

---

## [0.8.0] - 2026-12-02

### Adicionado
- `CLAUDE.md` com guia de arquitetura, comandos de desenvolvimento, padrão de isolamento de testes e instrução de manutenção de README e CHANGELOG

---

## [0.7.0] - 2026-12-02

### Adicionado
- 21 testes para o comando `finctl balance` (174 testes no total)

---

## [0.6.0] - 2026-12-02

### Alterado
- `finctl report` unificado: subcomandos `mes`, `ano` e `categorias` substituídos por opções `--mes`, `--ano` e `--categorias` no mesmo comando
  - Antes: `finctl report mes --mes 12 --ano 2026`
  - Depois: `finctl report --mes 12 --ano 2026`

### Adicionado
- Comando `finctl balance` para exibir saldo atual (receitas − despesas)
  - `--ano` para filtrar por ano
  - `--detalhe` para breakdown mês a mês (requer `--ano`)
- README atualizado com seções de `report` e `balance`

---

## [0.5.0] - 2026-12-02

### Adicionado
- Comando `finctl edit <id>` para editar transações existentes
  - `--valor` para novo valor
  - `--categoria` para nova categoria (deve ser compatível com o tipo da transação)
  - `--desc` para nova descrição
  - `--data` para nova data
- 25 testes para o comando `edit`
- README documenta o comando `edit`

---

## [0.4.0] - 2026-12-02

### Adicionado
- 97 testes cobrindo todos os comandos: `auth`, `category`, `transaction` e `report`
- Dependência de desenvolvimento: `pytest>=9.2.0`

---

## [0.3.0] - 2026-12-02

### Adicionado
- Comando `finctl import <arquivo>` para importar transações de um CSV
  - `--dry-run` para validar sem gravar no banco
  - Valida data, tipo, categoria, valor e compatibilidade de tipo/categoria
  - Importa linhas válidas mesmo quando há erros em outras
- 31 testes para os comandos `export` e `import`
- README documenta o comando `import`

---

## [0.2.0] - 2026-12-02

### Adicionado
- Comando `finctl export` para exportar transações para CSV
  - `--saida` / `-o` para salvar em arquivo (padrão: stdout)
  - Filtros: `--mes`, `--ano`, `--tipo`, `--categoria`
  - Colunas geradas: `id`, `data`, `tipo`, `categoria`, `valor`, `descricao`
- README com documentação completa em português

### Alterado
- `__version__` lida dinamicamente via `importlib.metadata` — `pyproject.toml` é a única fonte da verdade para a versão

---

## [0.1.0] - 2026-12-02

### Adicionado
- Autenticação com `finctl register`, `finctl login`, `finctl logout`
  - Senhas armazenadas com hash bcrypt
  - Sessão salva em `~/.finctl/session.json`
- Categorias com `finctl category add` e `finctl category list`
  - 8 categorias padrão criadas automaticamente no registro
- Transações com `finctl add receita`, `finctl add despesa`, `finctl list` e `finctl delete`
  - Filtros por mês, ano, tipo e categoria
- Relatórios com `finctl report`
  - Relatório mensal com breakdown por categoria
  - Relatório anual mês a mês
  - Relatório por categoria com barra visual de percentual
- Banco de dados SQLite local em `~/.finctl/data.db`
- Valores formatados em Real brasileiro (R$ 1.234,56)

[1.6.0]: https://github.com/marcosf63/finctl/compare/v1.5.0...v1.6.0
[1.5.0]: https://github.com/marcosf63/finctl/compare/v1.4.0...v1.5.0
[1.4.0]: https://github.com/marcosf63/finctl/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/marcosf63/finctl/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/marcosf63/finctl/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/marcosf63/finctl/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/marcosf63/finctl/compare/v0.9.0...v1.0.0
[0.9.0]: https://github.com/marcosf63/finctl/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/marcosf63/finctl/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/marcosf63/finctl/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/marcosf63/finctl/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/marcosf63/finctl/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/marcosf63/finctl/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/marcosf63/finctl/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/marcosf63/finctl/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/marcosf63/finctl/releases/tag/v0.1.0
