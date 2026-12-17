"""scripts/check_wg_widgets.py - are our pinned copies of the W3C Working Group's SHACL UI widget files still the latest?

Lists ``shacl12-ui/widgets`` upstream (gh-pages) and compares each file with ``_sources/vendor/widgets/``. Exits 0 if the set of
files and every byte match, 1 if upstream has moved (printing what changed), 2 if the check could not be made. Needs network
access, so it is not part of the test run: run it by hand, and follow ``_sources/vendor/VENDORED_FROM.md`` when it reports a change.
"""

from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

API = "https://api.github.com/repos/w3c/data-shapes"
FOLDER = "shacl12-ui/widgets"
PINNED = Path(__file__).resolve().parents[1] / "packages" / "starlayer" / "starlayer" / "starontology" / "_sources" / "vendor" / "widgets"


def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "starlayer-check-wg-widgets"})
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 - fixed https URLs above
        return response.read()


def _upstream_files(folder: str = "") -> dict[str, str]:
    """``{path relative to the widgets folder: raw download URL}`` for every .ttl file upstream."""
    path = f"{FOLDER}/{folder}".rstrip("/")
    found: dict[str, str] = {}
    for entry in json.loads(_get(f"{API}/contents/{path}?ref=gh-pages")):
        relative = f"{folder}/{entry['name']}".lstrip("/")
        if entry["type"] == "dir":
            found.update(_upstream_files(relative))
        elif entry["name"].endswith(".ttl"):
            found[relative] = entry["download_url"]
    return found


def main() -> int:
    try:
        upstream = _upstream_files()
        commits = json.loads(_get(f"{API}/commits?sha=gh-pages&path={FOLDER}&per_page=1"))
        contents = {name: _get(url) for name, url in upstream.items()}
    except Exception as exc:  # network, rate limit, ...
        print(f"could not fetch the upstream files: {exc}", file=sys.stderr)
        return 2
    pinned = {str(p.relative_to(PINNED)): p.read_bytes() for p in PINNED.rglob("*.ttl")}
    new = sorted(set(contents) - set(pinned))
    gone = sorted(set(pinned) - set(contents))
    changed = sorted(n for n in set(contents) & set(pinned) if contents[n] != pinned[n])
    if not (new or gone or changed):
        print("pinned copies are identical to upstream.")
        return 0
    print("upstream has changed since the pinned copies.")
    for label, names in (("new upstream", new), ("no longer upstream", gone), ("changed", changed)):
        for name in names:
            print(f"  {label}: {name}")
    for commit in commits:
        print(f"latest commit to the folder: {commit['sha'][:9]} {commit['commit']['committer']['date'][:10]} {commit['commit']['message'].splitlines()[0]}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
