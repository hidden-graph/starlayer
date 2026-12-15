"""The scoped meta check gives the results the full check of the edited graph gives (issues 210, 211, 212).

A result at a node can change when something *around* the node changes: the cells of the list it heads or belongs to, the node that
holds the list, any node that holds it as a value. The scope has to cover those, or the edit goes through the full check.
"""

from __future__ import annotations

import random

import pyoxigraph as ox
import pytest
from starlayer.graph import StarLayerGraph as Graph
from starlayer.shacl.engine.meta import meta_scope
from starlayer.shacl.engine.meta import meta_validate as engine_meta_validate
from starlayer.shacl.engine.terms import RDF, SH

from tests.shacl.engine.test_meta_scope_engine import PREFIX, iri

_KEYS = (SH.focusNode, SH.resultPath, SH.sourceConstraintComponent, SH.sourceShape, SH.resultSeverity, SH.value)


def identities(report) -> set:
    """Every result of the report, the nested ones (``sh:detail``) too, by focus, path, component, source shape, severity and value, with
    a blank node standing for any blank node."""
    out = set()
    for r in report.subjects(RDF.type, SH.ValidationResult):
        row = []
        for key in _KEYS:
            value = next(iter(report.objects(r, key)), None)
            row.append("_:" if isinstance(value, ox.BlankNode) else value)
        out.add(tuple(row))
    return out

BASE = PREFIX + """
ex:S a sh:NodeShape ; sh:or ( [ sh:class ex:A ] [ sh:class ex:B ] ) ; sh:rule ex:R ;
    sh:property [ sh:path ex:p ; sh:and ( ex:A ex:B ) ; sh:in ( 1 2 3 ) ] .
ex:A a sh:NodeShape ; sh:property [ sh:path ex:q ; sh:minCount 1 ] .
ex:B a sh:NodeShape ; sh:xone ( ex:A [ sh:datatype xsd:string ] ) .
ex:T a sh:NodeShape ; sh:node ex:A ; sh:not ex:B .
ex:R a sh:TripleRule ; sh:subject ex:x ; sh:predicate ex:q ; sh:object 1 .
ex:RS a sh:RuleSet ; sh:hasRule ex:R .
"""


def graph(ttl=BASE):
    g = Graph()
    g.parse(format="turtle", data=ttl)
    return g


def results(g, **kw):
    return identities(engine_meta_validate(g, **kw).report_graph)


def edited(g, add=(), remove=()):
    h = g.copy()
    for t in remove:
        h.remove(t)
    for t in add:
        h.add(t)
    return h


def same_as_full(g, add=(), remove=()):
    """The scoped results, and the full check of the edited graph's, which must be equal when the graph was valid before."""
    scoped = engine_meta_validate(g, add=list(add), remove=list(remove))
    full = results(edited(g, add, remove))
    return results(g, add=list(add), remove=list(remove)), full, scoped.scope


def test_the_base_graph_is_valid():
    assert not engine_meta_validate(graph()).problems


def test_210_removing_a_list_cell_covers_the_head_of_the_list():
    g = graph(PREFIX + "ex:S a sh:NodeShape ; sh:or ( [ sh:class ex:A ] [ sh:class ex:B ] ) .")
    cell = next(t for t in g if t[1] == RDF.rest and t[2] == RDF.nil)
    scoped, full, scope = same_as_full(g, remove=[cell])
    assert scoped == full and len(full) >= 2, scope


def test_211_adding_a_defect_to_a_list_member_covers_the_list():
    g = graph(PREFIX + "ex:S a sh:NodeShape ; sh:or ( ex:A ex:B ) . ex:A a sh:NodeShape . ex:B a sh:NodeShape .")
    edit = (iri("A"), SH.minCount, SH.Warning)
    scoped, full, scope = same_as_full(g, add=[edit])
    assert scoped == full and len(full) >= 5 - 3, scope
    assert any(r[2] == SH.OrConstraintComponent for r in full)
    assert scoped == full


def test_212_removing_a_rule_link_covers_the_holders_of_the_rule():
    g = graph(PREFIX + "ex:S a sh:NodeShape ; sh:rule ex:R . ex:R sh:subject ex:x ; sh:predicate ex:q ; sh:object 1 . "
                       "[ a sh:RuleSet ; sh:hasRule ex:R ] .")
    edit = (iri("S"), SH.rule, iri("R"))
    scoped, full, scope = same_as_full(g, remove=[edit])
    assert any(r[0] == iri("R") and r[2] == SH.OrConstraintComponent for r in full)
    assert scoped == full, scope
    assert not scope.full


def _edit_pool(g):
    """Removals of every triple of the graph, and additions that make a defect at a member, a cell, a rule or a reference."""
    triples = list(g.triples((None, None, None)))
    adds = [
        (iri("A"), SH.minCount, SH.Warning), (iri("B"), SH.maxCount, SH.Warning), (iri("R"), SH.minCount, SH.Warning),
        (iri("S"), SH.node, iri("Nope")), (iri("S"), SH.rule, iri("A")), (iri("T"), SH.rule, iri("R")), (iri("T"), SH["or"], iri("A")),
        (iri("T"), SH.hasRule, iri("R")), (iri("A"), SH.xone, iri("B")), (iri("R"), SH.predicate, ox.Literal("x")),
        (iri("B"), SH.property, iri("R")), (iri("T"), SH["not"], iri("R")),
    ]
    return triples, adds


@pytest.mark.parametrize("seed", [210, 211, 212, 1])
def test_a_random_edit_of_the_scoped_check_gives_the_full_checks_results(seed):
    """Adds and removes of list cells, list members, rule links and shape references, one or two at a time, against a valid graph."""
    g = graph()
    triples, adds = _edit_pool(g)
    rng = random.Random(seed)
    steps, narrow = 60, 0
    for _ in range(steps):
        add = rng.sample(adds, rng.randint(0, 2))
        remove = rng.sample(triples, rng.randint(0, 2))
        if not add and not remove:
            continue
        scoped, full, scope = same_as_full(g, add=add, remove=remove)
        assert scoped == full, (add, remove, scope)
        narrow += not scope.full
    assert narrow >= steps // 2  # the edits are not all answered by a full check


def test_an_ordinary_edit_in_a_large_graph_stays_a_small_scope():
    """Changing one property shape of one of 300 unrelated shapes covers that shape and its parts, not the graph."""
    parts = [f"ex:S{i} a sh:NodeShape ; sh:or ( ex:A{i} [ sh:class ex:C ] ) ; sh:property [ sh:path ex:p ; sh:datatype xsd:string ] ."
             f" ex:A{i} a sh:NodeShape ." for i in range(300)]
    g = graph(PREFIX + "\n".join(parts))
    prop = next(g.objects(iri("S7"), SH.property))
    scope = meta_scope(g, add=[(prop, SH.minCount, ox.Literal("2", datatype=ox.NamedNode("http://www.w3.org/2001/XMLSchema#integer")))])
    assert not scope.full and len(scope.nodes) <= 8, scope
    member = (iri("A7"), SH.minCount, SH.Warning)
    scope = meta_scope(g, add=[member])
    assert not scope.full and len(scope.nodes) <= 8, scope
