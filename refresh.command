#!/bin/bash
# Refresh Wowhead stat priorities and install them into WoW Forever.
ADDONS="/Applications/World of Warcraft/_forever_/Interface/AddOns"
cd "$(dirname "$0")"
python3 tools/statprio.py refresh --install "$ADDONS"
echo "Done. Type /reload in game."
read -n 1 -s -r -p "Press any key to close"
