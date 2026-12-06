#!/bin/bash
#
# Builds "Corebot Bubble.app" in ~/Applications, so you can open it from
# Spotlight, Launchpad or Finder. It doesn't start at login; it runs only when
# you open it. macOS asks "Corebot Bubble" for the microphone and speech
# recognition the first time you call.
#
# The app runs the code in this folder, so later changes here apply the next
# time you open it. Run this again only if you move the folder.

set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
readonly HERE
readonly ELECTRON="${HERE}/node_modules/electron/dist/Electron.app"
readonly APP="${HOME}/Applications/Corebot Bubble.app"
readonly PLIST="${APP}/Contents/Info.plist"

#######################################
# Sets a string key in the app's Info.plist.
# Arguments:
#   Key.
#   Value.
#######################################
set_key() {
  plutil -replace "$1" -string "$2" "${PLIST}"
}

main() {
  if [[ ! -d "${ELECTRON}" ]]; then
    echo "Run 'npm install' in ${HERE} first." >&2
    exit 1
  fi
  "${HERE}/listen/build.sh"

  pkill -f "${APP}/Contents/MacOS/" 2>/dev/null || true
  rm -rf "${APP}"
  mkdir -p "${HOME}/Applications"
  # -c makes an instant copy on APFS.
  cp -cR "${ELECTRON}" "${APP}" 2>/dev/null || cp -R "${ELECTRON}" "${APP}"

  set_key CFBundleName 'Corebot Bubble'
  set_key CFBundleDisplayName 'Corebot Bubble'
  set_key CFBundleIdentifier 'com.corebot.bubble'
  set_key NSMicrophoneUsageDescription \
    'Corebot listens to you during a call.'
  set_key NSSpeechRecognitionUsageDescription \
    'Corebot turns what you say into text during a call.'
  plutil -replace LSUIElement -bool true "${PLIST}"

  # Electron runs Resources/app; this just loads the code in this folder.
  local stub="${APP}/Contents/Resources/app"
  mkdir -p "${stub}"
  cat >"${stub}/package.json" <<JSON
{ "name": "corebot-bubble", "productName": "Corebot Bubble", "main": "main.js" }
JSON
  echo "require('${HERE}/main.js');" >"${stub}/main.js"

  codesign --force --deep --sign - "${APP}" 2>/dev/null
  echo "Installed: ${APP}"
}

main "$@"
