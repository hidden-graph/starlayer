"""``followed``, ``refresh``: the imports-resolved copy a graph keeps of itself when its ``follow_imports`` is true (#226, stage 1).

A ``StarGraph`` or ``StarDataset`` with ``follow_imports=True`` owns its imports: every action that reads it reads ``followed(graph)``, which is the
graph itself when it follows nothing and otherwise a read-only copy that holds the graph's triples and the triples of the transitive ``owl:imports``
closure. Nothing outside the graph switches this on or off (not an entailment object, a processor or a rule set), and the graph itself never gains
the imported triples: ``len``, iteration and ``serialize()`` show only what was added to it.

**Where it lives.** One entry per (what the graph reads, its ``imports_loader``, its ``ignore_imports``) in ``StoreVersion.followed``, which belongs
to the store, so a write through any wrapper of the store makes every entry stale and a dataset and its ``graph()`` views share one cache. An entry
holds the kept DOCUMENTS (the answers of the loader, keyed by import IRI, blank nodes already standardized apart) and the merged COPY. The copy is
built lazily on first use, rebuilt after a write from the kept documents without calling the loader, and a document is fetched again only when it is
new (the closure names an IRI that was not kept) or after ``refresh_imports()``. A failure (``ExecutionError`` kind ``"import"``) is never kept.

**Where the imports sit in the copy.** In the DEFAULT graph of the copy, never in a named graph of the user's. A dataset reads the union (or the default
graph with ``default_union=False``) and its copy is a dataset with the same ``default_union``; a ``StarGraph`` reads one graph, and the copy of one
named graph ``g`` is a default-graph ``StarGraph`` whose default graph holds the triples of ``g`` and the imports declared in ``g`` (the other graphs'
imports do not leak), while the named graphs of the copy are those of the store, so ``GRAPH <g> { }`` shows ``g`` alone.

**Blank nodes.** Each imported document gets its own blank-node labels (OWL 2 Syntax 3.4: anonymous individuals of the imported ontologies are
standardized apart), so a loader that returns one graph object for two IRIs, or documents that use the same labels, cannot join their blank nodes.
The new labels are a hash of the document IRI and the old label: the same on every build and in every process.
"""

from __future__ import annotations

import hashlib
import threading
from collections import OrderedDict
from collections.abc import Callable
from typing import Any

import pyoxigraph as ox

from starlayer.graph.imports import (
    ImportProblems,
    _declared,
    _triples,
    call_loader,
    resolve_or_raise,
)

#: followed copies kept per store (each holds a copy of the store), the least recently used one dropped first
MAX_KEPT = 4


class _Document:
    """What a loader returned for one import, as the merge reads it: triples with their blank nodes already standardized apart."""

    __slots__ = ("_triples",)

    def __init__(self, triples: list[tuple[Any, Any, Any]]) -> None:
        self._triples = triples

    def triples(self, pattern: tuple = (None, None, None)) -> list[tuple[Any, Any, Any]]:
        return [t for t in self._triples if all(want is None or want == have for want, have in zip(pattern, t, strict=False))]


class _Entry:
    __slots__ = ("copy", "loader", "stamp")

    def __init__(self, stamp: Any, copy: Any, loader: Any) -> None:
        self.stamp = stamp
        self.copy = copy  # the merged copy, or None when the closure adds nothing (the graph is then its own view)
        self.loader = loader  # held, so its ``id`` in the key is not reused


class FollowedCache:
    """The followed copies of the graphs of one store (``StoreVersion.followed``), one lock for all of them: a loader runs at most once for
    a graph two threads ask for together (it is called with the lock held, so it must not wait on a thread that asks this store)."""

    __slots__ = ("documents", "entries", "lock")

    def __init__(self) -> None:
        self.entries: OrderedDict[tuple, _Entry] = OrderedDict()
        #: the fetched documents per loader (by ``id``, the loader held with them): import IRI -> document. One loader's answers serve every graph of
        #: the store that uses it (a dataset and its ``graph()`` views), and are kept across writes
        self.documents: dict[int | None, tuple[Any, dict[Any, _Document]]] = {}
        self.lock = threading.RLock()


def _label(iri: Any, label: str) -> str:
    return "i" + hashlib.sha1(f"{iri.value}\n{label}".encode()).hexdigest()[:24]


def _apart(term: Any, iri: Any) -> Any:
    if isinstance(term, ox.BlankNode):
        return ox.BlankNode(_label(iri, term.value))
    if isinstance(term, ox.Triple):
        return ox.Triple(_apart(term.subject, iri), term.predicate, _apart(term.object, iri))
    return term


def _snapshot(result: Any, iri: Any) -> _Document:
    """The document ``result`` is now (a loader may change or reuse its graph later), blank nodes renamed for ``iri`` alone."""
    return _Document([(_apart(s, iri), p, _apart(o, iri)) for s, p, o in _triples(result)])


def _key(g: Any) -> tuple | None:
    from starlayer.graph.core import StarDataset, StarGraph

    if isinstance(g, StarDataset):
        read: tuple = ("dataset", g.default_union)
    elif isinstance(g, StarGraph):
        read = ("graph", g.identifier)
    else:
        return None
    loader = g.imports_loader
    return (read, id(loader) if loader is not None else None)


def _cache_of(version: Any) -> FollowedCache:
    from starlayer.graph.execution import union

    with union._lock:
        if version.followed is None:
            version.followed = FollowedCache()
        return version.followed


def follows(g: Any) -> bool:
    """Whether ``g`` is a graph that follows its imports: ``follow_imports`` is true and ``ignore_imports`` is not."""
    return bool(getattr(g, "follow_imports", False)) and not getattr(g, "ignore_imports", None) and _key(g) is not None


