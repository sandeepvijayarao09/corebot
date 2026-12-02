#!/bin/bash
# Install Corebot as a macOS LaunchAgent: starts at login, restarts if it crashes,
# serves the chat page on http://127.0.0.1:8787 (this Mac only).
set -euo pipefail

LABEL="com.corebot.server"
PORT=8787
DIR="$(cd "$(dirname "$0")/.." && pwd)"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
UV="$(command -v uv || true)"
CLAUDE="$(command -v claude || true)"

[ -n "$UV" ] || { echo "uv not found; install it first (brew install uv)"; exit 1; }
[ -n "$CLAUDE" ] || { echo "claude CLI not found; install Claude Code first"; exit 1; }
claude auth status 2>/dev/null | grep -q '"loggedIn": true' || {
  echo "claude CLI isn't signed in; run: claude auth login --claudeai"; exit 1; }

mkdir -p "$DIR/data" "$HOME/Library/LaunchAgents"
# launchd starts with a bare PATH, so hand it the directories uv and claude live in.
AGENT_PATH="$(dirname "$UV"):$(dirname "$CLAUDE"):/usr/bin:/bin:/usr/sbin:/sbin"

cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>$UV</string><string>run</string><string>--project</string><string>$DIR</string>
    <string>--python</string><string>3.12</string>
    <string>python</string><string>-m</string><string>corebot</string><string>serve</string>
  </array>
  <key>WorkingDirectory</key><string>$DIR</string>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key><string>$AGENT_PATH</string>
    <key>PYTHONUNBUFFERED</key><string>1</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>10</integer>
  <key>StandardOutPath</key><string>$DIR/data/server.log</string>
  <key>StandardErrorPath</key><string>$DIR/data/server.log</string>
</dict>
</plist>
PL

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null && sleep 2 || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"

for _ in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
    echo "Corebot is running: http://127.0.0.1:$PORT"
    echo "logs: $DIR/data/server.log    stop/remove: deploy/uninstall.sh"
    exit 0
  fi
  sleep 1
done
echo "Service installed but not answering yet; check $DIR/data/server.log"
exit 1
