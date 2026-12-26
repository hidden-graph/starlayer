"""``StarPrefixSet``: the prefix set of a graph, a query or a rule set, and the one place that reads and writes prefixes.

A map of prefix name to namespace IRI (both ``str``). It checks what is written to it, abbreviates and expands names, and writes the
``PREFIX`` lines of SPARQL text, so code that needs a prefix operation calls it and does not repeat it. A ``StarGraph`` and a
``StarDataset`` hold one as ``.prefixes``; a graph and the dataset it came from share one object.

A set an object holds is INTERNAL (the object made it, from a dict, pairs or nothing, and ``.prefixes`` is that set, fully editable) or
SHARED (the caller gave the object a ``StarPrefixSet``: any number of objects can hold one set and all see every change to it). ``.prefixes`` of
an object with a shared set is a read-only view of it (``readonly`` is true; every write raises ``ExecutionError`` kind ``"shared"``), so the set
is changed through the ``StarPrefixSet`` the caller holds, which is not guarded.

Two roles, kept apart: a graph's prefixes say how its data is written (parsed, serialized, shown), and a query's or rule set's prefixes
say what its text means. Text takes prefixes from its own ``PREFIX`` lines, then from an explicit argument, then, for a prefix it uses
and those did not resolve, from the graph it is created on and then from ``DEFAULT_PREFIX_SET`` (a ``StarPrefixSet``, empty by default, that is
only read: to resolve text, and as the fallback of the writers ``serialize`` and ``to_json`` / ``to_table`` / ``to_csv``, and never bound to an object; the methods of this class use its own bindings only); see ``resolve_text_prefixes`` and ``qnames.writing_prefixes``.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator, Mapping, MutableMapping
from typing import Any

import pyoxigraph as ox

from starlayer.errors import ExecutionError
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
    SRL text so its prefixed names resolve. Nothing is checked (``StarPrefixSet.header`` is this for a checked map); ``sort`` orders the lines by prefix."""
    if not prefixes:
        return ""
    items = prefixes.items() if hasattr(prefixes, "items") else prefixes
    pairs = [(str(p), n.value if isinstance(n, ox.NamedNode) else str(n)) for p, n in items]
    if sort:
        pairs.sort()
    return "".join(f"PREFIX {p}: <{n}>{separator}" for p, n in pairs)


@has_help(groups=("Read", "Change", "Shorten and expand", "Settings", "As data"),
          default_groups={"get": "Read", "items": "Read", "keys": "Read", "values": "Read", "setdefault": "Change"})
