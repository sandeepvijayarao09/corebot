#!/bin/bash
# Is Corebot running? Shows launchd state, health check and the last log lines.
PORT=8787
DIR="$(cd "$(dirname "$0")/.." && pwd)"
launchctl print "gui/$(id -u)/com.corebot.server" 2>/dev/null | grep -E "state =|pid =|last exit" || echo "not installed"
curl -fsS "http://127.0.0.1:$PORT/health" && echo || echo "health check failed"
tail -n 5 "$DIR/data/server.log" 2>/dev/null
