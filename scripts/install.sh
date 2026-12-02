#!/usr/bin/env bash
# install.sh — Instala o finctl e a skill nos agentes de IA (Linux/macOS)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_SRC="$SCRIPT_DIR/../skill/finctl/SKILL.md"
REPO_URL="git+https://github.com/marcosf63/finctl.git"

# ---------------------------------------------------------------------------
# Cores
# ---------------------------------------------------------------------------
BOLD='\033[1m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

step()  { echo -e "\n${BLUE}${BOLD}==> $1${NC}"; }
ok()    { echo -e "  ${GREEN}✓${NC} $1"; }
warn()  { echo -e "  ${YELLOW}!${NC} $1"; }
err()   { echo -e "  ${RED}✗${NC} $1"; }
ask()   { echo -e "\n${BOLD}$1${NC}"; }

# ---------------------------------------------------------------------------
# 1. uv
# ---------------------------------------------------------------------------
install_uv() {
    step "Verificando uv..."
    if command -v uv &>/dev/null; then
        ok "uv já instalado ($(uv --version))"
        return
    fi
    step "Instalando uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    # Adiciona ao PATH da sessão atual
    export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
    if command -v uv &>/dev/null; then
        ok "uv instalado com sucesso"
    else
        warn "uv instalado. Reinicie o terminal ou execute: source ~/.bashrc"
    fi
}

# ---------------------------------------------------------------------------
# 2. finctl como uv tool
# ---------------------------------------------------------------------------
install_finctl() {
    step "Instalando finctl como uv tool..."
    uv tool install "$REPO_URL" --force
    ok "finctl instalado"
    warn "Execute 'finctl register' e 'finctl login' antes de usar."
}

# ---------------------------------------------------------------------------
# 3. Instalar skill em um agente
# ---------------------------------------------------------------------------
install_skill() {
    local dest="$1"
    local agent="$2"
    local dir
    dir="$(dirname "$dest")"
    mkdir -p "$dir"
    cp "$SKILL_SRC" "$dest"
    ok "Skill instalada para $agent → $dest"
}

# ---------------------------------------------------------------------------
# 4. Menu de agentes
# ---------------------------------------------------------------------------
agents_menu() {
    ask "Selecione os agentes de IA para instalar a skill do finctl:"
    echo "  1) Claude Code        (~/.claude/skills/finctl/SKILL.md)"
    echo "  2) Cursor             (~/.cursor/rules/finctl/SKILL.md)"
    echo "  3) Windsurf           (~/.windsurf/memories/finctl/SKILL.md)"
    echo "  4) GitHub Copilot     (~/.github/copilot-instructions/finctl/SKILL.md)"
    echo "  5) Continue.dev       (~/.continue/prompts/finctl/SKILL.md)"
    echo "  6) Aider              (~/.aider/prompts/finctl/SKILL.md)"
    echo "  7) OpenHands/Codex    (~/.openai/skills/finctl/SKILL.md)"
    echo "  8) Caminho customizado"
    echo "  9) Todos os acima"
    echo "  0) Pular"
    echo ""
    read -rp "Escolha (ex: 1 3 ou 9): " choices

    for choice in $choices; do
        case "$choice" in
            1) install_skill "$HOME/.claude/skills/finctl/SKILL.md"              "Claude Code"     ;;
            2) install_skill "$HOME/.cursor/rules/finctl/SKILL.md"             "Cursor"          ;;
            3) install_skill "$HOME/.windsurf/memories/finctl/SKILL.md"        "Windsurf"        ;;
            4) install_skill "$HOME/.github/copilot-instructions/finctl/SKILL.md" "GitHub Copilot"  ;;
            5) install_skill "$HOME/.continue/prompts/finctl/SKILL.md"         "Continue.dev"    ;;
            6) install_skill "$HOME/.aider/prompts/finctl/SKILL.md"            "Aider"           ;;
            7) install_skill "$HOME/.openai/skills/finctl/SKILL.md"            "OpenHands/Codex" ;;
            8)
                read -rp "  Caminho completo para a skill: " custom_path
                if [[ -n "$custom_path" ]]; then
                    install_skill "$custom_path" "agente customizado"
                else
                    err "Caminho vazio. Pulando."
                fi
                ;;
            9)
                install_skill "$HOME/.claude/skills/finctl/SKILL.md"              "Claude Code"
                install_skill "$HOME/.cursor/rules/finctl/SKILL.md"             "Cursor"
                install_skill "$HOME/.windsurf/memories/finctl/SKILL.md"        "Windsurf"
                install_skill "$HOME/.github/copilot-instructions/finctl/SKILL.md" "GitHub Copilot"
                install_skill "$HOME/.continue/prompts/finctl/SKILL.md"         "Continue.dev"
                install_skill "$HOME/.aider/prompts/finctl/SKILL.md"            "Aider"
                install_skill "$HOME/.openai/skills/finctl/SKILL.md"            "OpenHands/Codex"
                ;;
            0) warn "Instalação da skill ignorada." ;;
            *) err "Opção inválida: $choice" ;;
        esac
    done
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
main() {
    echo ""
    echo -e "${BOLD}╔══════════════════════════════╗${NC}"
    echo -e "${BOLD}║   finctl — instalador        ║${NC}"
    echo -e "${BOLD}╚══════════════════════════════╝${NC}"

    install_uv
    install_finctl
    agents_menu

    echo ""
    echo -e "${GREEN}${BOLD}Instalação concluída!${NC}"
    echo -e "  Execute ${BOLD}finctl --help${NC} para começar."
    echo ""
}

main
