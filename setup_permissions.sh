#!/bin/zsh
# Triggers each macOS permission prompt JARVIS needs. Click OK / Allow on every pop-up.
# Run it from Terminal: JARVIS runs inside Terminal, so Terminal is what gets the permissions.
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
echo "\n  JARVIS permission setup: click OK / Allow on every pop-up.\n"

check() {  # name, applescript
  if osascript -e "$2" >/dev/null 2>&1; then echo "  ✅ $1"; else echo "  ⚠️  $1: not allowed yet"; fi
}

if uv run --quiet --python 3.12 --with sounddevice --with numpy python -c \
  "import sounddevice as sd; sd.rec(8000, samplerate=16000, channels=1); sd.wait()" >/dev/null 2>&1
then echo "  ✅ Microphone (if JARVIS can't hear you, check Privacy & Security > Microphone > Terminal)"
else echo "  ⚠️  Microphone: turn on Terminal in Privacy & Security > Microphone"; fi

check "Contacts"      'tell application "Contacts" to count people'
check "Messages"      'tell application "Messages" to count accounts'
check "Mail"          'with timeout of 20 seconds
tell application "Mail" to count accounts
end timeout'
check "Calendar"      'tell application "Calendar" to count calendars'
check "Reminders"     'tell application "Reminders" to count lists'
check "System Events" 'tell application "System Events" to count processes'
[[ -d /Applications/Spotify.app ]] && check "Spotify" 'tell application "Spotify" to player state'

# These two can only be switched on by hand. (Key code 56 is Shift: harmless, but it really tests the permission.)
if osascript -e 'tell application "System Events" to key code 56' >/dev/null 2>&1; then
  echo "  ✅ Accessibility (sending WhatsApp messages)"
else
  echo "  ⚠️  Accessibility: in the window that opens, click +, add Terminal (Applications > Utilities) and switch it on"
  open "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"
  [[ -t 0 ]] && read -r "?     Press Enter when that's done "
fi
if head -c 16 ~/Library/Messages/chat.db >/dev/null 2>&1; then
  echo "  ✅ Full Disk Access (reading texts and notifications)"
else
  echo "  ⚠️  Full Disk Access (optional: only for showing your texts and notifications)."
  echo "     Click +, add Terminal, switch it on, then quit Terminal (⌘Q). Terminal will be able to read all your files."
  open "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles"
fi

echo "\n  Done. For anything marked ⚠️, allow it and run this again."
echo "  Quit Terminal (⌘Q) once before starting JARVIS so new permissions take effect.\n"
