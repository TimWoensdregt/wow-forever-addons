#!/bin/bash
# Publish whatever is in data/statprio/raw.json: rebuild outputs, commit, tag, push,
# and upload a new addon version to CurseForge.
# Wowhead blocks plain HTTP clients from cloud machines, so the weekly Claude scheduled
# task reads the pages with its web fetch tool, updates raw.json, then runs this.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 tools/statprio.py build
version=$(date -u +%Y.%m.%d.%H%M)
changed=$(git diff --name-only -- data/statprio/raw.json | wc -l)
git add data addons
git -c user.name="Claude" -c user.email="noreply@anthropic.com" \
  commit -q -m "Refresh stat priorities" || echo "No data changes"
git tag "v$version"
git push -q origin HEAD --tags
python3 tools/release.py --version "$version" --changelog "${1:-Stat priorities refreshed from Wowhead.}"
echo "SUMMARY: published version $version (raw.json changed: $changed)"
