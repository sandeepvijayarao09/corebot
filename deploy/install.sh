#!/bin/bash
#
# Installs Corebot as a macOS LaunchAgent: it starts at login, restarts if it
# crashes and serves the chat page on http://127.0.0.1:8787 (this Mac only).

set -euo pipefail

readonly LABEL='com.corebot.server'
readonly PORT=8787
DIR="$(cd "$(dirname "$0")/.." && pwd)"
readonly DIR
readonly PLIST="${HOME}/Library/LaunchAgents/${LABEL}.plist"

#######################################
# Prints an error to stderr.
# Arguments:
#   The message.
#######################################
err() {
  echo "$*" >&2
}

#######################################
# Writes the LaunchAgent plist.
# Arguments:
#   Path to uv.
#   PATH for the agent: launchd starts with a bare one.
#######################################
write_plist() {
  local uv="$1"
  local agent_path="$2"
  cat >"${PLIST}" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>${LABEL}</string>
  <key>ProgramArguments</key>
  <array>
    <string>${uv}</string><string>run</string><string>--project</string><string>${DIR}</string>
    <string>--python</string><string>3.12</string>
    <string>python</string><string>-m</string><string>corebot</string><string>serve</string>
  </array>
  <key>WorkingDirectory</key><string>${DIR}</string>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key><string>${agent_path}</string>
    <key>PYTHONUNBUFFERED</key><string>1</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>10</integer>
  <key>StandardOutPath</key><string>${DIR}/data/server.log</string>
  <key>StandardErrorPath</key><string>${DIR}/data/server.log</string>
</dict>
</plist>
PLIST
}

main() {
  local uv
  local claude
  uv="$(command -v uv || true)"
  claude="$(command -v claude || true)"
  if [[ -z "${uv}" ]]; then
    err 'uv not found; install it first (brew install uv)'
    exit 1
  fi
  if [[ -z "${claude}" ]]; then
    err 'claude CLI not found; install Claude Code first'
    exit 1
  fi
  local status
  status="$(claude auth status 2>/dev/null || true)"
  if [[ "${status}" != *'"loggedIn": true'* ]]; then
    err "claude CLI isn't signed in; run: claude auth login --claudeai"
    exit 1
  fi

  mkdir -p "${DIR}/data" "${HOME}/Library/LaunchAgents"
  write_plist "${uv}" \
    "$(dirname "${uv}"):$(dirname "${claude}"):/usr/bin:/bin:/usr/sbin:/sbin"

  local domain
  domain="gui/$(id -u)"
  if launchctl bootout "${domain}/${LABEL}" 2>/dev/null; then
    sleep 2
  fi
  launchctl bootstrap "${domain}" "${PLIST}"

  local i
  for i in $(seq 1 30); do
    if curl -fsS "http://127.0.0.1:${PORT}/health" >/dev/null 2>&1; then
      echo "Corebot is running: http://127.0.0.1:${PORT}"
      echo "logs: ${DIR}/data/server.log    stop/remove: deploy/uninstall.sh"
      exit 0
    fi
    sleep 1
  done
  err "Service installed but not answering after ${i} seconds; check ${DIR}/data/server.log"
  exit 1
}

main "$@"
