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


def entail(graph: Any, entailment: Any) -> Any:
    """A view of ``graph``'s store that follows the imports ``graph`` follows (same loader) and holds ``entailment`` instead of ``graph``'s own, so a test
    can ask what another entailment makes of the same data without changing ``graph`` (``graph.stored()`` with the imports settings and the entailment set)."""
    view = graph.stored()
    view.imports_loader = graph.imports_loader
    view.follow_imports = graph.follow_imports
    view.entailment = entailment
    return view
