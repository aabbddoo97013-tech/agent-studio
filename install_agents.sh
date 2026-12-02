#!/usr/bin/env bash
# Install the external agents/CLIs that Agent Studio can integrate with (on YOUR machine — none are required
# for the app itself).  Usage:  ./install_agents.sh            → list what is available
#                                ./install_agents.sh t3code   → install one
#                                ./install_agents.sh all      → install everything that has an installer
set -euo pipefail

list() {
  cat <<'EOF'
coding agents / orchestrators
  t3code          control Claude Code / Codex from any device      curl -fsSL https://t3.codes/install.sh | sh
  orca            desktop app: run a fleet of bots                 brew install --cask stablyai/orca/orca   (macOS)
  magpie          local gateway pooling your subscriptions         curl -fsSL https://usemagpie.ai/install.sh | sh
  claude-mem      persistent memory for agents (MCP)               npx claude-mem install
  plannotator     review/annotate agent plans                      curl -fsSL https://plannotator.ai/install.sh | bash
  deeptutor       personalised tutoring (web app + CLI)            pip install -U "deeptutor[full]"
browser / media
  agent-browser   browser automation CLI for agents                 npm install -g agent-browser && agent-browser install
  ffmpeg          video/audio processing (used by ffmpeg-skill)    apt install ffmpeg | brew install ffmpeg
  comfyui         node UI that runs ALL the open image/video models git clone https://github.com/comfyanonymous/ComfyUI
  cli-hub         CLI-Anything package manager (150+ agent-native CLIs) pip install cli-anything-hub
skills (markdown only — already vendored in ./skills; these commands install them into Claude Code/Codex)
  superpowers     npx skills add obra/superpowers
  impeccable      npx skills add pbakaus/impeccable
  hyperframes     npx skills add heygen-com/hyperframes
EOF
}

install_one() {
  case "$1" in
    t3code)         curl -fsSL https://t3.codes/install.sh | sh ;;
    orca)           brew install --cask stablyai/orca/orca ;;
    magpie)         curl -fsSL https://usemagpie.ai/install.sh | sh ;;
    claude-mem)     npx -y claude-mem install ;;
    plannotator)    curl -fsSL https://plannotator.ai/install.sh | bash ;;
    deeptutor)      python -m pip install -U "deeptutor[full]" ;;
    agent-browser)  npm install -g agent-browser && agent-browser install ;;
    ffmpeg)         if command -v apt >/dev/null; then sudo apt install -y ffmpeg; else brew install ffmpeg; fi ;;
    comfyui)        git clone https://github.com/comfyanonymous/ComfyUI && cd ComfyUI && pip install -r requirements.txt ;;
    cli-hub)        pip install cli-anything-hub ;;
    superpowers)    npx -y skills add obra/superpowers ;;
    impeccable)     npx -y skills add pbakaus/impeccable ;;
    hyperframes)    npx -y skills add heygen-com/hyperframes ;;
    all)            for t in t3code magpie claude-mem deeptutor agent-browser cli-hub; do install_one "$t" || echo "skipped $t"; done ;;
    *)              echo "unknown: $1"; list; exit 1 ;;
  esac
}

case "${1:-list}" in
  list) list ;;
  *)    install_one "$1" ;;
esac
