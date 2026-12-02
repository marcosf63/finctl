# install.ps1 — Instala o finctl e a skill nos agentes de IA (Windows)
# Executar com: powershell -ExecutionPolicy Bypass -File install.ps1

$ErrorActionPreference = "Stop"

$ScriptDir  = Split-Path -Parent $MyInvocation.MyCommand.Path
$SkillSrc   = Join-Path $ScriptDir "..\skill\finctl\SKILL.md"
$RepoUrl    = "git+https://github.com/marcosf63/finctl.git"

# ---------------------------------------------------------------------------
# Helpers de output
# ---------------------------------------------------------------------------
function Step  { param($msg) Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Ok    { param($msg) Write-Host "  v $msg"  -ForegroundColor Green }
function Warn  { param($msg) Write-Host "  ! $msg"  -ForegroundColor Yellow }
function Err   { param($msg) Write-Host "  x $msg"  -ForegroundColor Red }

# ---------------------------------------------------------------------------
# 1. uv
# ---------------------------------------------------------------------------
function Install-Uv {
    Step "Verificando uv..."
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        $ver = (uv --version)
        Ok "uv ja instalado ($ver)"
        return
    }
    Step "Instalando uv..."
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    # Atualiza PATH da sessão atual
    $env:PATH = "$env:USERPROFILE\.local\bin;$env:USERPROFILE\.cargo\bin;$env:PATH"
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        Ok "uv instalado com sucesso"
    } else {
        Warn "uv instalado. Reinicie o terminal para aplicar o PATH."
    }
}

# ---------------------------------------------------------------------------
# 2. finctl como uv tool
# ---------------------------------------------------------------------------
function Install-Finctl {
    Step "Instalando finctl como uv tool..."
    uv tool install $RepoUrl --force
    Ok "finctl instalado"
    Warn "Execute 'finctl register' e 'finctl login' antes de usar."
}

# ---------------------------------------------------------------------------
# 3. Instalar skill em um agente
# ---------------------------------------------------------------------------
function Install-Skill {
    param(
        [string]$Dest,
        [string]$Agent
    )
    $dir = Split-Path -Parent $Dest
    if (-not (Test-Path $dir)) {
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
    }
    Copy-Item -Path $SkillSrc -Destination $Dest -Force
    Ok "Skill instalada para $Agent -> $Dest"
}

# ---------------------------------------------------------------------------
# 4. Menu de agentes
# ---------------------------------------------------------------------------
function Select-Agents {
    $home = $env:USERPROFILE

    Write-Host "`nSelecione os agentes de IA para instalar a skill do finctl:" -ForegroundColor White
    Write-Host "  1) Claude Code        ($home\.claude\skills\finctl\SKILL.md)"
    Write-Host "  2) Cursor             ($home\.cursor\rules\finctl\SKILL.md)"
    Write-Host "  3) Windsurf           ($home\.windsurf\memories\finctl\SKILL.md)"
    Write-Host "  4) GitHub Copilot     ($home\.github\copilot-instructions\finctl\SKILL.md)"
    Write-Host "  5) Continue.dev       ($home\.continue\prompts\finctl\SKILL.md)"
    Write-Host "  6) Aider              ($home\.aider\prompts\finctl\SKILL.md)"
    Write-Host "  7) OpenHands/Codex    ($home\.openai\skills\finctl\SKILL.md)"
    Write-Host "  8) Caminho customizado"
    Write-Host "  9) Todos os acima"
    Write-Host "  0) Pular"
    Write-Host ""

    $input = Read-Host "Escolha (ex: 1 3 ou 9)"
    $choices = $input -split '\s+'

    foreach ($choice in $choices) {
        switch ($choice) {
            "1" { Install-Skill "$home\.claude\skills\finctl\SKILL.md"                    "Claude Code"     }
            "2" { Install-Skill "$home\.cursor\rules\finctl\SKILL.md"                  "Cursor"          }
            "3" { Install-Skill "$home\.windsurf\memories\finctl\SKILL.md"             "Windsurf"        }
            "4" { Install-Skill "$home\.github\copilot-instructions\finctl\SKILL.md"   "GitHub Copilot"  }
            "5" { Install-Skill "$home\.continue\prompts\finctl\SKILL.md"              "Continue.dev"    }
            "6" { Install-Skill "$home\.aider\prompts\finctl\SKILL.md"                 "Aider"           }
            "7" { Install-Skill "$home\.openai\skills\finctl\SKILL.md"                 "OpenHands/Codex" }
            "8" {
                $customPath = Read-Host "  Caminho completo para a skill"
                if ($customPath) {
                    Install-Skill $customPath "agente customizado"
                } else {
                    Err "Caminho vazio. Pulando."
                }
            }
            "9" {
                Install-Skill "$home\.claude\skills\finctl\SKILL.md"                    "Claude Code"
                Install-Skill "$home\.cursor\rules\finctl\SKILL.md"                  "Cursor"
                Install-Skill "$home\.windsurf\memories\finctl\SKILL.md"             "Windsurf"
                Install-Skill "$home\.github\copilot-instructions\finctl\SKILL.md"   "GitHub Copilot"
                Install-Skill "$home\.continue\prompts\finctl\SKILL.md"              "Continue.dev"
                Install-Skill "$home\.aider\prompts\finctl\SKILL.md"                 "Aider"
                Install-Skill "$home\.openai\skills\finctl\SKILL.md"                 "OpenHands/Codex"
            }
            "0" { Warn "Instalacao da skill ignorada." }
            default { Err "Opcao invalida: $choice" }
        }
    }
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
Write-Host ""
Write-Host "╔══════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║   finctl — instalador        ║" -ForegroundColor Cyan
Write-Host "╚══════════════════════════════╝" -ForegroundColor Cyan

Install-Uv
Install-Finctl
Select-Agents

Write-Host ""
Write-Host "Instalacao concluida!" -ForegroundColor Green
Write-Host "  Execute 'finctl --help' para comecar."
Write-Host ""