class StarPrefixSet(MutableMapping):
    """A map of prefix name to namespace IRI that checks what it is given and writes and reads prefixed names. ``SETTINGS`` names its one setting, ``"prefixes"``,
    the constructor argument (the bindings themselves: read them as the mapping). ``from_dict()`` / ``from_json()`` read what ``to_dict()`` / ``to_json()`` wrote."""

    #: the names of this object's settings (the constructor arguments that are settings)
    SETTINGS = ("prefixes",)
    __slots__ = ("_map",)

    def __init__(self, prefixes: Mapping[str, Any] | Iterable[tuple[str, Any]] | None = None) -> None:
        """Make a set from a mapping or ``(prefix, namespace)`` pairs; a namespace may be text, a ``Namespace`` or a ``NamedNode``."""
        self._map: dict[str, str] = {}
        if prefixes is not None:
            for prefix, namespace in prefixes.items() if hasattr(prefixes, "items") else prefixes:
                self[prefix] = namespace

    @property
    @documented(group="Read")
    def readonly(self) -> bool:
        """Whether this is the read-only view an object gives of a set it shares (every write raises), not a set that can be changed."""
        return False

    def _view(self) -> StarPrefixSet:
        """A read-only view that reads this set's bindings live (the view shares the dict, which is only ever changed in place)."""
        out = object.__new__(_PrefixView)
        out._map = self._map
        out._source = self
        return out

    def _target(self) -> StarPrefixSet:
        """The set a view reads, or this set when it is not a view."""
        return self

    # ---- the mapping -------------------------------------------------------------------------------------------
    def __getitem__(self, prefix: str) -> str:
        return self._map[prefix]

    def __setitem__(self, prefix: str, namespace: Any) -> None:
        self._map[_check_prefix(prefix)] = _namespace_text(namespace)

    def __delitem__(self, prefix: str) -> None:
        if prefix not in self._map:
            raise KeyError(prefix)
        del self._map[prefix]

    def __iter__(self) -> Iterator[str]:
        return iter(self._map)

    def __len__(self) -> int:
        return len(self._map)

    def __contains__(self, prefix: object) -> bool:
        return prefix in self._map

    def __eq__(self, other: object) -> bool:
        if isinstance(other, StarPrefixSet):
            return self._map == other._map
        if isinstance(other, Mapping):
            return self._map == {str(k): str(getattr(v, "value", v)) for k, v in other.items()}
        return NotImplemented

    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        return f"StarPrefixSet({self._map!r})"

    def __copy__(self) -> StarPrefixSet:
        return self.copy()

    def __reduce__(self) -> tuple[Any, ...]:
        return (StarPrefixSet, (dict(self._map),))

    @documented(group="Change")
    def update(self, other: Any = (), /, **kwargs: Any) -> None:  # type: ignore[override]
        """Bind every ``(prefix, namespace)`` of a mapping, pairs or keywords. All are checked before any is written, so a refused binding (``ValueError``) changes nothing."""
        items = other.items() if hasattr(other, "items") else other
        pairs = [(_check_prefix(p), _namespace_text(n)) for p, n in [*items, *kwargs.items()]]
        if pairs:
            self._map.update(pairs)

    @documented(group="Change")
    def clear(self) -> None:
        """Remove every binding."""
        self._map.clear()

    @documented(group="Change", example='from starlayer.graph import StarPrefixSet; p = StarPrefixSet({"a": "http://a/"}); p.set_prefixes({"b": "http://b/"}); dict(p)')
    def set_prefixes(self, prefixes: Any = ()) -> None:
        """Make the set hold exactly these ``prefixes`` (a mapping or ``(prefix, namespace)`` pairs, a ``StarPrefixSet`` too) and nothing it held before. The new bindings are checked
        first, so a refused one (``ValueError``) leaves the set as it was. It changes the set in place, so every object that shares it sees the new bindings; it is how a set
        that has no name to assign to, such as ``DEFAULT_PREFIX_SET``, is given a whole mapping."""
        items = prefixes.items() if hasattr(prefixes, "items") else prefixes
        pairs = [(_check_prefix(p), _namespace_text(n)) for p, n in items]
        self._map.clear()
        self._map.update(pairs)

    @documented(group="Change")
    def pop(self, prefix: str, *default: Any) -> Any:
        """Remove a binding and return its namespace; ``default`` when there is none, else ``KeyError``."""
        if prefix not in self._map:
            if default:
                return default[0]
            raise KeyError(prefix)
        return self._map.pop(prefix)

    @documented(group="Change")
    def popitem(self) -> tuple[str, str]:
        """Remove and return the last ``(prefix, namespace)``; ``KeyError`` when the map is empty."""
        if not self._map:
            raise KeyError("popitem(): the map is empty")
        return self._map.popitem()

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
        if prefix not in self._map:
            return False
        del self[prefix]
        return True

    @documented(group="Change")
    def copy(self) -> StarPrefixSet:
        """An independent, changeable set with the same bindings (also of a read-only view)."""
        out = StarPrefixSet()
        out._map.update(self._map)
        return out

    @documented(group="Change")
    def merged(self, *others: Mapping[str, Any] | None) -> StarPrefixSet:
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
    def of_graphs(*graphs: Any) -> StarPrefixSet:
        """One map from the prefixes of ``graphs`` (graphs, views with ``namespaces()``, or prefix maps), the first that binds a prefix winning it. A ``None`` or a value with no prefixes adds nothing."""
        out = StarPrefixSet()
        for graph in graphs:
            found = graph if isinstance(graph, Mapping) else getattr(graph, "prefixes", None)
            if found is None and hasattr(graph, "namespaces"):  # a view of a graph that offers the rdflib-style call only
                try:
                    found = dict(graph.namespaces())
                except (TypeError, ValueError):
                    found = None
            if found:
                for prefix, namespace in found.items():
                    if prefix not in out:
                        out[prefix] = namespace
        return out

    # ---- names -------------------------------------------------------------------------------------------------
    @documented(group="Shorten and expand")
    def qname(self, iri: Any) -> str:
        """``prefix:local`` for an IRI (``local`` alone for the empty prefix), by the longest namespace that leaves a local name Turtle can write: this map's, then
        ``DEFAULT_PREFIX_SET``'s for a prefix name the map does not bind. The map is never changed: ``KeyError`` when none fits (``compute_qname(generate=True)`` makes a prefix)."""
        prefix, _namespace, local = self.compute_qname(iri, generate=False)
        return f"{prefix}:{local}" if prefix else local

    @documented(group="Shorten and expand")
    def compute_qname(self, iri: Any, generate: bool = True) -> tuple[str, str, str]:
        """``(prefix, namespace, local)`` for an IRI, from this map and then ``DEFAULT_PREFIX_SET`` (a default prefix is returned, never bound here). With ``generate`` true an
        IRI no namespace fits gets a new ``ns1``, ``ns2``, ... prefix, bound here; with it false that is a ``KeyError``. ``FormatError`` when the IRI has no local name Turtle can write."""
        try:
            return qnames.compute_qname(qnames.writing_prefixes(self), iri, False)
        except KeyError:
            if not generate:
                raise
        return qnames.compute_qname(self, iri, True)

    @documented(group="Shorten and expand")
    def expand_curie(self, curie: str) -> ox.NamedNode:
        """The IRI of ``prefix:local``, from this map and then ``DEFAULT_PREFIX_SET``; ``<iri>`` and a name whose prefix is not bound but looks like a scheme are taken as they are. ``FormatError`` for text that is not a CURIE."""
        return qnames.expand_curie(qnames.writing_prefixes(self), curie)

    @documented(group="Shorten and expand")
    def namespace(self, prefix: str) -> Any:
        """The ``Namespace`` of ``prefix``, from this map and then ``DEFAULT_PREFIX_SET``: ``prefixes.namespace("ex").alice`` is the IRI that ``ex:alice`` stands for. ``KeyError`` when neither binds the prefix."""
        from starlayer.graph.namespaces import Namespace

        found = qnames.writing_prefixes(self).get(prefix)
        if found is None:
            raise KeyError(f"no namespace is bound for the prefix {prefix!r}")
        return Namespace(str(found))

    @documented(group="Shorten and expand")
    def qname_term(self, term: Any) -> str:
        """The Turtle form of any term with its IRIs abbreviated by this map and then ``DEFAULT_PREFIX_SET`` (``ex:alice``, ``"5"^^xsd:integer``, ``_:b0``); an IRI no namespace fits stays ``<iri>``. The map is never changed."""
        return qnames.n3(qnames.writing_prefixes(self), term)

    # ---- SPARQL text -------------------------------------------------------------------------------------------
    @documented(group="As data")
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

    @classmethod
    def from_dict(cls, data: Any) -> StarPrefixSet:
        """The set ``to_dict()`` described: ``{prefix: namespace}``. A value of the wrong type is the constructor's ``TypeError``."""
        from starlayer.graph import from_data

        return cls(dict(from_data.mapping(cls, data)))

    @classmethod
    def from_json(cls, text: str) -> StarPrefixSet:
        """The set ``to_json()`` wrote. Text that is not JSON is ``FormatError`` kind ``"settings"``."""
        from starlayer.graph import from_data

        return cls.from_dict(from_data.parse_json(cls, text))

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


