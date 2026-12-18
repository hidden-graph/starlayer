"""``StarPrefixes``: the prefix map of a graph, a query or a rule set, and the one place that reads and writes prefixes.

A map of prefix name to namespace IRI (both ``str``). It checks what is written to it, abbreviates and expands names, and writes the
``PREFIX`` lines of SPARQL text, so code that needs a prefix operation calls it and does not repeat it. A ``StarGraph`` and a
``StarDataset`` hold one as ``.prefixes``; a graph and the dataset it came from share one object.

A map is in one of two states. INTERNAL: it holds its own bindings. EXTERNAL (``external`` is the map it follows): a graph made with
``prefixes=mine`` holds its own ``StarPrefixes`` that reads ``mine`` live, so the caller can keep one map for many graphs and edit it in
one place. The first change made through the following map copies the current bindings, makes it internal and then writes, so the
caller's map is never changed by a graph and a graph that has been edited stops following it (copy-on-write). A write that is refused
changes nothing and does not detach.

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

    __slots__ = ("_map", "_base")

    def __init__(self, prefixes: Mapping[str, Any] | Iterable[tuple[str, Any]] | None = None) -> None:
        """Make a map from a mapping or ``(prefix, namespace)`` pairs; a namespace may be text, a ``Namespace`` or a ``NamedNode``."""
        self._map: dict[str, str] = {}
        self._base: StarPrefixes | None = None
        if prefixes is not None:
            for prefix, namespace in prefixes.items() if hasattr(prefixes, "items") else prefixes:
                self[prefix] = namespace

    # ---- following ---------------------------------------------------------------------------------------------
    @classmethod
    def _following(cls, base: StarPrefixes) -> StarPrefixes:
        """A new map that reads ``base`` live until its first write."""
        out = cls()
        out._base = base
        return out

    def _bindings(self) -> dict[str, str]:
        """The one place every read goes through: the followed map's current bindings, else this map's own."""
        base = self._base
        return self._map if base is None else base._bindings()

    def _detach(self) -> None:
        """Take a copy of the followed map's current bindings and stop following it; the followed map is not touched."""
        if self._base is not None:
            self._map = dict(self._base._bindings())
            self._base = None

    @property
    @documented(group="Read")
    def external(self) -> StarPrefixes | None:
        """The map this one follows (a graph given ``prefixes=mine`` follows ``mine``), or ``None`` once it holds its own bindings. Following
        ends with the first change made through this map; the followed map is never changed by it."""
        return self._base

    # ---- the mapping -------------------------------------------------------------------------------------------
    def __getitem__(self, prefix: str) -> str:
        return self._bindings()[prefix]

    def __setitem__(self, prefix: str, namespace: Any) -> None:
        checked = _check_prefix(prefix), _namespace_text(namespace)  # a refused write does not detach
        self._detach()
        self._map[checked[0]] = checked[1]

    def __delitem__(self, prefix: str) -> None:
        if prefix not in self._bindings():
            raise KeyError(prefix)
        self._detach()
        del self._map[prefix]

    def __iter__(self) -> Iterator[str]:
        return iter(self._bindings())

    def __len__(self) -> int:
        return len(self._bindings())

    def __contains__(self, prefix: object) -> bool:
        return prefix in self._bindings()

    def __eq__(self, other: object) -> bool:
        if isinstance(other, StarPrefixes):
            return self._bindings() == other._bindings()
        if isinstance(other, Mapping):
            return self._bindings() == {str(k): str(getattr(v, "value", v)) for k, v in other.items()}
        return NotImplemented

    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        return f"StarPrefixes({self._bindings()!r})"

    def __copy__(self) -> StarPrefixes:
        return self.copy()

    def __reduce__(self) -> tuple[Any, ...]:
        return (StarPrefixes, (dict(self._bindings()),))

    @documented(group="Change")
    def update(self, other: Any = (), /, **kwargs: Any) -> None:  # type: ignore[override]
        """Bind every ``(prefix, namespace)`` of a mapping, pairs or keywords. All are checked before any is written, so a refused binding (``ValueError``) changes nothing."""
        items = other.items() if hasattr(other, "items") else other
        pairs = [(_check_prefix(p), _namespace_text(n)) for p, n in [*items, *kwargs.items()]]
        if pairs:
            self._detach()
            self._map.update(pairs)

    @documented(group="Change")
    def clear(self) -> None:
        """Remove every binding."""
        self._detach()
        self._map.clear()

    @documented(group="Change")
    def pop(self, prefix: str, *default: Any) -> Any:
        """Remove a binding and return its namespace; ``default`` when there is none, else ``KeyError``."""
        if prefix not in self._bindings():
            if default:
                return default[0]
            raise KeyError(prefix)
        self._detach()
        return self._map.pop(prefix)

    @documented(group="Change")
    def popitem(self) -> tuple[str, str]:
        """Remove and return the last ``(prefix, namespace)``; ``KeyError`` when the map is empty."""
        if not self._bindings():
            raise KeyError("popitem(): the map is empty")
        self._detach()
        return self._map.popitem()

    # ---- change ------------------------------------------------------------------------------------------------
    @documented(group="Change")
    def bind(self, prefix: str, namespace: Any, override: bool = True) -> None:
        """Bind ``prefix`` to ``namespace`` (text, a ``Namespace`` or a ``NamedNode``); ``override=False`` keeps an existing binding.
        A prefix that is not a Turtle ``PN_PREFIX`` (``''`` is the empty prefix) or a namespace that is not an absolute IRI raises ``ValueError``."""
        if not override and prefix in self._bindings():
            return
        self[prefix] = namespace

    @documented(group="Change")
    def unbind(self, prefix: str) -> bool:
        """Remove a binding; true when there was one."""
        if prefix not in self._bindings():
            return False
        del self[prefix]
        return True

    @documented(group="Change")
    def copy(self) -> StarPrefixes:
        """An independent, internal map with the same bindings (it does not follow what this one follows)."""
        out = StarPrefixes()
        out._map = dict(self._bindings())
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
        return iter(list(self._bindings().items()))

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
                    if prefix not in out._bindings():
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
    def expand_curie(self, curie: str) -> ox.NamedNode:
        """The IRI of ``prefix:local``; ``<iri>`` and a name whose prefix is not bound but looks like a scheme are taken as they are. ``FormatError`` for text that is not a CURIE."""
        return qnames.expand_curie(self, curie)

    @documented(group="Names")
    def qname_term(self, term: Any) -> str:
        """The Turtle form of any term with its IRIs abbreviated by this map (``ex:alice``, ``"5"^^xsd:integer``, ``_:b0``); an IRI no namespace fits stays ``<iri>``. The map is never changed."""
        return qnames.n3(self, term)

    # ---- SPARQL text -------------------------------------------------------------------------------------------
    @documented(group="SPARQL text")
    def header(self, *, separator: str = "\n") -> str:
        """The ``PREFIX p: <namespace>`` lines of this map, each ending with ``separator``: what goes in front of SPARQL or SRL text so its prefixed names resolve."""
        return prefix_header(self._bindings(), separator=separator)

    # ---- as data -----------------------------------------------------------------------------------------------
    @documented(group="As data")
    def to_dict(self) -> dict[str, str]:
        """The bindings as a plain ``{prefix: namespace}`` dict."""
        return dict(self._bindings())

    @documented(group="As data")
    def to_json(self, indent: int | None = 2) -> str:
        """The bindings as JSON text."""
        return json.dumps(self._bindings(), indent=indent, ensure_ascii=False)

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
        return ["prefix", "namespace"], [[prefix, namespace] for prefix, namespace in self._bindings().items()]
