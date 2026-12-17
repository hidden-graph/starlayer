"""The vendored W3C SHACL UI widget files (`_sources/vendor/widgets/`): verbatim, so each must match the SHA-256 recorded in VENDORED_FROM.md."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from starlayer import starontology

VENDOR = Path(starontology.__file__).parent / "_sources" / "vendor"
WIDGETS = VENDOR / "widgets"


def _recorded() -> dict[str, str]:
    text = (VENDOR / "VENDORED_FROM.md").read_text(encoding="utf8")
    section = text.split("SHACL UI widgets and their scores", 1)[1]
    return dict(re.findall(r"^\s+- `([a-z/-]+\.ttl)`: `([0-9a-f]{64})`$", section, re.M))


def test_every_vendored_widget_file_matches_its_record():
    recorded = _recorded()
    files = {str(p.relative_to(WIDGETS)): p for p in WIDGETS.rglob("*.ttl")}
    assert set(files) == set(recorded), "a file was added or removed without VENDORED_FROM.md changing"
    for name, path in files.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == recorded[name], name


def test_the_vendored_widget_files_parse_as_turtle():
    import pyoxigraph

    for path in WIDGETS.rglob("*.ttl"):
        assert sum(1 for _ in pyoxigraph.parse(path.read_bytes(), format=pyoxigraph.RdfFormat.TURTLE)) > 0, path
