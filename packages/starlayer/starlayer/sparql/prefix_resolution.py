"""Which namespace a prefix in SPARQL or SRL text stands for, decided once when the query or rule set is created.

The text's own ``PREFIX`` lines come first and the explicit prefixes (``prefixes=`` of a ``StarQuery`` or ``StarRuleSet``, ``initNs=`` of an rdflib-style call) second. A prefix the text uses that neither declares is looked up in
the graph the object is created on and then in ``DEFAULT_PREFIX_SET``, and only those prefixes are copied onto the object: the ones the
text uses and nothing else resolved. They are then fixed; changing the graph or the defaults later does not change the object.
``resolve_prefixes`` finds the used prefixes with StarLayer's own parser, so a prefix inside a string, an IRI or a comment is not a use.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

import pyoxigraph as ox

from starlayer.errors import FormatError
from starlayer.graph.config import DEFAULT_PREFIX_SET
from starlayer.graph.prefixes import StarPrefixSet

_UNDECLARED_PREFIX = re.compile(r"undeclared prefix '([^']*)'")
#: the namespace an undeclared prefix is parsed with while its real namespace is looked up
_PLACEHOLDER_NAMESPACE = "urn:starlayer:undeclared-prefix:"

def _looked_in(parameter: str) -> str:
    """The ways to declare a prefix, naming the parameter of the caller (``prefixes``)."""
    return f"declare it with PREFIX in the text, pass it as {parameter}, or bind it on the graph it runs on or in DEFAULT_PREFIX_SET"


def explicit_map(prefixes: Mapping[Any, Any] | None) -> dict[str, str]:
    """A prefix map as plain text pairs (a namespace may be text, a ``Namespace`` or a ``NamedNode``)."""
    return {str(k): v.value if isinstance(v, ox.NamedNode) else str(v) for k, v in (prefixes or {}).items()}


_PLACEHOLDER_IRI = re.compile(rf"<{re.escape(_PLACEHOLDER_NAMESPACE)}([^/>]*)/([^>]*)>")


def _restore_prefixed_names(error: FormatError) -> None:
    """Write the names of an undeclared prefix in ``error`` as the text had them (``ex:p``, not the placeholder IRI it was parsed with)."""
    for attribute in ("why",):
        setattr(error, attribute, _PLACEHOLDER_IRI.sub(r"\1:\2", getattr(error, attribute)))
    error.args = tuple(_PLACEHOLDER_IRI.sub(r"\1:\2", a) if isinstance(a, str) else a for a in error.args)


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
                if undeclared:
                    _restore_prefixed_names(error)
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


def scanned_used_prefixes(text: str) -> dict[str, None]:
    """The prefix names ``text`` uses in prefixed names (not the label of a ``PREFIX`` line), in the order first used, from SPARQL's tokens alone: for text the
    parser cannot be run on (a query that calls a custom aggregate)."""
    from .parse_sparql import tokenize

    tokens = tokenize(text)
    used: dict[str, None] = {}
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if token.kind == "W" and token.text.upper() == "PREFIX" and i + 1 < len(tokens) and tokens[i + 1].kind == "PNAME":
            i += 3
            continue
        if token.kind == "PNAME":
            used[token.text.partition(":")[0]] = None
        i += 1
    return used


def resolve_prefixes(parser: Any, text: str, base: str | None, explicit: Mapping[Any, Any] | None = None, *, carried: Mapping[str, str] | None = None,
                     graph: Any = None, parameter: str = "initNs",
                     graph_found: dict[str, str] | None = None, defer_missing: bool = False) -> StarPrefixSet:
    """The prefixes ``text`` uses that its own ``PREFIX`` lines and ``explicit`` do not resolve, each with the namespace found for it: in ``carried``
    (what an object being copied already resolved), else in the prefixes of ``graph``, else in the default prefixes. A prefix none of them has
    raises ``FormatError`` naming the ways to declare it, with ``parameter`` as the name of the argument that declares prefixes in the caller (``"prefixes"`` for ``StarQuery`` and ``StarRuleSet``, ``"initNs"`` for the rdflib-style graph calls): the parser's own (with the line and column) when there is a ``parser``. With ``parser`` ``None``
    the used prefixes are read from the tokens (``scanned_undeclared_prefixes``), for text the parser cannot be run on. When ``graph_found`` is given
    it is filled with the part of the result that came from the prefixes of ``graph`` (not from ``carried`` or the defaults). With ``defer_missing`` a prefix
    none of them has is left out of the result and raises nothing, for an object made with no graph: the graph of each run is then asked (``StarQuery``)."""
    known = explicit_map(explicit)
    if parser is None:
        undeclared = scanned_undeclared_prefixes(text, known)
    else:
        undeclared = sorted(parse_deferring_prefixes(parser, text, base, dict(known))[1])
    found = StarPrefixSet()
    missing: list[str] = []
    graph_prefixes = getattr(graph, "prefixes", None)
    for name in undeclared:
        for source in (carried, graph_prefixes, DEFAULT_PREFIX_SET):
            if source and name in source:
                found[name] = source[name]
                if source is graph_prefixes and graph_found is not None:
                    graph_found[name] = found[name]
                break
        else:
            missing.append(name)
    if missing and not defer_missing:
        if parser is None:
            raise FormatError(f"undeclared prefix '{missing[0]}': {_looked_in(parameter)}", kind="sparql", context="prefixed name")
        try:
            parser(text, base, {**known, **found})
        except FormatError as error:
            error.args = (f"{error}: {_looked_in(parameter)}",)  # the parser's own error, with its line, column and cause, naming the ways to declare it
            raise
    return found


def parse_with_defaults(parser: Any, text: str, base: str | None, explicit: Mapping[Any, Any] | None = None, *,
                        declared: dict[str, str] | None = None, used: dict[str, None] | None = None) -> tuple[Any, dict[str, str]]:
    """``parser`` run on ``text`` with ``explicit`` in force (the text's own ``PREFIX`` lines still win), then, for a prefix neither declares, the
    default prefixes (``DEFAULT_PREFIX_SET``). Returns what the parser returned and the namespaces taken from the defaults. A prefix none has raises
    ``FormatError`` naming ``prefixes`` and ``DEFAULT_PREFIX_SET`` as ways to declare it. ``declared`` and ``used`` are filled by the SPARQL parsers
    (see ``parse_sparql``) for the run that gave the result; nothing is written to any prefix set."""

    def run(source: str, base_iri: str | None, known: dict[str, str]) -> Any:
        if declared is None and used is None:
            return parser(source, base_iri, known)
        if declared is not None:
            declared.clear()  # a run that reads an undeclared prefix is repeated, so each run starts over
        if used is not None:
            used.clear()
        return parser(source, base_iri, known, declared=declared if declared is not None else {}, used=used if used is not None else {})

    known = explicit_map(explicit)
    try:
        return run(text, base, known), {}
    except FormatError as error:
        if _UNDECLARED_PREFIX.match(error.why) is None:
            raise
    found = resolve_prefixes(run, text, base, explicit, parameter="prefixes").to_dict()
    return run(text, base, {**known, **found}), found


def write_found(held: StarPrefixSet, graph_found: Mapping[str, str]) -> None:
    """Write the prefixes found in the data graph's prefix set into the object's own INTERNAL set, as the text's ``PREFIX`` lines are; a shared
    (read-only) set is left as it is, and a name the set already binds is kept."""
    if held.readonly:
        return
    for name, namespace in graph_found.items():
        if name not in held:
            held[name] = namespace


def write_used(graph: Any, used: Iterable[str], declared: Mapping[str, str], own: Mapping[Any, Any] | None) -> None:
    """After a run succeeded: write into the INTERNAL prefix set of ``graph`` each prefix the text ``used`` that the object resolved from itself, the namespace
    being the text's own ``PREFIX`` line (``declared``), else ``own`` (the set the run used). A name the graph already binds is left as it is, whether
    to the same namespace or to another; a name the object resolved from the graph or the defaults is not in either mapping, so is not written; a
    shared (read-only) set, or a ``graph`` with no prefix set, is left alone with no error."""
    target = getattr(graph, "prefixes", None)
    if target is None or getattr(target, "readonly", True):
        return
    given = explicit_map(own)
    for name in used:
        namespace = declared.get(name, given.get(name))
        if namespace is not None and name not in target:
            target[name] = namespace


def held_prefixes(value: Any, declared: Mapping[str, str], what: str = "prefixes") -> StarPrefixSet:
    """The set a query or rule set holds for ``value`` (what ``prefixes=`` or an assignment gave), as a graph holds one (``graph.core._as_prefixes``).

    A ``StarPrefixSet`` (or the view of one) is SHARED: the result is a read-only view that reads it live, and ``declared`` is not added to it. A mapping,
    pairs or ``None`` give a new INTERNAL set made from a copy of them (the caller's mapping is not held or changed) to which the prefixes the text
    declares (``declared``) are added, each one the set does not bind already (rule (2) of ``graph/CLAUDE.md``: a prefix the text declares with another namespace than the set's
    binding changes nothing; the run still reads the text's own line first). A value that is not a mapping of text
    prefix names to namespaces is a ``TypeError``; a prefix or namespace that is not valid is a ``ValueError``."""
    from starlayer.graph.core import _as_prefixes
    from .star_query import _check_mapping

    if not isinstance(value, StarPrefixSet) and value is not None:
        if not isinstance(value, Mapping) and isinstance(value, Iterable) and not isinstance(value, (str, bytes)):
            try:
                value = dict(value)
            except (TypeError, ValueError):
                raise TypeError(f"{what} given as pairs must be (prefix, namespace) pairs, not {value!r}") from None
        _check_mapping("prefixes", value)
    held = _as_prefixes(value, what)
    if not held.readonly:
        for name, namespace in declared.items():
            if name not in held:
                held[name] = namespace
    return held
