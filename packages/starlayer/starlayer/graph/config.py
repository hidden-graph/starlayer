"""Global settings of the Oxigraph-backed graph wrapper.

``DEFAULT_PREFIXES`` is empty by default. It is not put into graphs: a graph's prefixes are the ones it was given or its data declared.
It is the last place a query, update or rule set looks for a prefix its text uses and nothing else resolved (its own ``PREFIX`` lines, an
explicit argument and the graph it is created on come first), and what it finds is copied onto that object at creation, so changing the
defaults later does not change objects that exist. It also abbreviates the names ``to_json`` shows when no graph does.
"""

from __future__ import annotations

from starlayer.help import documented

from collections.abc import Mapping

DEFAULT_PREFIXES: dict[str, str] = {}


@documented(see="02.04")
def set_default_prefixes(mapping: Mapping[str, str] | None) -> None:
    """Replace the global default prefixes (``None`` or an empty mapping clears them)."""
    DEFAULT_PREFIXES.clear()
    DEFAULT_PREFIXES.update({str(k): str(v) for k, v in (mapping or {}).items()})
