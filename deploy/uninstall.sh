#!/bin/bash
# Stop Corebot and remove its LaunchAgent. Your data in corebot/data/ is kept.
set -euo pipefail
LABEL="com.corebot.server"
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null && echo "stopped $LABEL" || echo "$LABEL was not running"
rm -f "$HOME/Library/LaunchAgents/$LABEL.plist" && echo "removed LaunchAgent"
