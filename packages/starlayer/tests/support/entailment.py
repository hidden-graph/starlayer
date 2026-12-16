"""Looking at the entailed copies the ``StarEntailment`` objects keep, for tests that count them."""

from __future__ import annotations

from typing import Any

from starlayer.graph.execution import union


def kept_copies(graph: Any) -> dict:
    """Every entailed copy of ``graph``'s store that any ``StarEntailment`` object keeps (the shared default objects of the bare regimes
    included), keyed by the holder's identity and the entry's own key. An object that nobody references any more keeps nothing."""
    version = union.version_of(graph.store)
    held = version.entailments
    found: dict = {}
    for holder in list(held.values()) if held else ():
        for key, entry in (holder._kept.get(version) or {}).items():
            found[(id(holder), *key)] = entry
    return found
