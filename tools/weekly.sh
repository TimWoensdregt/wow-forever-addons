#!/bin/bash
# Weekly refresh + publish, run by a Claude scheduled task in the "wow-forever-addons"
# cloud environment (which can reach www.wowhead.com and wow.curseforge.com).
# Exit codes: 0 published, 2 Wowhead unreadable (nothing changed), other = error.
set -euo pipefail
cd "$(dirname "$0")/.."

counts=$(mktemp)
GITHUB_OUTPUT="$counts" python3 tools/statprio.py refresh
source "$counts"
if [ "${read:-0}" = "0" ]; then
  echo "ERROR: no Wowhead pages could be read; nothing published."
  exit 2
fi

version=$(date -u +%Y.%m.%d.%H%M)
git add data addons
git -c user.name="Claude" -c user.email="noreply@anthropic.com" \
  commit -q -m "Refresh stat priorities ($changed changed, $failed kept older data)" || echo "No data changes"
git tag "v$version"
git push -q origin HEAD --tags

python3 tools/release.py --version "$version" \
  --changelog "Stat priorities refreshed from Wowhead: $changed spec(s) changed, $failed kept older data."
echo "SUMMARY: version $version, read=$read changed=$changed failed=$failed"
