"""What ``StarEntailment`` builds its entailed copies from: the build, the entry that records a copy, the keys, and the fingerprint.

A kept copy belongs to a ``StarEntailment`` object (``star_entailment.py``), not to the store: ``clear`` asks every object that holds
copies of a store to let go. Staleness is judged by the write count of the store (``StoreVersion.stamp()``): a write made through
this package moves it; a write on a raw ``pyoxigraph.Store`` reference does not, and needs ``union.touch()`` (``as_store()`` does it first).

An entry is keyed by what the wrapper reads (a graph, or a dataset and whether its default graph is the union), the set of regimes,
the engine (``OWL-Direct`` only; the timeout is not part of the key), and the ontology graph the closure also read. A copy is always made as
if inconsistency were only reported (an inconsistent closure holds its ``err:ErrorMessage`` node) and the entry keeps the reasoner's
texts, so a call that raises on inconsistency raises them again from a kept copy. A larger regime set is never used for a smaller one. At
most ``MAX_ENTRIES`` entries are kept per object and store, the least recently used one is dropped first.

The copy is a ``StarGraph`` / ``StarDataset`` of its own store, so it is read-only for the callers: nothing may write to it.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import pyoxigraph as ox

from starlayer.graph.execution import union

#: entailed copies kept per store
MAX_ENTRIES = 4


class _Entry:
    """One kept copy, with the write count of its store (and of its ontology graph) at the time it was made."""

    __slots__ = ("base", "copy", "errors", "ont_hold", "ont_stamp", "stamp")

    def __init__(self, copy: Any, stamp: Any, ont_stamp: Any, ont_hold: Any, errors: tuple[str, ...] = (), base: Any = None) -> None:
        self.copy = copy
        self.base = base  # the data graph's own resolved copy this entry was built on (held, compared by identity), or None when it follows nothing
        self.errors = errors  # the inconsistency texts the closure found (what a raising call raises); empty when consistent
        self.stamp = stamp
        self.ont_stamp = ont_stamp
        self.ont_hold = ont_hold  # the ontology's StoreVersion: held so that its ``id`` in the key is not reused


def clear(graph: Any) -> None:
    """Drop the entailed copies of every ``StarEntailment`` object that holds any for the store of ``graph`` (the shared defaults included)."""
    from starlayer.graph.entailment import star_entailment

    star_entailment.clear_in(graph)


def _view_key(graph: Any) -> tuple:
    """What a wrapper reads of its store: its graph, or the whole store with the default graph alone or as the union."""
    from starlayer.graph.core import StarDataset

    if isinstance(graph, StarDataset):
        return ("dataset", graph.default_union)
    return ("graph", graph.identifier)


def content_fingerprint(triples: Iterable[Any]) -> tuple[int, int]:
    """How many triples there are and a hash of their set (the sum of their hashes, wrapped to 64 bits)."""
    count = total = 0
    for t in triples:
        count += 1
        total += hash(t)
    return count, total & 0xFFFFFFFFFFFFFFFF


def _ont_identity(ont_graph: Any) -> tuple[tuple, Any, Any, Any]:
    """``(key part, stamp, version held, triples)`` of the ontology graph: a graph by its store (its write count is checked like the
    data's), an iterable of triples by a fingerprint of its content (which is then part of the key)."""
    if ont_graph is None:
        return (), None, None, None
    if hasattr(ont_graph, "store"):
        version = union.version_of(ont_graph.store)
        return ("ont", id(version), _view_key(ont_graph)), version.stamp(), version, None
    triples = list(ont_graph)
    return ("ont-triples", content_fingerprint(triples)), None, None, triples


def _ont_triples(ont_graph: Any, held: Any) -> list:
    return held if held is not None else list(ont_graph.triples((None, None, None)))


def _share_prefixes(copy: Any, graph: Any) -> None:
    """The prefixes bound to ``graph`` since the copy was made count too (a copy is shared by wrappers of one store: the last caller's win)."""
    copy.prefixes.clear()
    copy.prefixes.update(graph.prefixes)


def build_entailed_copy(graph: Any, regimes: frozenset[str], *, engine: str, timeout: Any, ont: list | None = None, merge: list | None = None, errors: list[str] | None = None) -> Any:
    """A copy of the whole store (every graph, empty named ones too) with what ``regimes`` entail added to the graph ``graph`` reads.
    On a dataset each non-empty named graph also gets what the regimes entail from that graph alone (one reasoner run per graph), so
    ``GRAPH <g> { }`` patterns see it. ``ont`` (triples) is read by every run and not copied, unless ``merge`` (the ontology triples a query or rule set also reads) is given: those are added to the graph ``graph`` reads, with what is entailed. ``graph``'s store is not changed. The inconsistency texts the closures found (``infer.inconsistency_messages``, every graph's run)
    are appended to ``errors``; an inconsistent closure is not an error here, its error node is in the copy."""
    from starlayer.graph import core
    from starlayer.graph.entailment import infer as ent

    def entailed(of: Any) -> set[tuple[Any, Any, Any]]:
        if ont:
            combined = core.StarGraph()
            combined.extend(list(of.triples()))
            combined.extend(ont)
            of = combined
        found = ent._delta_for(of, regimes, engine, timeout)
        if errors is not None:
            errors.extend(m for m in ent.inconsistency_messages(found) if m not in errors)
        return found

    delta = entailed(graph) if regimes else set()
    store = ox.Store()
    store.extend(graph.store)
    for name in graph.ox.named_graphs():
        store.add_graph(name)
    if isinstance(graph, core.StarDataset):
        copy: Any = core.StarDataset(store=store, default_union=graph.default_union, prefixes=dict(graph.prefixes))
        for name in graph.ox.named_graphs():
            view = core._sharing(core.StarGraph(graph.store, identifier=name), graph)
            if regimes and len(view):
                store.extend(copy._quad(t, name) for t in entailed(view))
    else:
        copy = core.StarGraph(store=store, identifier=graph.identifier, prefixes=dict(graph.prefixes))
    g = copy._add_graph()
    if merge:
        store.extend(copy._quad(t, g) for t in merge)
    store.extend(copy._quad(t, g) for t in delta)  # not copy.extend(): that counts as a write
    return copy




def ontology_for(ont_graph: Any, imported: Any) -> Any:
    """What the reasoner reads besides the data: the triples the imports loaded, with ``ont_graph``'s own when there are both. ``ont_graph``
    itself when there is nothing imported (a graph is kept as one, so ``cache="auto"`` sees a change to it); ``None`` when there is neither."""
    from starlayer.graph.entailment import infer as ent

    if ont_graph is None:
        return list(imported) if imported else None
    if imported:
        return list(imported) + ent._ontology_triples(ont_graph)
    return ont_graph


__all__ = ["MAX_ENTRIES", "build_entailed_copy", "clear", "content_fingerprint", "ontology_for"]
