#!/bin/bash
#
# Stops Corebot and removes its LaunchAgent. Your data in data/ is kept.

set -euo pipefail

readonly LABEL='com.corebot.server'

main() {
  if launchctl bootout "gui/$(id -u)/${LABEL}" 2>/dev/null; then
    echo "stopped ${LABEL}"
  else
    echo "${LABEL} was not running"
  fi
  rm -f "${HOME}/Library/LaunchAgents/${LABEL}.plist"
  echo 'removed LaunchAgent'
}

main "$@"
