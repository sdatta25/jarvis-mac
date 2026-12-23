#!/bin/zsh
# Sets up JARVIS on this Mac: installs uv, saves your keys to .env, downloads the parts it needs, builds Jarvis.app.
# Safe to run again: it never overwrites keys or data you already have.
set -e
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

echo "\n  J.A.R.V.I.S. setup\n"
[[ "$(uname)" == "Darwin" ]] || { echo "  JARVIS only works on a Mac."; exit 1; }

if ! command -v uv >/dev/null; then
  echo "  Installing uv (runs JARVIS and its Python)..."
  if command -v brew >/dev/null; then brew install uv; else curl -LsSf https://astral.sh/uv/install.sh | sh; fi
fi
echo "  ✅ uv"

[[ -f .env ]] || cp .env.example .env
chmod 600 .env

has() { grep -q "^$1=..*" .env; }
save() {  # name value: replaces the line in .env without showing the value
  KEY="$1" VALUE="$2" /usr/bin/perl -i -pe 's/^\Q$ENV{KEY}\E=.*/$ENV{KEY}=$ENV{VALUE}/' .env
}
ask() {  # name, question, hidden?
  has "$1" && { echo "  ✅ $1 is already set"; return 0; }
  [[ -t 0 ]] || return 0
  local value
  if [[ -n "$3" ]]; then read -rs "value?  $2: "; echo; else read -r "value?  $2: "; fi
  value="${value//[[:space:]]/}"
  [[ -n "$value" ]] && save "$1" "$value"
  return 0
}

echo "\n  Gemini key (required, free): https://aistudio.google.com/apikey"
ask GEMINI_API_KEY "Paste it here (it stays hidden), then press Enter" hidden
echo "\n  Fish Audio key (optional, for a better voice): https://fish.audio > Developer > API Keys"
ask FISH_API_KEY "Paste it here, or press Enter to use the Mac's own voice" hidden
has FISH_API_KEY && ask FISH_VOICE_ID "Fish voice link or ID (press Enter for the default voice)"

[[ -f hud_data.json ]] || cp hud_data.example.json hud_data.json

echo "\n  Downloading what JARVIS needs (about a minute the first time)..."
uv sync --quiet --script jarvis.py
echo "  ✅ Dependencies"
zsh app/build_app.sh

has GEMINI_API_KEY || echo "\n  ⚠️  Add your Gemini key to the .env file in this folder before you start JARVIS."
echo "\n  Next:"
echo "    1. ./setup_permissions.sh      (click Allow on each pop-up)"
echo "    2. Open Jarvis from Spotlight  (⌘Space, type Jarvis)\n"
