#!/bin/bash
# One-time setup (Mac): refresh WoW Forever stat priorities at login and every 4 hours.
# To remove: launchctl unload ~/Library/LaunchAgents/com.wowforever.statprio.plist && rm that file
cd "$(dirname "$0")"
REPO="$(pwd)"
ADDONS="/Applications/World of Warcraft/_forever_/Interface/AddOns"
if [ ! -d "$ADDONS" ]; then
  read -r -p "Path to your WoW Forever AddOns folder: " ADDONS
  [ -d "$ADDONS" ] || { echo "That folder doesn't exist."; exit 1; }
fi
PY="$(command -v python3)" || { echo "Install Python 3 from python.org first."; exit 1; }
PLIST="$HOME/Library/LaunchAgents/com.wowforever.statprio.plist"
mkdir -p "$(dirname "$PLIST")"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.wowforever.statprio</string>
  <key>ProgramArguments</key><array>
    <string>$PY</string><string>$REPO/tools/statprio.py</string><string>refresh</string>
    <string>--install</string><string>$ADDONS</string>
    <string>--log</string><string>$REPO/refresh.log</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>StartInterval</key><integer>14400</integer>
</dict></plist>
PL
launchctl unload "$PLIST" 2>/dev/null
launchctl load "$PLIST"
echo "Done. Stat priorities now refresh at login and every 4 hours. Log: $REPO/refresh.log"
read -n 1 -s -r -p "Press any key to close"
