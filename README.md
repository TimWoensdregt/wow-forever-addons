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

### Automatic refresh (set up once)

Addons can't reach the internet or start programs, so the refresh runs on your PC
in the background instead, and the addon reports on it when you enter a raid.

1. Install Python 3 (https://www.python.org/downloads/, tick "Add python.exe to PATH").
2. Windows: double-click `setup-autorefresh.bat`. Mac: double-click `setup-autorefresh.command`.
   It finds your AddOns folder (or asks once), then refreshes at login and every 4 hours.
3. That's it. The game loads the newest data whenever you log in or `/reload`.
   When you enter a raid, the addon prints the data date, and warns if it's more than
   7 days old or some specs couldn't be refreshed. Details are in `refresh.log`.

Manual refresh any time: `refresh.bat` / `refresh.command`, or
`python tools/statprio.py refresh --install "<AddOns folder>"`.
Specs whose page can't be read keep their previous data.

To turn it off on Windows, open PowerShell and run
`Unregister-ScheduledTask -TaskName "WoW Forever Stat Priority Refresh"`.

Data files: `data/statprio/raw.json` (scraped text, edit by hand if needed) and
`data/statprio/statprio.json` (normalized). After editing raw.json, run
`python tools/statprio.py build`.
