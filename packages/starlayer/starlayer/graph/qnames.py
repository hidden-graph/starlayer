"""qname helpers over the graph's plain prefix dict (``{prefix: namespace}``); there is no NamespaceManager.

``qname`` / ``compute_qname`` / ``expand_curie`` as rdflib's namespace manager offers them: the longest bound namespace that
leaves a valid local name wins; with ``generate=True`` an unbound namespace gets a fresh ``ns1``, ``ns2``... prefix, which is
added to the dict (rdflib binds it too).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

import pyoxigraph as ox

from starlayer.errors import FormatError
from starlayer.graph import terms
from starlayer.graph.pretty import _PN_LOCAL

# Turtle 1.2 PN_LOCAL (the grammar's own character classes, no backslash escapes: an IRI that needs one has no qname) or empty
_LOCAL = re.compile(rf"(?:{_PN_LOCAL.pattern})?")
_SPLIT = re.compile(r"^(.*[/#:])([^/#:]*)$")


def _iri(uri: Any) -> str:
    if isinstance(uri, ox.NamedNode):
        return uri.value
    if isinstance(uri, str):
        return str(uri)
    raise TypeError(f"expected an IRI, got {type(uri).__name__}")


class WritingPrefixes(dict):
    """The prefixes a writer abbreviates with, in layers: a set's own bindings, then the eligible ``DEFAULT_PREFIX_SET`` ones, then ``tail`` (a result's
    query prefixes, when it has any); ``own`` is the names of the first group and ``tail`` those of the last.
    ``compute_qname`` lets an earlier layer win over a later one whatever the namespace lengths."""

    own: frozenset[str] = frozenset()
    tail: frozenset[str] = frozenset()

    @property
    def defaults(self) -> frozenset[str]:
        """The names that came from ``DEFAULT_PREFIX_SET``."""
        return frozenset(self) - self.own - self.tail


def writing_prefixes(own: Mapping[str, Any] | None, tail: Mapping[str, Any] | None = None) -> Mapping[str, str]:
    """The prefixes a WRITER (``serialize``, ``to_json``, ``to_table``, ``to_csv``) abbreviates with: ``own`` (the object's own set, with any per-call
    override), then the bindings of ``DEFAULT_PREFIX_SET`` whose NAME ``own`` does not bind, then ``tail`` when given (the prefixes a query result was run
    with) for the names neither binds. For one namespace under two names the earlier layer's name is used. Nothing is bound onto anything.
    When there is no ``tail`` and no default to add, ``own`` itself is returned (``{}`` for ``None``), so an empty ``DEFAULT_PREFIX_SET`` changes nothing.
    The naming methods of ``StarPrefixSet`` (and so of ``StarGraph``, which delegates to its set) use it too."""
    from starlayer.graph.config import DEFAULT_PREFIX_SET

    own = {} if own is None else own
    extra = {p: str(n) for p, n in DEFAULT_PREFIX_SET.items() if p not in own}
    last = {str(p): str(n) for p, n in tail.items() if str(p) not in own and str(p) not in extra} if tail else {}
    if not extra and not last:
        return own
    out = WritingPrefixes({str(p): str(n) for p, n in own.items()})
    out.own = frozenset(out)
    out.update(extra)
    out.update(last)
    out.tail = frozenset(last)
    return out


def compute_qname(prefixes: dict[str, str], uri: Any, generate: bool = True) -> tuple[str, str, str]:
    """``(prefix, namespace, local)`` for an IRI. Raises ``KeyError`` when no bound namespace fits and ``generate`` is false,
    ``FormatError`` (kind ``"rdf"``, context ``"prefixed name"``) when the IRI has no namespace and local name Turtle can write."""
    iri = _iri(uri)
    best: tuple[str, str] | None = None
    own = getattr(prefixes, "own", None)  # a WritingPrefixes: an own prefix beats a default one, a default one a tail one, then the longest namespace
    tail = getattr(prefixes, "tail", ())
    best_tail: tuple[str, str] | None = None
    best_default: tuple[str, str] | None = None
    for prefix, ns in prefixes.items():
        ns = str(ns)
        if ns and iri.startswith(ns) and _LOCAL.fullmatch(iri[len(ns) :]):
            if prefix in tail:
                if best_tail is None or len(ns) > len(best_tail[1]):
                    best_tail = (prefix, ns)
            elif own is not None and prefix not in own:
                if best_default is None or len(ns) > len(best_default[1]):
                    best_default = (prefix, ns)
            elif best is None or len(ns) > len(best[1]):
                best = (prefix, ns)
    best = best or best_default or best_tail
    if best is not None:
        return best[0], best[1], iri[len(best[1]) :]
    m = _SPLIT.match(iri)
    if m is None or not _LOCAL.fullmatch(m.group(2)) or not m.group(2):
        raise FormatError(f"cannot write {iri!r} as a prefixed name; write it in full as <{iri}>", kind="rdf", context="prefixed name")
    ns, local = m.groups()
    if not generate:
        raise KeyError(f"no prefix is bound for {ns!r}")
    n = 1
    while f"ns{n}" in prefixes:
        n += 1
    prefixes[f"ns{n}"] = ns
    return f"ns{n}", ns, local


def qname(prefixes: dict[str, str], uri: Any) -> str:
    """``prefix:local`` for an IRI (just ``local`` for the empty prefix, as rdflib does)."""
    prefix, _ns, local = compute_qname(prefixes, uri)
    return f"{prefix}:{local}" if prefix else local


def expand_curie(prefixes: dict[str, str], curie: str) -> ox.NamedNode:
    """The IRI of ``prefix:local``; an absolute IRI in angle brackets or with a scheme the dict does not bind is taken as is.
    Text that is not a CURIE, or that expands to an invalid IRI, is a ``FormatError`` (kind ``"rdf"``, context says it is a term)."""
    if not isinstance(curie, str):
        raise TypeError("expand_curie() needs a str")
    if curie.startswith("<") and curie.endswith(">"):
        return terms.to_iri(curie[1:-1], "CURIE")
    prefix, sep, local = curie.partition(":")
    if sep and prefix in prefixes:
        return terms.to_iri(str(prefixes[prefix]) + local, "CURIE")
    if sep:
        return terms.to_iri(curie, "CURIE")
    raise FormatError(f"{curie!r} is not a CURIE", kind="rdf", context="CURIE")


_XSD_STRING = "http://www.w3.org/2001/XMLSchema#string"


def n3(prefixes: dict[str, str], term: Any) -> str:
    """The N3 / Turtle form of any term with IRIs abbreviated by the bound prefixes (``ex:alice``, ``"5"^^xsd:integer``,
    ``_:b0``, ``<<( ex:s ex:p ex:o )>>``). An IRI no bound namespace fits stays ``<iri>``; the dict is never changed.
    ``str(term)`` is the unabbreviated form."""
    if isinstance(term, ox.NamedNode):
        try:
            prefix, _ns, local = compute_qname(prefixes, term, generate=False)
        except (KeyError, FormatError):
            return f"<{term.value}>"
        return f"{prefix}:{local}"
    if isinstance(term, ox.Literal):
        text = str(term)
        dt = term.datatype
        if term.language is None and dt.value != _XSD_STRING and text.endswith(f"^^<{dt.value}>"):
            return text[: -len(f"<{dt.value}>")] + n3(prefixes, dt)
        return text
    if isinstance(term, ox.Triple):
        return f"<<( {n3(prefixes, term.subject)} {n3(prefixes, term.predicate)} {n3(prefixes, term.object)} )>>"
    if isinstance(term, ox.BlankNode):
        return str(term)
    if isinstance(term, tuple) and len(term) == 3:
        return n3(prefixes, ox.Triple(*term))
    raise TypeError(f"not an RDF term: {type(term).__name__}")


def iris_option(iris: Any, prefix_map: Any = False) -> tuple[bool, bool]:
    """Read the ``iris`` and ``prefix_map`` options of ``to_json``, ``to_table`` and ``to_csv``: ``iris="short"`` abbreviates IRIs with the prefixes
    in use, ``"full"`` writes whole IRIs; ``prefix_map=True`` adds the map of the prefixes the output uses. Returns ``(full, with_map)``."""
    if iris not in ("short", "full"):
        raise ValueError(f"iris must be 'short' or 'full', not {iris!r}")
    if not isinstance(prefix_map, bool):
        raise ValueError(f"prefix_map must be True or False, not {prefix_map!r}")
    return iris == "full", prefix_map


class BlankLabels:
    """Short labels for blank nodes in output: ``b0``, ``b1``, ... in the order the nodes are first written. The same node always gets the same label from one
    ``BlankLabels``; a graph keeps one (``graph.qname_term``, and the results and reports read from it share it), so a label means the same node in every output of that graph."""

    def __init__(self) -> None:
        self._numbers: dict[str, int] = {}

    def label(self, value: str) -> str:
        """The short label of the blank node whose label is ``value``."""
        number = self._numbers.get(value)
        if number is None:
            number = self._numbers[value] = len(self._numbers)
        return f"b{number}"

    def relabel(self, term: Any) -> Any:
        """``term`` with every blank node in it (a triple term can hold one) given its short label."""
        if isinstance(term, ox.BlankNode):
            return ox.BlankNode(self.label(term.value))
        if isinstance(term, ox.Triple):
            return ox.Triple(self.relabel(term.subject), self.relabel(term.predicate), self.relabel(term.object))
        return term


def graph_blank_labels(graph: Any) -> BlankLabels | None:
    """The short blank-node labels kept by ``graph`` (None for an object that keeps none)."""
    keep = getattr(graph, "_blank_labels", None)
    return keep() if callable(keep) else None


_IRI_IN_TEXT = re.compile(r"<([A-Za-z][A-Za-z0-9+.-]*://[^\s<>\"{}|\\^`]+)>|(?<![\w<])([A-Za-z][A-Za-z0-9+.-]*://[^\s<>\"{}|\\^`]+)")


class JsonTerms:
    """Terms as values for JSON: an IRI abbreviated by the bound prefixes (``<iri>`` when none fits), a literal as its lexical form (or,
    with ``typed``, a dict with ``value`` and its ``datatype``, ``language`` and ``direction``), a blank node as ``_:label``, a triple term
    in its N3 form. ``used`` collects the prefixes written, so the output can say what they stand for (``mapping()``)."""

    def __init__(self, prefixes: dict[str, str] | None, typed: bool = False, full: bool = False, blanks: BlankLabels | None = None,
                 tagged: bool = False, defaults: bool = True, tail: dict[str, str] | None = None) -> None:
        """``prefixes`` is the prefix map of the graph the terms come from (``None`` for none); the bindings of ``DEFAULT_PREFIX_SET`` whose names it does
        not bind are used after it (``writing_prefixes``) unless ``defaults`` is false. ``tail`` is a prefix map used after ``prefixes`` and the defaults (a query
        result's query prefixes); it needs ``defaults``. ``full`` writes every IRI whole, as its
        text, and uses no prefix. ``tagged`` writes a language-tagged literal, when ``typed`` is not set, as ``"text"@lang`` (``"text"@lang--dir``
        with a base direction) instead of its text alone, which is what a table or CSV shows."""
        if tail and not defaults:
            raise ValueError("JsonTerms: tail prefixes go with the default prefixes")
        self.prefixes = writing_prefixes(prefixes, tail) if defaults else (prefixes or {})
        self.typed = typed
        self.tagged = tagged
        self.full = full
        self.blanks = blanks if blanks is not None else BlankLabels()
        self.used: dict[str, str] = {}

    def __call__(self, term: Any) -> Any:
        """The term for JSON; ``None`` for no term."""
        if term is None:
            return None
        if isinstance(term, ox.NamedNode):
            return self._iri(term)
        if isinstance(term, ox.Literal):
            return self._literal(term)
        if isinstance(term, ox.BlankNode):
            return "_:" + self.blanks.label(term.value)
        return n3({} if self.full else self.prefixes, self.blanks.relabel(term))

    def mapping(self) -> dict[str, str]:
        """The prefixes written so far, with the namespace each stands for, in prefix order."""
        return dict(sorted(self.used.items()))

    def text(self, text: str) -> str:
        """``text`` with each whole IRI in it that a bound prefix fits written as a prefixed name (``http://example.org/bob`` as ``ex:bob``); an
        IRI no prefix fits, and any punctuation after one, stay as written. Nothing changes when ``full`` is set."""
        if self.full or not self.prefixes:
            return text

        def swap(found: re.Match[str]) -> str:
            if found.group(1) is not None:  # an IRI in angle brackets ends where they do
                name = self._iri(ox.NamedNode(found.group(1)))
                return found.group(0) if name.startswith("<") else name
            iri, tail = found.group(2), ""
            while iri:
                name = self._iri(ox.NamedNode(iri))
                if not name.startswith("<"):
                    return name + tail
                iri, tail = iri[:-1], iri[-1] + tail
                if tail[0] not in ".,;:!?)]'":
                    break
            return found.group(0)

        return _IRI_IN_TEXT.sub(swap, text)

    def _iri(self, term: ox.NamedNode) -> str:
        if self.full:
            return term.value
        try:
            prefix, _ns, local = compute_qname(self.prefixes, term, generate=False)
        except (KeyError, FormatError):
            return f"<{term.value}>"
        self.used[prefix] = self.prefixes[prefix]
        return f"{prefix}:{local}"

    def _literal(self, term: ox.Literal) -> Any:
        if not self.typed:
            if self.tagged and term.language:
                direction = "" if term.direction is None else "--" + ("rtl" if term.direction == ox.BaseDirection.RTL else "ltr")
                return f'"{term.value}"@{term.language}{direction}'
            return term.value
        out: dict[str, Any] = {"value": term.value}
        if term.language:
            out["language"] = term.language
            if term.direction is not None:
                out["direction"] = "rtl" if term.direction == ox.BaseDirection.RTL else "ltr"
        elif term.datatype.value != _XSD_STRING:
            out["datatype"] = self._iri(term.datatype)
        return out