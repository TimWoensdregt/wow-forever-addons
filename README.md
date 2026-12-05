# WoW Forever Addons

Addons and data for WoW Forever (client interface 16001).

## Forever Stat Priority

`addons/ForeverStatPriority` is a small addon holding Wowhead's stat priority for all
28 WoW Forever specs. In game, type:

- `/statprio` to list every spec of your class
- `/statprio fury` for one of your own specs
- `/statprio druid feral tank` for any class and spec

Other addons can read it with `ForeverStatPriority.Get("WARRIOR", "Fury")`. Each entry
has the Wowhead text, recognized stat keys (HIT, CRIT, SPELL_POWER, ...), any cap
(for example 8% hit or 440 defense), and a simple starting weight.

### Install and updates

Install **Forever Stat Priority** from CurseForge like any other addon. Nothing else is
needed: there's no setup on your PC.

Addons can't go online, so the data ships inside the addon. A GitHub Actions job
(`.github/workflows/refresh.yml`) scrapes Wowhead every day. When any spec's priority
changed, and at least once a week, it publishes a new version to CurseForge, and the
CurseForge app updates the addon automatically. When you enter a raid, the addon prints
how old its data is and warns if it's more than 10 days old.

### Maintainer setup (once)

1. Create the project on CurseForge (WoW, Forever) and note its numeric project id.
2. Create an API token at https://legacy.curseforge.com/account/api-tokens.
3. In this GitHub repo: Settings > Secrets and variables > Actions:
   - secret `CF_API_TOKEN` = the token
   - variable `CF_PROJECT_ID` = the project id
4. Actions > Refresh stat priorities > Run workflow (tick "force release") to publish the first version.

Local tools: `python tools/statprio.py refresh` (scrape) or `build` (rebuild outputs),
and `python tools/release.py --version X --dry-run` (build the zip into dist/).

Data files: `data/statprio/raw.json` (scraped text, edit by hand if needed) and
`data/statprio/statprio.json` (normalized). After editing raw.json, run
`python tools/statprio.py build`.
