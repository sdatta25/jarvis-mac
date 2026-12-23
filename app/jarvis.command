#!/bin/zsh
# Starts JARVIS in Terminal. Jarvis.app opens this file.
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")/.." || exit 1
uv run jarvis.py
exit
