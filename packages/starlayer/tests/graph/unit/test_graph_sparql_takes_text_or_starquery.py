"""``query``, ``update``, ``relevant_subgraph`` and ``check_query`` of a graph or dataset take ONE argument: SPARQL text or a ``StarQuery`` (decided
2026-12-23). Text is the same as ``StarQuery(text)`` with its defaults; every other parameter is a setting of the ``StarQuery``."""

from __future__ import annotations

import time

import pyoxigraph as ox
import pytest
from starlayer.graph import StarDataset, StarGraph
from starlayer.sparql import StarQuery

EX = "http://example.org/"
SELECT = f"SELECT ?o WHERE {{ ?s <{EX}p> ?o }} ORDER BY ?o"
UPDATE = f"INSERT DATA {{ <{EX}n> <{EX}p> <{EX}m> }}"


def _g(make):
    g = make()
    g.add((ox.NamedNode(EX + "a"), ox.NamedNode(EX + "p"), ox.NamedNode(EX + "b")))
    g.add((ox.NamedNode(EX + "c"), ox.NamedNode(EX + "p"), ox.NamedNode(EX + "d")))
    return g


def _values(result):
    return [r.o.value for r in result]


@pytest.mark.parametrize("make", [StarGraph, StarDataset])
def test_a_str_and_a_star_query_give_the_same_answers(make):
    g = _g(make)
    assert _values(g.query(SELECT)) == _values(g.query(StarQuery(SELECT))) == [EX + "b", EX + "d"]
    assert set(g.relevant_subgraph(SELECT).triples() if make is StarGraph else g.relevant_subgraph(SELECT).quads()) == set(
        g.relevant_subgraph(StarQuery(SELECT)).triples() if make is StarGraph else g.relevant_subgraph(StarQuery(SELECT)).quads()
    )
    assert [(p.kind, p.message) for p in g.check_query(SELECT).problems] == [(p.kind, p.message) for p in g.check_query(StarQuery(SELECT)).problems]
    g.update(UPDATE)
    assert len(g) == 3
    h = _g(make)
    h.update(StarQuery(UPDATE))
    assert len(h) == 3


@pytest.mark.parametrize("make", [StarGraph, StarDataset])
def test_a_star_query_brings_its_own_settings_and_the_graph_called_is_the_target(make):
    g, other = _g(make), make()
    sq = StarQuery(f"SELECT ?o WHERE {{ ?s <{EX}p> ?o }}", initBindings={"s": ox.NamedNode(EX + "a")}, data_graph=other)
    assert _values(g.query(sq)) == [EX + "b"]  # the graph called, not the query's own data_graph
    assert _values(g.query(sq.copy(initBindings={"s": ox.NamedNode(EX + "c")}))) == [EX + "d"]
    assert _values(sq.copy(initBindings={"s": ox.NamedNode(EX + "c")}).query(g)) == [EX + "d"]
    sq.initBindings = {"s": ox.NamedNode(EX + "c")}
    assert _values(g.query(sq)) == [EX + "d"]
    shouted = StarQuery(f"SELECT (<urn:fn:id>(?o) AS ?u) WHERE {{ ?s <{EX}p> ?o }}", custom_functions={"urn:fn:id": lambda t: t})
    assert len(list(g.query(shouted))) == 2


@pytest.mark.parametrize("make", [StarGraph, StarDataset])
@pytest.mark.parametrize("method, text", [("query", SELECT), ("update", UPDATE), ("relevant_subgraph", SELECT), ("check_query", SELECT)])
def test_each_method_takes_one_argument_and_refuses_anything_else(make, method, text):
    g = _g(make)
    call = getattr(g, method)
    for extra in ({"initNs": {}}, {"initBindings": {}}, {"base": EX}, {"prefixes": {}}, {"custom_functions": {}}, {"custom_aggregate_functions": {}}, {"entailment": None}):
        with pytest.raises(TypeError):
            call(text, **extra)
    with pytest.raises(TypeError):
        call(text, {})
    with pytest.raises(TypeError, match="SPARQL text or a StarQuery"):
        call(42)


@pytest.mark.parametrize("make", [StarGraph, StarDataset])
def test_a_star_query_has_no_per_call_initbindings(make):
    g = _g(make)
    with pytest.raises(TypeError, match="initBindings"):
        StarQuery(SELECT).query(g, initBindings={})
    with pytest.raises(TypeError, match="initBindings"):
        StarQuery(UPDATE).update(g, initBindings={})


def test_the_wrong_method_error_is_kept_for_a_star_query():
    g = _g(StarGraph)
    with pytest.raises(Exception, match="update"):
        g.query(StarQuery(UPDATE))
    with pytest.raises(Exception, match="query"):
        g.update(StarQuery(SELECT))


def test_a_run_many_pattern_with_copy_is_cheap():
    g = _g(StarGraph)
    base = StarQuery(f"SELECT ?o WHERE {{ ?s <{EX}p> ?o }}")
    began = time.perf_counter()
    for i in range(300):
        assert len(list(g.query(base.copy(initBindings={"s": ox.NamedNode(EX + "a")})))) == 1
    assert time.perf_counter() - began < 10
