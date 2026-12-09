"""``PendingView``: a data graph as it would be after a change, without copying or writing it.

A change is two sets of triples, the ones to insert and the ones to delete. The view answers every question the validator asks of the data as
``(base - deleted) + inserted``, so a failed check leaves nothing to undo and nothing for another reader to see. It is the pending-change sibling
of ``rules.InferredView``, which adds inferred triples to a base in the same way. ``base`` is never modified.

SPARQL constraints run in the SPARQL engine, which needs a real store, so ``sparql_query`` builds a combined copy the first time one is needed
(small when the check is scoped to a node, the whole graph for a check of the whole graph).

Inserted literals go through ``stored_form`` first: Oxigraph keeps some literals in a canonical form (``"+1"^^xsd:integer`` as ``"1"``), so the check
has to see what would be stored.
"""

from __future__ import annotations

import threading
from collections.abc import Iterable, Iterator, Mapping
from typing import Any

import pyoxigraph as ox

from starlayer.shacl.engine.interface import Solutions

Triple = tuple[Any, Any, Any]
_RDF_FIRST = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#first")
_RDF_REST = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#rest")
_RDF_NIL = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#nil")

_SCRATCH = ox.Store()
_SCRATCH_LOCK = threading.Lock()
_S, _P = ox.NamedNode("http://example.org/scratch#s"), ox.NamedNode("http://example.org/scratch#p")


def stored_form(term: Any) -> Any:
    """``term`` as the store would hold it: a literal makes a round trip through a scratch store, anything else is itself."""
    if not isinstance(term, ox.Literal):
        return term
    with _SCRATCH_LOCK:
        _SCRATCH.add(ox.Quad(_S, _P, term, ox.DefaultGraph()))
        try:
            back = next(iter(_SCRATCH.quads_for_pattern(_S, _P, None, None)), None)
            return back.object if back is not None else term
        finally:
            _SCRATCH.clear()


class PendingView:
    """``base`` with ``deleted`` triples left out and ``inserted`` triples added, as a ``GraphView`` and ``SparqlCapable``. Engine terms in and out."""

    engine_terms = True

    @property
    def preserves_lexical_forms(self) -> bool:
        return getattr(self.base, "preserves_lexical_forms", True)

    def __init__(self, base: Any, inserted: Iterable[Triple] = (), deleted: Iterable[Triple] = ()) -> None:
        self.base = base
        self._deleted: frozenset[Triple] = frozenset(t for t in deleted if t in base)  # a triple the base does not hold has nothing to take away
        self._inserted: set[Triple] = set()
        self._index: tuple[dict, dict, dict] = ({}, {}, {})
        for s, p, o in inserted:
            triple = (s, p, stored_form(o))
            if triple in self._deleted or triple in base or triple in self._inserted:
                continue  # already there
            self._inserted.add(triple)
            for idx, term in zip(self._index, triple, strict=True):
                idx.setdefault(term, set()).add(triple)
        self._mat: Any = None

    @property
    def inserted(self) -> frozenset[Triple]:
        """The triples this view adds to the base."""
        return frozenset(self._inserted)

    @property
    def deleted(self) -> frozenset[Triple]:
        """The triples of the base this view leaves out."""
        return self._deleted

    # -- GraphView
    def _inserted_matching(self, s: Any, p: Any, o: Any) -> Iterator[Triple]:
        bound = [(idx, t) for idx, t in zip(self._index, (s, p, o), strict=True) if t is not None]
        if not bound:
            yield from list(self._inserted)
            return
        for tr in list(min((idx.get(t, set()) for idx, t in bound), key=len)):
            if (s is None or tr[0] == s) and (p is None or tr[1] == p) and (o is None or tr[2] == o):
                yield tr

    def triples(self, pattern: tuple[Any, Any, Any]) -> Iterator[Triple]:
        """The base's matches that are not deleted, then the inserted ones."""
        s, p, o = pattern
        for triple in self.base.triples((s, p, o)):
            if triple not in self._deleted:
                yield triple
        yield from self._inserted_matching(s, p, o)

    def objects(self, subject: Any = None, predicate: Any = None) -> Iterator[Any]:
        seen: set = set()
        for _s, _p, o in self.triples((subject, predicate, None)):
            if o not in seen:
                seen.add(o)
                yield o

    def predicates(self, subject: Any = None, object: Any = None) -> Iterator[Any]:  # noqa: A002
        seen: set = set()
        for _s, p, _o in self.triples((subject, None, object)):
            if p not in seen:
                seen.add(p)
                yield p

    def subjects(self, predicate: Any = None, object: Any = None) -> Iterator[Any]:  # noqa: A002
        seen: set = set()
        for s, _p, _o in self.triples((None, predicate, object)):
            if s not in seen:
                seen.add(s)
                yield s

    def predicate_objects(self, subject: Any = None) -> Iterator[tuple[Any, Any]]:
        for _s, p, o in self.triples((subject, None, None)):
            yield p, o

    def namespaces(self) -> Iterator[tuple[str, str]]:
        return iter(self.base.namespaces())

    def items(self, head: Any) -> Iterator[Any]:
        """The members of the RDF list at ``head``."""
        seen: set = set()
        while head is not None and head != _RDF_NIL and head not in seen:
            seen.add(head)
            first = next(self.objects(head, _RDF_FIRST), None)
            if first is None:
                return
            yield first
            head = next(self.objects(head, _RDF_REST), None)

    def __contains__(self, triple: Triple) -> bool:
        """Whether any triple matches ``triple`` (``None`` in a position matches anything)."""
        if None not in triple:
            return triple in self._inserted or (triple in self.base and triple not in self._deleted)
        return next(self.triples(triple), None) is not None

    # -- SPARQL: through a combined copy
    def materialised(self) -> Any:
        """A ``StarLayerGraph`` holding the base without the deleted triples and with the inserted ones (built once)."""
        if self._mat is None:
            from starlayer.shacl.engine.graphs import new_graph

            mat = new_graph()
            mat.extend([t for t in self.base.triples((None, None, None)) if t not in self._deleted])
            mat.extend(list(self._inserted))
            self._mat = mat
        return self._mat

    def sparql_query(self, text: str, init_bindings: Mapping[str, Any] | None = None, custom_functions: Any = None) -> Solutions:
        return self.materialised().sparql_query(text, init_bindings, custom_functions)

    def sparql_query_batch(self, text: str, name: str, nodes: list, init_bindings: Mapping[str, Any] | None = None, custom_functions: Any = None) -> Any:
        return self.materialised().sparql_query_batch(text, name, nodes, init_bindings, custom_functions)

    def construct(self, text: str, init_bindings: Mapping[str, Any] | None) -> list[Triple]:
        raw = self.materialised().engine_view()._run(text, dict(init_bindings or {}), None, None)
        return [(t.subject, t.predicate, t.object) for t in raw]
