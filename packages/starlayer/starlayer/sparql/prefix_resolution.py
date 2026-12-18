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


def scanned_undeclared_prefixes(text: str, known: Mapping[str, str]) -> list[str]:
    """The prefixes ``text`` uses that neither its own ``PREFIX`` lines (read in order, so a use before its declaration counts) nor ``known`` declare,
    found from SPARQL's tokens alone, in the order they are first used. For text the parser cannot be run on (a query that calls a custom aggregate,
    which it reads as an ungrouped function); a name inside a string, an IRI or a comment is not a token of that kind."""
    from .parse_sparql import tokenize

    tokens = tokenize(text)
    declared = set(known)
    found: dict[str, None] = {}
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if token.kind == "W" and token.text.upper() == "PREFIX" and i + 1 < len(tokens) and tokens[i + 1].kind == "PNAME":
            declared.add(tokens[i + 1].text.partition(":")[0])
            i += 3
            continue
        if token.kind == "PNAME":
            name = token.text.partition(":")[0]
            if name not in declared:
                found[name] = None
        i += 1
    return list(found)


def resolve_prefixes(parser: Any, text: str, base: str | None, explicit: Mapping[Any, Any] | None = None, *, carried: Mapping[str, str] | None = None,
                     graph: Any = None) -> StarPrefixes:
    """The prefixes ``text`` uses that its own ``PREFIX`` lines and ``explicit`` do not resolve, each with the namespace found for it: in ``carried``
    (what an object being copied already resolved), else in the prefixes of ``graph``, else in the default prefixes. A prefix none of them has
    raises ``FormatError`` naming the ways to declare it: the parser's own (with the line and column) when there is a ``parser``. With ``parser`` ``None``
    the used prefixes are read from the tokens (``scanned_undeclared_prefixes``), for text the parser cannot be run on."""
    known = explicit_map(explicit)
    if parser is None:
        undeclared = scanned_undeclared_prefixes(text, known)
    else:
        undeclared = sorted(parse_deferring_prefixes(parser, text, base, dict(known))[1])
    found = StarPrefixes()
    missing: list[str] = []
    graph_prefixes = getattr(graph, "prefixes", None)
    for name in undeclared:
        for source in (carried, graph_prefixes, DEFAULT_PREFIXES):
            if source and name in source:
                found[name] = source[name]
                break
        else:
            missing.append(name)
    if missing:
        if parser is None:
            raise FormatError(f"undeclared prefix '{missing[0]}': {_LOOKED_IN}", kind="sparql", context="prefixed name")
        try:
            parser(text, base, {**known, **found})
        except FormatError as error:
            error.args = (f"{error}: {_LOOKED_IN}",)  # the parser's own error, with its line, column and cause, naming the ways to declare it
            raise
    return found
