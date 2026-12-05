#!/usr/bin/env python3
"""Stat priority data for WoW Forever, sourced from Wowhead's class guides.

Usage:
  python tools/statprio.py refresh [--install "<WoW>/_forever_/Interface/AddOns"]
      Re-scrape every spec's Wowhead stat priority page, update data/statprio/raw.json,
      then rebuild the outputs. Specs that fail to parse keep their previous data.
  python tools/statprio.py build [--install "<AddOns folder>"]
      Rebuild outputs from raw.json without touching the network.

Outputs:
  data/statprio/statprio.json                 normalized data (stat keys, caps, weights)
  addons/ForeverStatPriority/StatPriority.lua the same data as a Lua table for addons
With --install, the ForeverStatPriority addon folder is copied into your AddOns folder,
so a /reload in game picks up the new data.

Only the Python standard library is used.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import shutil
import sys
import time
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "statprio" / "raw.json"
OUT_JSON = ROOT / "data" / "statprio" / "statprio.json"
ADDON_DIR = ROOT / "addons" / "ForeverStatPriority"
OUT_LUA = ADDON_DIR / "StatPriority.lua"

BASE = "https://www.wowhead.com/forever/guide/classes"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)

# key -> (class token, spec display name, role, url path)
SPECS: dict[str, tuple[str, str, str, str]] = {
    "warrior/arms": ("WARRIOR", "Arms", "dps", "warrior/arms/stat-priority-pve-dps"),
    "warrior/fury": ("WARRIOR", "Fury", "dps", "warrior/fury/stat-priority-pve-dps"),
    "warrior/protection": ("WARRIOR", "Protection", "tank", "warrior/protection/stat-priority-pve-tank"),
    "paladin/holy": ("PALADIN", "Holy", "healer", "paladin/holy/stat-priority-pve-healer"),
    "paladin/protection": ("PALADIN", "Protection", "tank", "paladin/protection/stat-priority-pve-tank"),
    "paladin/retribution": ("PALADIN", "Retribution", "dps", "paladin/retribution/stat-priority-pve-dps"),
    "hunter/beast-mastery": ("HUNTER", "Beast Mastery", "dps", "hunter/beast-mastery/stat-priority-pve-dps"),
    "hunter/marksmanship": ("HUNTER", "Marksmanship", "dps", "hunter/marksmanship/stat-priority-pve-dps"),
    "hunter/survival": ("HUNTER", "Survival", "dps", "hunter/survival/stat-priority-pve-dps"),
    "rogue/assassination": ("ROGUE", "Assassination", "dps", "rogue/assassination/stat-priority-pve-dps"),
    "rogue/combat": ("ROGUE", "Combat", "dps", "rogue/combat/stat-priority-pve-dps"),
    "rogue/subtlety": ("ROGUE", "Subtlety", "dps", "rogue/subtlety/stat-priority-pve-dps"),
    "priest/discipline": ("PRIEST", "Discipline", "healer", "priest/discipline/stat-priority-pve-healer"),
    "priest/holy": ("PRIEST", "Holy", "healer", "priest/holy/stat-priority-pve-healer"),
    "priest/shadow": ("PRIEST", "Shadow", "dps", "priest/shadow/stat-priority-pve-dps"),
    "shaman/elemental": ("SHAMAN", "Elemental", "dps", "shaman/elemental/stat-priority-pve-dps"),
    "shaman/enhancement": ("SHAMAN", "Enhancement", "dps", "shaman/enhancement/stat-priority-pve-dps"),
    "shaman/restoration": ("SHAMAN", "Restoration", "healer", "shaman/restoration/stat-priority-pve-healer"),
    "mage/arcane": ("MAGE", "Arcane", "dps", "mage/arcane/stat-priority-pve-dps"),
    "mage/fire": ("MAGE", "Fire", "dps", "mage/fire/stat-priority-pve-dps"),
    "mage/frost": ("MAGE", "Frost", "dps", "mage/frost/stat-priority-pve-dps"),
    "warlock/affliction": ("WARLOCK", "Affliction", "dps", "warlock/affliction/stat-priority-pve-dps"),
    "warlock/demonology": ("WARLOCK", "Demonology", "dps", "warlock/demonology/stat-priority-pve-dps"),
    "warlock/destruction": ("WARLOCK", "Destruction", "dps", "warlock/destruction/stat-priority-pve-dps"),
    "druid/balance": ("DRUID", "Balance", "dps", "druid/balance/stat-priority-pve-dps"),
    "druid/feral": ("DRUID", "Feral", "dps", "druid/feral/stat-priority-pve-dps"),
    "druid/feral-tank": ("DRUID", "Feral Tank", "tank", "druid/feral/stat-priority-pve-tank"),
    "druid/restoration": ("DRUID", "Restoration", "healer", "druid/restoration/stat-priority-pve-healer"),
}

# Ordered: first match wins for multi-word phrases, so specific patterns go first.
STAT_PATTERNS: list[tuple[str, str]] = [
    (r"healing power|spell healing|\bhealing\b", "HEALING"),
    (r"spell pierc|spell penetration", "SPELL_PEN"),
    (r"spell power|spell damage", "SPELL_POWER"),
    (r"(shadow|fire|frost|arcane|nature|holy) damage", "SCHOOL_DAMAGE"),
    (r"feral combat skill|feral attack power", "FERAL_AP"),
    (r"weapon skill", "WEAPON_SKILL"),
    (r"weapon dps", "WEAPON_DPS"),
    (r"expertise|reduced (chance to be )?dodge", "EXPERTISE"),
    (r"\bhit\b", "HIT"),
    (r"\bcrit", "CRIT"),
    (r"haste|cast speed", "HASTE"),
    (r"ranged\)? attack power|\(ranged\) attack power", "RANGED_AP"),
    (r"attack power", "ATTACK_POWER"),
    (r"strength", "STRENGTH"),
    (r"agility", "AGILITY"),
    (r"stamina", "STAMINA"),
    (r"intellect", "INTELLECT"),
    (r"spirit", "SPIRIT"),
    (r"mp5|mana per 5", "MP5"),
    (r"defense", "DEFENSE"),
    (r"block value", "BLOCK_VALUE"),
    (r"block chance", "BLOCK"),
    (r"armor", "ARMOR"),
    (r"parry", "PARRY"),
    (r"dodge", "DODGE"),
    (r"avoidance", "AVOIDANCE"),
]


# --------------------------------------------------------------------------- scraping

def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def strip_markup(text: str) -> str:
    text = re.sub(r"\[/?[a-z0-9]+(=[^\]]*)?[^\]]*\]", "", text, flags=re.I)  # [url=..] [b] [/b]
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip(" -\u2014:")


def _priority_list_from_markup(markup: str) -> list[str] | None:
    """Wowhead guides ship their body as BBCode-like markup inside a script tag."""
    for m in re.finditer(r"\[h[23][^\]]*\](.*?)\[/h[23]\]", markup, flags=re.I | re.S):
        if "priorit" not in m.group(1).lower():
            continue
        after = markup[m.end():]
        next_heading = re.search(r"\[h[23]", after, flags=re.I)
        section = after[: next_heading.start()] if next_heading else after
        ol = re.search(r"\[ol[^\]]*\](.*?)\[/ol\]", section, flags=re.I | re.S)
        if ol:
            items = [strip_markup(x) for x in re.split(r"\[li[^\]]*\]", ol.group(1), flags=re.I)]
            items = [i for i in items if i]
            if len(items) >= 3:
                return items
    return None


class _HtmlListParser(HTMLParser):
    """Fallback for server-rendered HTML: first <ol> after a heading containing 'priorit'."""

    def __init__(self) -> None:
        super().__init__()
        self.in_heading = False
        self.heading_text = ""
        self.armed = False
        self.ol_depth = 0
        self.in_li = False
        self.items: list[str] = []
        self.current = ""
        self.done = False

    def handle_starttag(self, tag, attrs):
        if self.done:
            return
        if tag in ("h2", "h3"):
            self.in_heading, self.heading_text = True, ""
        elif tag == "ol" and self.armed:
            self.ol_depth += 1
        elif tag == "li" and self.ol_depth == 1:
            self.in_li, self.current = True, ""

    def handle_endtag(self, tag):
        if self.done:
            return
        if tag in ("h2", "h3") and self.in_heading:
            self.in_heading = False
            if self.ol_depth == 0:
                self.armed = "priorit" in self.heading_text.lower()
        elif tag == "li" and self.in_li:
            self.in_li = False
            text = strip_markup(self.current)
            if text:
                self.items.append(text)
        elif tag == "ol" and self.ol_depth:
            self.ol_depth -= 1
            if self.ol_depth == 0:
                if len(self.items) >= 3:
                    self.done = True
                else:
                    self.items = []

    def handle_data(self, data):
        if self.in_heading:
            self.heading_text += data
        if self.in_li:
            self.current += data


def parse_page(page: str) -> dict | None:
    items = None
    for m in re.finditer(r"WH\.markup\.printHtml\(\s*(\"(?:[^\"\\]|\\.)*\")", page):
        try:
            items = _priority_list_from_markup(json.loads(m.group(1)))
        except json.JSONDecodeError:
            continue
        if items:
            break
    if not items:
        parser = _HtmlListParser()
        parser.feed(page)
        items = parser.items if parser.done else None
    if not items:
        return None
    updated = None
    m = re.search(r'"dateModified"\s*:\s*"([^"]+)"', page)
    if m:
        updated = m.group(1)[:10].replace("-", "/")
    return {"priority": items, "updated": updated}


def refresh(raw: dict, delay: float) -> tuple[list[str], list[str]]:
    ok, failed, changed = [], [], []
    for i, (key, (_, _, role, path)) in enumerate(SPECS.items()):
        url = f"{BASE}/{path}"
        if i:
            time.sleep(delay)
        try:
            parsed = parse_page(fetch(url))
        except Exception as exc:  # network errors, HTTP 403/429, etc.
            print(f"  FAIL  {key:22s} {exc}")
            failed.append(key)
            continue
        if not parsed:
            print(f"  FAIL  {key:22s} could not find the stat priority list (page layout changed?)")
            failed.append(key)
            continue
        entry = raw.setdefault(key, {"role": role, "caps": [], "notes": []})
        is_new = entry.get("priority") != parsed["priority"]
        entry["priority"] = parsed["priority"]
        entry["role"] = role
        if parsed["updated"]:
            entry["updated"] = parsed["updated"]
        print(f"  {'NEW ' if is_new else 'same'}  {key:22s} {len(parsed['priority'])} stats")
        ok.append(key)
        if is_new:
            changed.append(key)
    meta = raw.setdefault("_meta", {})
    if ok:  # only advance the date if something was actually refreshed
        meta["fetched"] = dt.date.today().isoformat()
    meta["failed"] = failed
    return ok, failed, changed


# --------------------------------------------------------------------------- normalizing

def classify(text: str) -> list[str]:
    low = text.lower()
    stats: list[str] = []
    for pattern, key in STAT_PATTERNS:
        if re.search(pattern, low) and key not in stats:
            # "Spell Damage (Shadow Damage)" should not count twice; "Agility = Strength" should.
            if key == "SCHOOL_DAMAGE" and "SPELL_POWER" in stats:
                continue
            if key == "ATTACK_POWER" and "RANGED_AP" in stats:
                continue
            if key in ("DODGE", "PARRY") and "EXPERTISE" in stats:
                continue
            stats.append(key)
    # Hit with a spell-sized cap is spell hit.
    if "HIT" in stats and re.search(r"\b1[1-7](\.\d+)?\s*%|spell|poison", low):
        stats[stats.index("HIT")] = "SPELL_HIT"
    return stats


def parse_cap(text: str) -> dict | None:
    low = text.lower()
    after = bool(re.search(r"\bafter\b|past", low))
    m = re.search(r"(\d+(?:\.\d+)?)(?:\s*-\s*(\d+(?:\.\d+)?))?\s*%", low)
    if m:
        value = float(m.group(2) or m.group(1))
        return {"value": value, "unit": "percent", "after": after}
    m = re.search(r"(?:until|to|after)\s+(\d{3})\b", low)
    if m:
        return {"value": int(m.group(1)), "unit": "skill" if "skill" in low else "rating", "after": after}
    return None


def normalize(raw: dict) -> dict:
    specs = {}
    for key, (cls, spec, role, path) in SPECS.items():
        entry = raw.get(key)
        if not entry:
            continue
        prio = entry["priority"]
        n = len(prio)
        items = []
        for rank, text in enumerate(prio, start=1):
            items.append({
                "rank": rank,
                "text": text,
                "stats": classify(text),
                "cap": parse_cap(text),
                # Simple linear weight: top stat 1.0, last stat ~1/n. A starting point for scoring.
                "weight": round((n - rank + 1) / n, 3),
            })
        specs[key] = {
            "class": cls,
            "spec": spec,
            "role": role,
            "url": f"{BASE}/{path}",
            "updated": entry.get("updated"),
            "priority": items,
            "caps": entry.get("caps", []),
            "notes": entry.get("notes", []),
        }
    return {
        "generated": dt.datetime.now().isoformat(timespec="seconds"),
        "fetched": raw.get("_meta", {}).get("fetched"),
        "failed": raw.get("_meta", {}).get("failed", []),
        "source": "Wowhead WoW: Forever class guides",
        "specs": specs,
    }


# --------------------------------------------------------------------------- Lua export

def lua_value(v, indent: int = 0) -> str:
    pad = "  " * indent
    if v is None:
        return "nil"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    if isinstance(v, list):
        if not v:
            return "{}"
        inner = ",\n".join(f"{pad}  {lua_value(x, indent + 1)}" for x in v)
        return "{\n" + inner + f",\n{pad}}}"
    if isinstance(v, dict):
        if not v:
            return "{}"
        parts = []
        for k, x in v.items():
            if x is None:
                continue
            key = k if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k) else f"[{lua_value(k)}]"
            parts.append(f"{pad}  {key} = {lua_value(x, indent + 1)}")
        return "{\n" + ",\n".join(parts) + f",\n{pad}}}"
    raise TypeError(type(v))


def write_lua(data: dict) -> None:
    by_class: dict[str, dict] = {}
    for key, s in data["specs"].items():
        by_class.setdefault(s["class"], {})[s["spec"]] = {
            "key": key,
            "role": s["role"],
            "updated": s["updated"],
            "url": s["url"],
            "priority": s["priority"],
            "caps": s["caps"],
        }
    table = {
        "generated": data["generated"],
        "fetched": data["fetched"],
        "failed": data["failed"],
        "source": data["source"],
        "classes": by_class,
    }
    OUT_LUA.write_text(
        "-- Generated by tools/statprio.py. Do not edit by hand; run `python tools/statprio.py refresh`.\n"
        "ForeverStatPriorityData = " + lua_value(table) + "\n",
        encoding="utf-8",
    )


def build(raw: dict, install: str | None) -> None:
    data = normalize(raw)
    OUT_JSON.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_lua(data)
    unclassified = [
        f"{k}: {p['text']}" for k, s in data["specs"].items() for p in s["priority"] if not p["stats"]
    ]
    print(f"Built {len(data['specs'])} specs -> {OUT_JSON.relative_to(ROOT)}, {OUT_LUA.relative_to(ROOT)}")
    if unclassified:
        print("Entries with no recognized stat (add a pattern to STAT_PATTERNS):")
        for u in unclassified:
            print("  " + u)
    if install:
        dest = Path(install).expanduser() / ADDON_DIR.name
        if not dest.parent.is_dir():
            sys.exit(f"AddOns folder not found: {dest.parent}")
        shutil.copytree(ADDON_DIR, dest, dirs_exist_ok=True)
        print(f"Installed to {dest}. Type /reload in game to load the new data.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["refresh", "build"])
    ap.add_argument("--install", help="Your WoW Forever AddOns folder, e.g. "
                    r'"C:\Program Files (x86)\World of Warcraft\_forever_\Interface\AddOns"')
    ap.add_argument("--log", help="Append output to this file instead of the console (used by the auto-refresh)")
    ap.add_argument("--delay", type=float, default=2.0, help="Seconds between Wowhead requests (default 2)")
    args = ap.parse_args()
    if args.log:
        log = open(args.log, "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = log
        print(f"\n=== {dt.datetime.now().isoformat(timespec='seconds')} {args.command} ===")

    raw = json.loads(RAW.read_text(encoding="utf-8"))
    if args.command == "refresh":
        print(f"Refreshing {len(SPECS)} specs from Wowhead...")
        ok, failed, changed = refresh(raw, args.delay)
        RAW.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{len(ok)} read, {len(changed)} changed, {len(failed)} kept their previous data.")
        if os.environ.get("GITHUB_OUTPUT"):  # let the GitHub workflow decide whether to release
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
                out.write(f"read={len(ok)}\nchanged={len(changed)}\nfailed={len(failed)}\n")
    build(raw, args.install)


if __name__ == "__main__":
    main()
