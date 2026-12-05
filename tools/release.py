#!/usr/bin/env python3
"""Package the ForeverStatPriority addon and upload it to CurseForge.

Used by .github/workflows/refresh.yml; can also be run by hand.

  python tools/release.py --version 2026.12.05 [--changelog "text"] [--dry-run]

Configuration:
  CF_PROJECT_ID  numeric CurseForge project id (env var, or "cf_project_id" in release.json)
  CF_API_TOKEN   CurseForge upload token. Optional when the network proxy injects the
                 X-Api-Token header for wow.curseforge.com (Claude environment network secret).
Without a project id, the zip is built but not uploaded.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADDON = ROOT / "addons" / "ForeverStatPriority"
DIST = ROOT / "dist"
CF_BASE = os.environ.get("CF_API_BASE", "https://wow.curseforge.com/api")
FOREVER_VERSION_TYPE = 88568  # CurseForge game version type for WoW Forever


def build_zip(version: str) -> Path:
    DIST.mkdir(exist_ok=True)
    out = DIST / f"ForeverStatPriority-{version}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(ADDON.rglob("*")):
            if f.is_dir():
                continue
            arc = f"{ADDON.name}/{f.relative_to(ADDON).as_posix()}"
            if f.suffix == ".toc":
                text = re.sub(r"^## Version:.*$", f"## Version: {version}", f.read_text(encoding="utf-8"), flags=re.M)
                z.writestr(arc, text)
            else:
                z.write(f, arc)
    return out


def interface_version() -> str:
    toc = (ADDON / "ForeverStatPriority.toc").read_text(encoding="utf-8")
    m = re.search(r"^## Interface:\s*(\d+)", toc, flags=re.M)
    return m.group(1) if m else ""


def cf_request(path: str, token: str | None, data: bytes | None = None, headers: dict | None = None):
    auth = {"X-Api-Token": token} if token else {}
    req = urllib.request.Request(CF_BASE + path, data=data, headers={**auth, **(headers or {})})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def forever_game_versions(token: str | None) -> list[int]:
    versions = [v for v in cf_request("/game/versions", token) if v.get("gameVersionTypeID") == FOREVER_VERSION_TYPE]
    if not versions:
        sys.exit("CurseForge returned no WoW Forever game versions; check FOREVER_VERSION_TYPE.")
    # Prefer the version matching the TOC interface (16001 -> 1.60.1); else the newest one.
    iface = interface_version()
    if len(iface) == 5:
        wanted = f"{int(iface[0])}.{int(iface[1:3])}.{int(iface[3:])}"
        match = [v["id"] for v in versions if v["name"] == wanted]
        if match:
            return match
    newest = max(versions, key=lambda v: [int(x) for x in re.findall(r"\d+", v["name"])] or [0])
    return [newest["id"]]


def upload(zip_path: Path, version: str, changelog: str, token: str | None, project: str) -> None:
    metadata = {
        "changelog": changelog,
        "changelogType": "markdown",
        "displayName": f"ForeverStatPriority {version}",
        "gameVersions": forever_game_versions(token),
        "releaseType": "release",
    }
    boundary = uuid.uuid4().hex
    body = b"".join([
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"metadata\"\r\n\r\n".encode(),
        json.dumps(metadata).encode(),
        f"\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{zip_path.name}\"\r\n"
        "Content-Type: application/zip\r\n\r\n".encode(),
        zip_path.read_bytes(),
        f"\r\n--{boundary}--\r\n".encode(),
    ])
    result = cf_request(f"/projects/{project}/upload-file", token, body,
                        {"Content-Type": f"multipart/form-data; boundary={boundary}"})
    print(f"Uploaded to CurseForge: file id {result.get('id')}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--changelog", default="Refreshed stat priorities from Wowhead.")
    ap.add_argument("--dry-run", action="store_true", help="Build the zip only")
    args = ap.parse_args()

    zip_path = build_zip(args.version)
    print(f"Built {zip_path.relative_to(ROOT)}")
    token = os.environ.get("CF_API_TOKEN")
    project = os.environ.get("CF_PROJECT_ID")
    config = ROOT / "release.json"
    if not project and config.exists():
        project = str(json.loads(config.read_text(encoding="utf-8")).get("cf_project_id") or "")
    if args.dry_run:
        return
    if not project:
        print("No CurseForge project id (CF_PROJECT_ID or release.json); skipping upload.")
        return
    upload(zip_path, args.version, args.changelog, token, project)


if __name__ == "__main__":
    main()