_SHARED_MESSAGE = ("these prefixes are shared (a StarPrefixSet was given to this graph); change them through that StarPrefixSet, "
                   "or give the graph its own with `graph.prefixes = {...}`")


def shared_prefixes_error() -> ExecutionError:
    """The error of a write through the read-only view of a shared set (``g.prefixes``, ``g.bind()``, ``g.unbind()``)."""
    return ExecutionError(_SHARED_MESSAGE, kind="shared", context="prefixes")


class _PrefixView(StarPrefixSet):
    """The read-only view of a shared ``StarPrefixSet``: reads see the set live, every write raises ``shared_prefixes_error()``."""

    __slots__ = ("_source",)

    @property
    def readonly(self) -> bool:
        return True

    def _view(self) -> StarPrefixSet:
        return self._source._view()

    def _target(self) -> StarPrefixSet:
        return self._source

    def __setitem__(self, prefix: str, namespace: Any) -> None:
        raise shared_prefixes_error()

    def __delitem__(self, prefix: str) -> None:
        raise shared_prefixes_error()

    def update(self, other: Any = (), /, **kwargs: Any) -> None:  # type: ignore[override]
        raise shared_prefixes_error()

    def clear(self) -> None:
        raise shared_prefixes_error()

    def set_prefixes(self, prefixes: Any = ()) -> None:
        raise shared_prefixes_error()

    def pop(self, prefix: str, *default: Any) -> Any:
        raise shared_prefixes_error()

    def popitem(self) -> tuple[str, str]:
        raise shared_prefixes_error()

    def setdefault(self, prefix: str, default: Any = None) -> Any:
        raise shared_prefixes_error()

    def bind(self, prefix: str, namespace: Any, override: bool = True) -> None:
        raise shared_prefixes_error()

    def unbind(self, prefix: str) -> bool:
        raise shared_prefixes_error()