def followed(g: Any, *, collect: ImportProblems | None = None) -> Any:
    """What an action reads of ``g``: ``g`` itself when it does not follow its imports (``follow_imports`` false, ``ignore_imports`` true, or
    nothing to load), else the kept imports-resolved copy (see the module docstring). Every import must be satisfied (present, built in, or
    loaded by ``g.imports_loader``) or ``ExecutionError`` kind ``"import"`` is raised with every unresolved IRI on ``error.unresolved``; with
    ``collect`` the error is added there instead and ``g`` is returned, so the caller raises once for every kind of import (``ImportProblems``)."""
    if not follows(g):
        return g
    key = _key(g)
    version = g._version
    cache = _cache_of(version)
    with cache.lock:
        stamp = version.stamp()  # before the loader runs: a write that lands during it leaves the copy stale
        entry = cache.entries.get(key)
        if entry is not None and entry.stamp == stamp:
            cache.entries.move_to_end(key)
        else:
            entry = _rebuild(g, key, entry, stamp, collect)
            if entry is None:
                return g
        if entry.copy is None:
            return g
        entry.copy.prefixes.clear()  # a copy is shared by the wrappers of one store: the prefixes of the last caller count
        entry.copy.prefixes.update(g.prefixes)
        return entry.copy


def _rebuild(g: Any, key: tuple, old: _Entry | None, stamp: Any, collect: ImportProblems | None) -> _Entry | None:
    loader: Callable[..., Any] | None = g.imports_loader
    cache = _cache_of(g._version)
    held = cache.documents.get(id(loader) if loader is not None else None)
    kept = held[1] if held is not None else {}
    if held is None:
        cache.documents[id(loader) if loader is not None else None] = (loader, kept)

    def load(iri: Any, kind: str = "graph") -> Any:
        if iri in kept:
            return kept[iri]
        result = call_loader(loader, iri, kind)
        if result is None or not hasattr(result, "triples") or isinstance(result, (str, bytes)):
            return result  # ``check_loaded`` says what is wrong with it
        kept[iri] = _snapshot(result, iri)
        return kept[iri]

    problems = ImportProblems()
    imported = resolve_or_raise(g, load if loader is not None else None, False, collect=problems)
    if problems:
        cache.entries.pop(key, None)  # a failure is not kept
        if collect is None:
            problems.raise_if_any()
        for error in problems.errors:
            collect.add(error)
        return None
    copy = _build(g, imported) if imported else None
    entry = _Entry(stamp, copy, loader)
    cache.entries[key] = entry
    cache.entries.move_to_end(key)
    while len(cache.entries) > MAX_KEPT:
        cache.entries.popitem(last=False)
    return entry


def _build(g: Any, imported: Any) -> Any:
    """The copy of ``g``'s store with the imported triples in the default graph (see the module docstring)."""
    from starlayer.graph import core

    store = ox.Store()
    default = ox.DefaultGraph()
    own: list[Any] = []
    if isinstance(g, core.StarDataset):
        store.extend(g.store)
    else:
        name = g.identifier
        if isinstance(name, ox.DefaultGraph):
            store.extend(g.store)
        else:  # a named graph is read as the default graph of the copy; the store's own default graph is not part of what it reads
            store.extend(q for q in g.store if not isinstance(q.graph_name, ox.DefaultGraph))
            own = list(g.triples((None, None, None)))
    for graph_name in g.store.named_graphs():
        store.add_graph(graph_name)
    if isinstance(g, core.StarDataset):
        copy: Any = core.StarDataset(store=store, default_union=g.default_union, prefixes=dict(g.prefixes))
    else:
        copy = core.StarGraph(store=store, prefixes=dict(g.prefixes))
    store.extend(copy._quad(t, default) for t in own)
    store.extend(copy._quad(t, default) for t in imported)  # not copy.extend(): that counts as a write
    return copy


def base_and_ontology(g: Any, ont_graph: Any = None, imports_loader: Callable[..., Any] | None = None, ignore_imports: bool | None = None,
                      follow: bool = True) -> tuple[Any, frozenset]:
    """``(base, ontology imports)`` of one call: what ``g`` reads (``followed(g)``) and the triples the imports of ``ont_graph`` load (the
    entailment's ``imports_loader``, ``ignore_imports`` and ``follow_imports``). Both are resolved before either is used and every unresolved
    IRI is on the one error that is raised."""
    from starlayer.graph.imports import ontology_imports

    problems = ImportProblems()
    base = followed(g, collect=problems)
    ontology = ontology_imports(ont_graph, imports_loader, ignore_imports, follow=follow, collect=problems)
    problems.raise_if_any()
    return base, ontology


def refresh(g: Any) -> None:
    """Drop what ``g`` keeps of its imports: the documents and the merged copy of every entry that reads what ``g`` reads. The next action
    loads the imports again."""
    key = _key(g)
    version = getattr(g, "_version", None)
    if key is None or version is None or version.followed is None:
        return
    cache = version.followed
    with cache.lock:
        for k in [k for k in cache.entries if k[0] == key[0]]:
            del cache.entries[k]
        cache.documents.pop(id(g.imports_loader) if g.imports_loader is not None else None, None)


def declared(g: Any) -> tuple[Any, ...]:
    """The ``owl:imports`` objects ``g`` itself declares (it resolves nothing)."""
    return _declared(g)


__all__ = ["MAX_KEPT", "base_and_ontology", "declared", "follows", "followed", "refresh"]
