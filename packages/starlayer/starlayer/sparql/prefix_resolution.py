"""Which namespace a prefix in SPARQL or SRL text stands for, decided once when the query or rule set is created.

The text's own ``PREFIX`` lines come first and an explicit ``initNs`` second. A prefix the text uses that neither declares is looked up in
the graph the object is created on and then in ``set_default_prefixes``, and only those prefixes are copied onto the object: the ones the
text uses and nothing else resolved. They are then fixed; changing the graph or the defaults later does not change the object.
``resolve_prefixes`` finds the used prefixes with StarLayer's own parser, so a prefix inside a string, an IRI or a comment is not a use.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

import pyoxigraph as ox

from starlayer.errors import FormatError
from starlayer.graph.config import DEFAULT_PREFIXES
from starlayer.graph.prefixes import StarPrefixes

_UNDECLARED_PREFIX = re.compile(r"undeclared prefix '([^']*)'")
#: the namespace an undeclared prefix is parsed with while its real namespace is looked up
_PLACEHOLDER_NAMESPACE = "urn:starlayer:undeclared-prefix:"
_LOOKED_IN = "declare it with PREFIX in the text, pass it as initNs, or bind it on the graph the object is created on or in set_default_prefixes"


def explicit_map(prefixes: Mapping[Any, Any] | None) -> dict[str, str]:
    """A prefix map as plain text pairs (a namespace may be text, a ``Namespace`` or a ``NamedNode``)."""
    return {str(k): v.value if isinstance(v, ox.NamedNode) else str(v) for k, v in (prefixes or {}).items()}


def parse_deferring_prefixes(parser: Any, text: str, base: str | None, known: dict[str, str]) -> tuple[Any, set[str]]:
    """Run ``parser(text, base, known)`` so that a prefix the text uses without declaring is no error yet: it is added to ``known`` with a
    placeholder namespace and parsing goes on, so every other syntax error still raises. Returns ``(what parser returned, the undeclared
    prefixes)``. Shared by ``StarQuery`` and ``StarRuleSet``."""
    undeclared: set[str] = set()
    while True:
        try:
            return parser(text, base, known), undeclared
        except FormatError as error:
            match = _UNDECLARED_PREFIX.match(error.why)
            if match is None or match[1] in known:
                raise
            known[match[1]] = f"{_PLACEHOLDER_NAMESPACE}{match[1]}/"
            undeclared.add(match[1])


def resolve_prefixes(parser: Any, text: str, base: str | None, explicit: Mapping[Any, Any] | None = None, *, carried: Mapping[str, str] | None = None,
                     graph: Any = None) -> StarPrefixes:
    """The prefixes ``text`` uses that its own ``PREFIX`` lines and ``explicit`` do not resolve, each with the namespace found for it: in ``carried``
    (what an object being copied already resolved), else in the prefixes of ``graph``, else in the default prefixes. A prefix none of them has
    raises the parser's ``FormatError`` (with the line and column) naming the ways to declare it."""
    known = explicit_map(explicit)
    undeclared = parse_deferring_prefixes(parser, text, base, dict(known))[1]
    found = StarPrefixes()
    missing = False
    graph_prefixes = getattr(graph, "prefixes", None)
    for name in sorted(undeclared):
        for source in (carried, graph_prefixes, DEFAULT_PREFIXES):
            if source and name in source:
                found[name] = source[name]
                break
        else:
            missing = True
    if missing:
        try:
            parser(text, base, {**known, **found})
        except FormatError as error:
            error.args = (f"{error}: {_LOOKED_IN}",)  # the parser's own error, with its line, column and cause, naming the ways to declare it
            raise
    return found
