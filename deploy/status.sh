#!/bin/bash
#
# Shows whether Corebot is running: the launchd state, a health check and the
# last lines of its log.

set -uo pipefail

readonly LABEL='com.corebot.server'
readonly PORT=8787
DIR="$(cd "$(dirname "$0")/.." && pwd)"
readonly DIR

main() {
  launchctl print "gui/$(id -u)/${LABEL}" 2>/dev/null \
    | grep -E 'state =|pid =|last exit' \
    || echo 'not installed'
  if curl -fsS "http://127.0.0.1:${PORT}/health"; then
    echo
  else
    echo 'health check failed'
  fi
  tail -n 5 "${DIR}/data/server.log" 2>/dev/null || true
}

main "$@"
