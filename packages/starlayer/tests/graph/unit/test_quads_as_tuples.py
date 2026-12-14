"""``quads()`` gives ``(s, p, o, g)`` tuples, as ``triples()`` gives ``(s, p, o)``; ``pyoxigraph.Triple`` stays the triple term."""

from __future__ import annotations

import pyoxigraph as ox
from starlayer.graph import StarLayerDataset, StarLayerGraph

EX = "http://example.org/"


def _n(name: str) -> ox.NamedNode:
    return ox.NamedNode(EX + name)


A, P, B, G = _n("a"), _n("p"), _n("b"), _n("g")


def _dataset() -> StarLayerDataset:
    ds = StarLayerDataset()
    ds.add((A, P, B))
    ds.add((A, P, _n("c"), G))
    return ds


def test_a_dataset_gives_4_tuples_with_a_default_graph_instance_and_a_graph_name() -> None:
    quads = list(_dataset().quads())
    assert len(quads) == 2 and all(type(q) is tuple and len(q) == 4 for q in quads)
    assert (A, P, B, ox.DefaultGraph()) in quads
    assert isinstance(next(q[3] for q in quads if q[2] == B), ox.DefaultGraph)
    assert (A, P, _n("c"), G) in quads


def test_a_dataset_pattern_picks_a_graph() -> None:
    ds = _dataset()
    assert list(ds.quads((None, None, None, G))) == [(A, P, _n("c"), G)]
    assert list(ds.quads((None, None, None, ox.DefaultGraph()))) == [(A, P, B, ox.DefaultGraph())]


def test_a_graph_gives_4_tuples_of_its_own_graph() -> None:
    g = StarLayerGraph()
    g.add((A, P, B))
    assert list(g.quads()) == [(A, P, B, ox.DefaultGraph())]
    named = StarLayerGraph(identifier=G)
    named.add((A, P, B))
    assert list(named.quads((A, None, None))) == [(A, P, B, G)]
    assert list(named.quads((A, None, None, _n("elsewhere")))) == []


def test_a_quad_goes_back_into_add_contains_and_remove() -> None:
    src = _dataset()
    copy = StarLayerDataset()
    for q in src.quads():
        copy.add(q)
    assert set(copy.quads()) == set(src.quads())
    assert all(q in copy for q in src.quads())
    other = StarLayerDataset()
    other.addN(src.quads())
    assert set(other.quads()) == set(src.quads())
    for q in list(src.quads()):
        copy.remove(q)
    assert list(copy.quads()) == []
    named = StarLayerGraph(identifier=G)
    named.addN(_dataset().quads())  # only the quads of its own graph are taken
    assert list(named.quads()) == [(A, P, _n("c"), G)]
    assert (A, P, _n("c"), G) in named


def test_a_triple_term_object_is_a_pyoxigraph_triple_inside_the_tuple() -> None:
    tt = ox.Triple(_n("s"), _n("q"), _n("o"))
    ds = StarLayerDataset()
    ds.add((A, P, tt, G))
    ((s, p, o, g),) = ds.quads()
    assert (s, p, g) == (A, P, G) and type(o) is ox.Triple and o == tt
    ((s, p, o),) = StarLayerGraph(store=ds.store, identifier=G).triples()
    assert type(o) is ox.Triple
    assert (A, P, tt, G) in ds


def test_ox_quad_and_triple_are_still_accepted_as_input() -> None:
    ds = StarLayerDataset()
    ds.add(ox.Quad(A, P, B, G))
    assert (A, P, B, G) in ds and ox.Quad(A, P, B, G) in ds
    ds.remove((A, P, B, G))
    assert list(ds.quads()) == []


def test_quad_and_default_graph_are_exported_with_the_other_pyoxigraph_classes():
    import pyoxigraph

    from starlayer import graph

    assert graph.Quad is pyoxigraph.Quad
    assert graph.DefaultGraph is pyoxigraph.DefaultGraph
    assert {"Quad", "DefaultGraph"} <= set(graph.__all__)
