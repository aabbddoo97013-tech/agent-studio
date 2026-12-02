#!/usr/bin/env python3
"""Vendor Sherlock's site database (MIT, https://github.com/sherlock-project/sherlock) in a trimmed form.

Keeps only what agent_studio/tools/osint.py needs, drops sites that need JavaScript/verification or
custom payloads, and flags NSFW sites so the default scan can skip them.
Usage: python scripts/fetch_sherlock_sites.py [--source /path/to/data.json]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "agent_studio" / "data" / "sherlock_sites.json"
REPO = "https://github.com/sherlock-project/sherlock"
RAW = "https://raw.githubusercontent.com/sherlock-project/sherlock/HEAD/sherlock_project/resources/data.json"
KEEP = ("url", "urlMain", "urlProbe", "errorType", "errorMsg", "errorUrl", "errorCode", "regexCheck", "request_method", "headers", "username_claimed", "isNSFW")

# Preferred sites for the fast scan (must exist in the database and be "simple").
PREFERRED = [
    "GitHub", "GitLab", "Reddit", "Telegram", "Medium", "Pinterest", "About.me", "Keybase", "Docker Hub", "PyPI", "npm",
    "ProductHunt", "Bluesky", "Behance", "ArtStation", "Codepen", "Codeberg", "Codecademy", "Codewars",
    "Coderwall", "Discogs", "Disqus", "Duolingo", "BugCrowd", "Last.fm", "Replit",
    "Steam", "Twitch", "Vimeo", "SoundCloud", "Wikipedia", "HackerNews", "HackerOne", "LinkedIn",
    "TikTok", "TryHackMe", "Facebook", "Instagram", "X (Twitter)", "YouTube", "Dev.to",
]
# Verified 2026-12 against a real and an impossible handle: these answer 200 for *any* name (soft-404), so they are
# excluded from the default fast scan but remain available with scope="all".
UNRELIABLE = {"Bandcamp", "DailyMotion", "Archive.org", "Kaggle", "SlideShare", "Spotify"}


def load_source(path: Path | None) -> dict:
    if path:
        return json.loads(path.read_text(encoding="utf-8"))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout", REPO, tmp], check=True)
            text = subprocess.run(["git", "-C", tmp, "show", "HEAD:sherlock_project/resources/data.json"], capture_output=True, text=True, check=True).stdout
            return json.loads(text)
    except (subprocess.SubprocessError, json.JSONDecodeError):
        import urllib.request

        with urllib.request.urlopen(RAW, timeout=60) as resp:  # noqa: S310 - fixed https URL
            return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=None, help="local copy of Sherlock's data.json")
    args = ap.parse_args()
    raw = load_source(args.source)
    sites: dict[str, dict] = {}
    skipped = 0
    for name, spec in raw.items():
        if not isinstance(spec, dict):
            continue
        if spec.get("errorType") not in ("status_code", "message", "response_url") or spec.get("request_payload"):
            skipped += 1
            continue
        sites[name] = {k: spec[k] for k in KEEP if k in spec}
    default = [n for n in PREFERRED if n in sites and not sites[n].get("isNSFW") and n not in UNRELIABLE]
    payload = {
        "_meta": {
            "source": f"{REPO}/blob/HEAD/sherlock_project/resources/data.json",
            "license": "MIT — Sherlock Project (c) 2019",
            "note": "Trimmed by scripts/fetch_sherlock_sites.py; only status_code/message/response_url sites are kept.",
            "default_sites": default,
        },
        "sites": sites,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT.parent / "SOURCE.md").write_text(
        f"# sherlock_sites.json\n\nSource: {payload['_meta']['source']}\nLicense: {payload['_meta']['license']}\n\n{payload['_meta']['note']}\n",
        encoding="utf-8",
    )
    simple = [n for n, s in sites.items() if not s.get("isNSFW")]
    print(f"vendored {len(sites)} sites ({skipped} skipped) → {OUT} ({OUT.stat().st_size // 1024} KB); {len(default)} default sites; {len(simple)} non-NSFW eligible")
    return 0


if __name__ == "__main__":
    sys.exit(main())
