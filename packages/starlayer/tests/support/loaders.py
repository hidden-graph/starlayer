"""Test doubles for ``StarLoader``: the library accepts only a ``StarLoader`` as an ``imports_loader``, so a test that wants a loader that counts its
calls, answers from a dict or raises wraps a function in ``FakeLoader`` (tests only, not part of the API)."""

from __future__ import annotations

import inspect
from typing import Any

from starlayer.graph import StarLoader

_KEPT: dict[int, tuple[Any, Any]] = {}


class FakeLoader(StarLoader):
    """A ``StarLoader`` that answers from ``function(iri)`` (or ``function(iri, kind=...)`` when it declares ``kind``)."""

    def __init__(self, function: Any, **settings: Any) -> None:
        super().__init__(**settings)
        self.function = function
        try:
            params = inspect.signature(function).parameters.values()
        except (TypeError, ValueError):
            params = ()
        self._takes_kind = any(p.kind is p.VAR_KEYWORD or (p.name == "kind" and p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)) for p in params)

    def __call__(self, iri: Any, kind: str = "graph") -> Any:
        return self.function(iri, kind=kind) if self._takes_kind else self.function(iri)


def as_test_loader(value: Any) -> Any:
    """``None`` and a ``StarLoader`` as they are; any other callable as the one ``FakeLoader`` kept for it (so the same function is the same loader)."""
    if value is None or isinstance(value, StarLoader) or not callable(value):
        return value
    hit = _KEPT.get(id(value))
    if hit is None or hit[0] is not value:
        hit = _KEPT[id(value)] = (value, FakeLoader(value))
    return hit[1]


def resolve_with(graph: Any, loader: Any, **kw: Any) -> Any:
    """``graph.resolve_imports(**kw)`` after giving the graph this loader and ``follow_imports=True``: a graph's imports are resolved with its own settings."""
    graph.imports_loader = as_test_loader(loader)
    graph.follow_imports = True
    return graph.resolve_imports(**kw)
