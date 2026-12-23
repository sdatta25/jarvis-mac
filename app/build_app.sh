#!/bin/zsh
# Builds Jarvis.app for this folder and puts it in ~/Applications.
# Run it again if you move the jarvis folder.
set -e
cd "$(dirname "$0")/.."
root="$PWD"
out="${1:-$HOME/Applications}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

escaped="${root//\\/\\\\}"; escaped="${escaped//\"/\\\"}"
JDIR="$escaped" /usr/bin/perl -pe 's/__JARVIS_DIR__/$ENV{JDIR}/' app/Jarvis.applescript > "$tmp/Jarvis.applescript"
/usr/bin/osacompile -s -o "$tmp/Jarvis.app" "$tmp/Jarvis.applescript" 2>/dev/null
cp app/Jarvis.icns "$tmp/Jarvis.app/Contents/Resources/applet.icns"
plist="$tmp/Jarvis.app/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Set :CFBundleIdentifier com.jarvis.assistant" "$plist" 2>/dev/null \
  || /usr/libexec/PlistBuddy -c "Add :CFBundleIdentifier string com.jarvis.assistant" "$plist"
/usr/bin/codesign --force -s - "$tmp/Jarvis.app" 2>/dev/null

mkdir -p "$out"
rm -rf "$out/Jarvis.app"
cp -R "$tmp/Jarvis.app" "$out/"
echo "  ✅ Built $out/Jarvis.app"
