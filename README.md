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

### Install

Copy `addons/ForeverStatPriority` into
`<World of Warcraft>/_forever_/Interface/AddOns/`.

### Refresh before raid

Addons can't reach the internet, so the data is refreshed outside the game.
Needs Python 3 (https://www.python.org/downloads/, tick "Add to PATH" on Windows).

1. Close WoW or stay at the login screen (or just /reload afterwards).
2. Windows: double-click `refresh.bat`. Mac: double-click `refresh.command`.
   Both scrape Wowhead, rebuild the data and copy the addon into your AddOns folder.
   Edit the `ADDONS` path at the top of the script once if your game isn't in the
   default location.
3. `/reload` in game.

Manual: `python tools/statprio.py refresh --install "<AddOns folder>"`.
Specs whose page can't be read keep their previous data, and the script says which.

Data files: `data/statprio/raw.json` (scraped text, edit by hand if needed) and
`data/statprio/statprio.json` (normalized). After editing raw.json, run
`python tools/statprio.py build`.
