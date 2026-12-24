"""``update(initBindings=)``: each variable is a one-row ``VALUES`` joined into the WHERE of every operation that has one."""

from __future__ import annotations

import pyoxigraph as ox
import pytest

from starlayer.graph import StarDataset, StarGraph
from tests.support.terms import Namespace
from starlayer.sparql import StarQuery

EX = Namespace("http://example.org/")
PFX = "PREFIX ex: <http://example.org/>\n"
DEFAULT = ox.DefaultGraph()


def _g():
    g = StarGraph()
    g.add((EX.a, EX.p, EX.x))
    g.add((EX.b, EX.p, EX.y))
    return g


def test_delete_insert_where():
    g = _g()
    g.update(StarQuery(PFX + "DELETE { ?s ex:p ?o } INSERT { ?s ex:q ?o } WHERE { ?s ex:p ?o }", initBindings={"s": EX.a}))
    assert set(g) == {(EX.b, EX.p, EX.y), (EX.a, EX.q, EX.x)}


def test_insert_where_and_variable_object():
    g = _g()
    g.update(StarQuery(PFX + "INSERT { ?s ex:seen ?o } WHERE { ?s ex:p ?o }", initBindings={ox.Variable("o"): EX.y}))
    assert (EX.b, EX.seen, EX.y) in g and len(g) == 3


def test_delete_where_pattern_and_template_both_see_the_binding():
    g = _g()
    g.update(StarQuery(PFX + "DELETE WHERE { ?s ex:p ?o }", initBindings={"?s": EX.a}))
    assert set(g) == {(EX.b, EX.p, EX.y)}


def test_delete_where_with_graph_block_on_a_dataset():
    d = StarDataset()
    d.add((EX.a, EX.p, EX.x, EX.g))
    d.add((EX.b, EX.p, EX.y, EX.g))
    d.add((EX.a, EX.p, EX.x))
    d.update(StarQuery(PFX + "DELETE WHERE { GRAPH ex:g { ?s ex:p ?o } }", initBindings={"s": EX.a}))
    assert set(d.quads()) == {(EX.b, EX.p, EX.y, EX.g), (EX.a, EX.p, EX.x, DEFAULT)}


def test_dataset_modify_with_graph_in_where():
    d = StarDataset()
    d.add((EX.a, EX.p, EX.x, EX.g))
    d.add((EX.b, EX.p, EX.y, EX.g))
    d.update(StarQuery(PFX + "INSERT { ex:log ex:saw ?s } WHERE { GRAPH ex:g { ?s ex:p ?o } }", initBindings={"o": EX.y}))
    quads = set(d.quads())
    assert (EX.log, EX.saw, EX.b, DEFAULT) in quads
    assert (EX.log, EX.saw, EX.a, DEFAULT) not in quads


def test_multi_operation_binds_each_operation():
    g = _g()
    g.update(StarQuery(PFX + "INSERT { ?s ex:q ex:one } WHERE { ?s ex:p ?o } ; DELETE WHERE { ?s ex:p ?o }", initBindings={"s": EX.a}))
    assert set(g) == {(EX.b, EX.p, EX.y), (EX.a, EX.q, EX.one)}


def test_template_only_variable():
    g = _g()
    g.update(StarQuery(PFX + "INSERT { ?s ex:tag ?t } WHERE { ?s ex:p ?o }", initBindings={"t": ox.Literal("hi")}))
    assert (EX.a, EX.tag, ox.Literal("hi")) in g and (EX.b, EX.tag, ox.Literal("hi")) in g


def test_unused_variable_is_not_an_error():
    g = _g()
    g.update(StarQuery(PFX + "DELETE WHERE { ?s ex:p ?o }", initBindings={"nothing": EX.a}))
    assert len(g) == 0


def test_operations_without_where_are_unchanged():
    g = StarGraph()
    g.update(StarQuery(PFX + "INSERT DATA { ex:a ex:p ex:b }", initBindings={"s": EX.z}))
    assert set(g) == {(EX.a, EX.p, EX.b)}
    g.update(StarQuery(PFX + "DELETE DATA { ex:a ex:p ex:b }", initBindings={"s": EX.z}))
    assert len(g) == 0
    g.update(StarQuery("CLEAR ALL", initBindings={"s": EX.z}))


def test_already_bound_variable_joins_like_a_query():
    # ?s is bound by the WHERE and by initBindings: rows that disagree are dropped, as for query(initBindings=)
    g = _g()
    assert [r["s"] for r in g.query(StarQuery(PFX + "SELECT ?s WHERE { ?s ex:p ?o }", initBindings={"s": EX.a}))] == [EX.a]
    g.update(StarQuery(PFX + "DELETE { ?s ex:p ?o } WHERE { ?s ex:p ?o }", initBindings={"s": EX.nobody}))
    assert len(g) == 2
    g.update(StarQuery(PFX + "DELETE { ?s ex:p ?o } WHERE { ?s ex:p ?o }", initBindings={"s": EX.a}))
    assert set(g) == {(EX.b, EX.p, EX.y)}


def test_sub_select_where():
    g = _g()
    g.update(StarQuery(PFX + "DELETE { ?s ex:p ?o } WHERE { SELECT ?s ?o WHERE { ?s ex:p ?o } }", initBindings={"s": EX.a}))
    assert set(g) == {(EX.b, EX.p, EX.y)}


def test_triple_term_value():
    g = StarGraph()
    tt = ox.Triple(EX.a, EX.p, EX.x)
    other = ox.Triple(EX.a, EX.p, EX.y)
    g.add((EX.r, EX.about, tt))
    g.add((EX.r2, EX.about, other))
    g.update(StarQuery(PFX + "DELETE WHERE { ?r ex:about ?t }", initBindings={"t": tt}))
    assert set(g) == {(EX.r2, EX.about, other)}


def test_blank_node_value_is_refused():
    g = _g()
    with pytest.raises(NotImplementedError, match="blank node"):
        g.update(StarQuery(PFX + "DELETE WHERE { ?s ex:p ?o }", initBindings={"s": ox.BlankNode("b")}))
    with pytest.raises(NotImplementedError, match="blank node"):
        g.update(StarQuery(PFX + "DELETE WHERE { ?s ex:p ?o }", initBindings={"s": ox.Triple(ox.BlankNode("b"), EX.p, EX.x)}))
    assert len(g) == 2


def test_bad_value_is_a_type_error():
    with pytest.raises(TypeError):
        _g().update(StarQuery(PFX + "DELETE WHERE { ?s ex:p ?o }", initBindings={"s": ox.Variable("x")}))


def test_empty_bindings_leave_the_text_alone():
    g = _g()
    g.update(StarQuery(PFX + "DELETE WHERE { ?s ex:p ?o }", initBindings={}))
    assert len(g) == 0


def test_named_graph_stargraph_stays_scoped():
    d = StarDataset()
    d.add((EX.a, EX.p, EX.x, EX.g))
    d.add((EX.a, EX.p, EX.x, EX.h))
    d.graph(EX.g).update(StarQuery(PFX + "DELETE WHERE { ?s ex:p ?o }", initBindings={"s": EX.a}))
    assert set(d.quads()) == {(EX.a, EX.p, EX.x, EX.h)}


def test_default_union_dataset():
    d = StarDataset(default_union=True)
    d.add((EX.a, EX.p, EX.x, EX.g))
    d.update(StarQuery(PFX + "INSERT { ex:log ex:saw ?s } WHERE { ?s ex:p ?o }", initBindings={"s": EX.a}))
    assert (EX.log, EX.saw, EX.a, DEFAULT) in set(d.quads())
