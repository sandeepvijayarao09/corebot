#!/bin/sh
# Builds "Corebot Bubble.app" in ~/Applications, so you can open it from
# Spotlight, Launchpad or Finder. It doesn't start at login; it runs only when
# you open it. macOS asks "Corebot Bubble" for the microphone and speech
# recognition the first time you call.
#
# The app runs the code in this folder, so later changes here apply the next
# time you open it. Run this again only if you move the folder.
set -e
here="$(cd "$(dirname "$0")" && pwd)"
electron="$here/node_modules/electron/dist/Electron.app"
[ -d "$electron" ] || { echo "Run 'npm install' in $here first."; exit 1; }
"$here/listen/build.sh"

app="$HOME/Applications/Corebot Bubble.app"
pkill -f "$app/Contents/MacOS/" 2>/dev/null || true
rm -rf "$app"
mkdir -p "$HOME/Applications"
cp -cR "$electron" "$app" 2>/dev/null || cp -R "$electron" "$app"  # -c: instant copy on APFS

plist="$app/Contents/Info.plist"
set_key() { plutil -replace "$1" -string "$2" "$plist"; }
set_key CFBundleName "Corebot Bubble"
set_key CFBundleDisplayName "Corebot Bubble"
set_key CFBundleIdentifier "com.corebot.bubble"
set_key NSMicrophoneUsageDescription "Corebot listens to you during a call."
set_key NSSpeechRecognitionUsageDescription "Corebot turns what you say into text during a call."
plutil -replace LSUIElement -bool true "$plist"

# Electron runs Resources/app; this just loads the code in this folder.
mkdir -p "$app/Contents/Resources/app"
cat > "$app/Contents/Resources/app/package.json" <<JSON
{ "name": "corebot-bubble", "productName": "Corebot Bubble", "main": "main.js" }
JSON
cat > "$app/Contents/Resources/app/main.js" <<JS
require("$here/main.js");
JS

codesign --force --deep --sign - "$app" 2>/dev/null
echo "Installed: $app"
