"""``StarPrefixes``: the prefix map of a graph, a query or a rule set, and the one place that reads and writes prefixes.

A map of prefix name to namespace IRI (both ``str``). It checks what is written to it, abbreviates and expands names, and writes the
``PREFIX`` lines of SPARQL text, so code that needs a prefix operation calls it and does not repeat it. A ``StarGraph`` and a
``StarDataset`` hold one as ``.prefixes``; a graph and the dataset it came from share one object.

Two roles, kept apart: a graph's prefixes say how its data is written (parsed, serialized, shown), and a query's or rule set's prefixes
say what its text means. Text takes prefixes from its own ``PREFIX`` lines, then from an explicit argument, then, for a prefix it uses
and those did not resolve, from the graph it is created on and then from ``set_default_prefixes``; see ``resolve_text_prefixes``.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator, Mapping, MutableMapping
from typing import Any

import pyoxigraph as ox

from starlayer.graph import qnames
from starlayer.help import documented, has_help

_ABSOLUTE_IRI = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def _namespace_text(namespace: Any) -> str:
    """The IRI text of a namespace given as ``str``, ``Namespace`` or ``NamedNode``; ``ValueError`` when it is not an absolute IRI."""
    from starlayer.graph.pretty import _IRI_BAD

    text = namespace.value if isinstance(namespace, ox.NamedNode) else (None if namespace is None else str(namespace))
    if not isinstance(text, str) or not _ABSOLUTE_IRI.match(text) or _IRI_BAD.search(text):
        raise ValueError(f"{namespace!r} is not an absolute IRI, so it cannot be a namespace")
    return text


def _check_prefix(prefix: Any) -> str:
    from starlayer.graph.pretty import _PN_PREFIX

    if not isinstance(prefix, str) or not _PN_PREFIX.fullmatch(prefix):
        raise ValueError(f"{prefix!r} is not a valid prefix name")
    return prefix


def prefix_header(prefixes: Mapping[Any, Any] | Iterable[tuple[Any, Any]] | None, *, separator: str = "\n", sort: bool = False) -> str:
    """The ``PREFIX p: <namespace>`` lines of a prefix map (or ``(prefix, namespace)`` pairs), each ending with ``separator``: what goes in front of SPARQL or
    SRL text so its prefixed names resolve. Nothing is checked (``StarPrefixes.header`` is this for a checked map); ``sort`` orders the lines by prefix."""
    if not prefixes:
        return ""
    items = prefixes.items() if hasattr(prefixes, "items") else prefixes
    pairs = [(str(p), n.value if isinstance(n, ox.NamedNode) else str(n)) for p, n in items]
    if sort:
        pairs.sort()
    return "".join(f"PREFIX {p}: <{n}>{separator}" for p, n in pairs)


@has_help(groups=("Change", "Read", "Names", "SPARQL text", "As data"))
class StarPrefixes(MutableMapping):
    """A map of prefix name to namespace IRI that checks what it is given and writes and reads prefixed names."""

    __slots__ = ("_map",)

    def __init__(self, prefixes: Mapping[str, Any] | Iterable[tuple[str, Any]] | None = None) -> None:
        """Make a map from a mapping or ``(prefix, namespace)`` pairs; a namespace may be text, a ``Namespace`` or a ``NamedNode``."""
        self._map: dict[str, str] = {}
        if prefixes is not None:
            for prefix, namespace in prefixes.items() if hasattr(prefixes, "items") else prefixes:
                self[prefix] = namespace

    # ---- the mapping -------------------------------------------------------------------------------------------
    def __getitem__(self, prefix: str) -> str:
        return self._map[prefix]

    def __setitem__(self, prefix: str, namespace: Any) -> None:
        self._map[_check_prefix(prefix)] = _namespace_text(namespace)

    def __delitem__(self, prefix: str) -> None:
        del self._map[prefix]

    def __iter__(self) -> Iterator[str]:
        return iter(self._map)

    def __len__(self) -> int:
        return len(self._map)

    def __contains__(self, prefix: object) -> bool:
        return prefix in self._map

    def __eq__(self, other: object) -> bool:
        if isinstance(other, StarPrefixes):
            return self._map == other._map
        if isinstance(other, Mapping):
            return self._map == {str(k): str(getattr(v, "value", v)) for k, v in other.items()}
        return NotImplemented

    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        return f"StarPrefixes({self._map!r})"

    def __copy__(self) -> StarPrefixes:
        return self.copy()

    def __reduce__(self) -> tuple[Any, ...]:
        return (StarPrefixes, (dict(self._map),))

    # ---- change ------------------------------------------------------------------------------------------------
    @documented(group="Change")
    def bind(self, prefix: str, namespace: Any, override: bool = True) -> None:
        """Bind ``prefix`` to ``namespace`` (text, a ``Namespace`` or a ``NamedNode``); ``override=False`` keeps an existing binding.
        A prefix that is not a Turtle ``PN_PREFIX`` (``''`` is the empty prefix) or a namespace that is not an absolute IRI raises ``ValueError``."""
        if not override and prefix in self._map:
            return
        self[prefix] = namespace

    @documented(group="Change")
    def unbind(self, prefix: str) -> bool:
        """Remove a binding; true when there was one."""
        return self._map.pop(prefix, None) is not None

    @documented(group="Change")
    def copy(self) -> StarPrefixes:
        """An independent map with the same bindings."""
        out = StarPrefixes()
        out._map = dict(self._map)
        return out

    @documented(group="Change")
    def merged(self, *others: Mapping[str, Any] | None) -> StarPrefixes:
        """A new map of this one then each of ``others`` in turn; a later map wins a prefix both bind. ``None`` is skipped."""
        out = self.copy()
        for other in others:
            if other:
                for prefix, namespace in other.items():
                    out[prefix] = namespace
        return out

    # ---- read --------------------------------------------------------------------------------------------------
    @documented(group="Read")
    def namespaces(self) -> Iterator[tuple[str, str]]:
        """``(prefix, namespace)`` pairs, both text, as rdflib's ``Graph.namespaces()`` gives them."""
        return iter(list(self._map.items()))

    @staticmethod
    @documented(group="Read")
    def of_graphs(*graphs: Any) -> StarPrefixes:
        """One map from the prefixes of ``graphs`` (graphs, views with ``namespaces()``, or prefix maps), the first that binds a prefix winning it. A ``None`` or a value with no prefixes adds nothing."""
        out = StarPrefixes()
        for graph in graphs:
            found = graph if isinstance(graph, Mapping) else getattr(graph, "prefixes", None)
            if found is None and hasattr(graph, "namespaces"):  # a view of a graph that offers the rdflib-style call only
                try:
                    found = dict(graph.namespaces())
                except (TypeError, ValueError):
                    found = None
            if found:
                for prefix, namespace in found.items():
                    if prefix not in out._map:
                        out[prefix] = namespace
        return out

    # ---- names -------------------------------------------------------------------------------------------------
    @documented(group="Names")
    def qname(self, iri: Any) -> str:
        """``prefix:local`` for an IRI (``local`` alone for the empty prefix), by the longest bound namespace that leaves a local name Turtle can write.
        The map is never changed: ``KeyError`` when no bound namespace fits (``compute_qname(generate=True)`` makes a prefix)."""
        prefix, _namespace, local = self.compute_qname(iri, generate=False)
        return f"{prefix}:{local}" if prefix else local

    @documented(group="Names")
    def compute_qname(self, iri: Any, generate: bool = True) -> tuple[str, str, str]:
        """``(prefix, namespace, local)`` for an IRI. With ``generate`` true an IRI no bound namespace fits gets a new ``ns1``, ``ns2``, ... prefix, bound here;
        with it false that is a ``KeyError``. ``FormatError`` when the IRI has no local name Turtle can write."""
        return qnames.compute_qname(self, iri, generate)

    @documented(group="Names")
    def expand(self, curie: str) -> ox.NamedNode:
        """The IRI of ``prefix:local``; ``<iri>`` and a name whose prefix is not bound but looks like a scheme are taken as they are. ``FormatError`` for text that is not a CURIE."""
        return qnames.expand_curie(self, curie)

    @documented(group="Names")
    def n3(self, term: Any) -> str:
        """The Turtle form of any term with its IRIs abbreviated by this map (``ex:alice``, ``"5"^^xsd:integer``, ``_:b0``); an IRI no namespace fits stays ``<iri>``. The map is never changed."""
        return qnames.n3(self, term)

    # ---- SPARQL text -------------------------------------------------------------------------------------------
    @documented(group="SPARQL text")
    def header(self, *, separator: str = "\n") -> str:
        """The ``PREFIX p: <namespace>`` lines of this map, each ending with ``separator``: what goes in front of SPARQL or SRL text so its prefixed names resolve."""
        return prefix_header(self._map, separator=separator)

    # ---- as data -----------------------------------------------------------------------------------------------
    @documented(group="As data")
    def to_dict(self) -> dict[str, str]:
        """The bindings as a plain ``{prefix: namespace}`` dict."""
        return dict(self._map)

    @documented(group="As data")
    def to_json(self, indent: int | None = 2) -> str:
        """The bindings as JSON text."""
        return json.dumps(self._map, indent=indent, ensure_ascii=False)

    @documented(group="As data")
    def to_table(self) -> str:
        """The bindings as aligned text, one line for each prefix in the map's order. Namespaces are written whole (they are the IRIs being defined), so there is no ``iris=``."""
        from starlayer.graph.show import table_text

        return table_text(*self._table_rows())

    @documented(group="As data")
    def to_csv(self) -> str:
        """The cells of ``to_table()`` as CSV text; namespaces are whole, so there is no ``iris=``."""
        from starlayer.graph.show import csv_text

        return csv_text(*self._table_rows())

    def _table_rows(self) -> tuple[list[str], list[list[str]]]:
        return ["prefix", "namespace"], [[prefix, namespace] for prefix, namespace in self._map.items()]
