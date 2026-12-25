"""The six basic methods are symmetrical: a graph takes a configuration and a configuration takes the graph, and the two give the same answer
(``g.query(q)`` / ``q.query(g)``, ``update``, ``apply_srl_rules``, ``apply_shacl_rules``, ``validate``, ``evaluate``). Tested on a graph that holds an
entailment and on one that holds none, for a graph and a dataset."""

from __future__ import annotations

import pyoxigraph as ox
import pytest
from starlayer.graph import ENTAILMENT, StarDataset, StarGraph
from starlayer.shacl import StarShaclProcessor
from starlayer.sparql import StarQuery, StarRuleSet

EX = "http://example.org/"
PFX = f"@prefix ex: <{EX}> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
DATA = PFX + "ex:Dog rdfs:subClassOf ex:Animal . ex:rex a ex:Dog . ex:tom a ex:Animal ."
SHAPES = PFX + "ex:S a sh:NodeShape ; sh:targetClass ex:Animal ; sh:property [ sh:path ex:name ; sh:minCount 1 ] ."
VALUES = PFX + "ex:S a sh:NodeShape ; sh:targetClass ex:Animal ; sh:property [ sh:path ex:flag ; sh:values ex:yes ] ."
RULE_SHAPES = PFX + "ex:S a sh:NodeShape ; sh:targetClass ex:Animal ; sh:rule [ a sh:TripleRule ; sh:subject sh:this ; sh:predicate ex:seen ; sh:object ex:yes ] ."
SRL = f"PREFIX ex: <{EX}> RULE {{ ?x ex:seen ex:yes }} WHERE {{ ?x a ex:Animal }}"
UPDATE = f"INSERT DATA {{ <{EX}n> <{EX}p> <{EX}m> }}"


def graph(make, entailment=None):
    g = make(entailment=entailment) if entailment is not None else make()
    g.parse(data=DATA, format="turtle")
    return g


def shapes(text):
    s = StarGraph()
    s.parse(data=text, format="turtle")
    return s


def triples(g):
    return set(g.triples()) if isinstance(g, StarGraph) else set(g.quads())


@pytest.fixture(params=[(StarGraph, None), (StarGraph, ENTAILMENT.RDFS), (StarDataset, None), (StarDataset, ENTAILMENT.RDFS)], ids=["graph", "graph-rdfs", "dataset", "dataset-rdfs"])
def target(request):
    make, entailment = request.param
    return lambda: graph(make, entailment)


def test_query_both_ways(target):
    q = StarQuery(f"PREFIX ex: <{EX}> SELECT ?x WHERE {{ ?x a ex:Animal }} ORDER BY ?x")
    assert [r.x.value for r in target().query(q)] == [r.x.value for r in q.query(target())]
    assert [r.x.value for r in target().query(q.text)] == [r.x.value for r in q.query(target())]  # text is StarQuery(text) with its defaults


def test_update_both_ways(target):
    a, b = target(), target()
    a.update(StarQuery(UPDATE))
    StarQuery(UPDATE).update(b)
    assert triples(a) == triples(b) and len(a) == len(target()) + 1


def test_apply_srl_rules_both_ways(target):
    rules = StarRuleSet(SRL)
    first, second = target().apply_srl_rules(rules), rules.apply_srl_rules(target())
    assert triples(first) == triples(second) and len(first) > 0
    assert triples(target().apply_srl_rules(SRL)) == triples(first)  # text is StarRuleSet(text) with its defaults


def test_apply_shacl_rules_both_ways(target):
    processor = StarShaclProcessor(shapes(RULE_SHAPES))
    first, second = target().apply_shacl_rules(processor), processor.apply_shacl_rules(target())
    assert triples(first.inferred_graph) == triples(second.inferred_graph) and len(first.inferred_graph) > 0
    assert triples(target().apply_shacl_rules(shapes(RULE_SHAPES)).inferred_graph) == triples(first.inferred_graph)  # a shapes graph is StarShaclProcessor(shapes)


def test_validate_both_ways(target):
    processor = StarShaclProcessor(shapes(SHAPES))
    first, second = target().validate(processor), processor.validate(target())
    assert first.conforms == second.conforms is False and len(list(first.report_graph.triples())) == len(list(second.report_graph.triples()))
    assert target().validate(shapes(SHAPES)).conforms is False


def test_evaluate_both_ways(target):
    processor = StarShaclProcessor(shapes(VALUES))
    first, second = target().evaluate(processor), processor.evaluate(target())
    assert triples(first) == triples(second) and len(first) > 0
    assert triples(target().evaluate(shapes(VALUES))) == triples(first)
    focus = ox.NamedNode(EX + "rex")
    assert triples(target().evaluate(processor, focus_nodes=[focus], validate=True)) == triples(processor.evaluate(target(), focus_nodes=[focus], validate=True))
    assert triples(target().evaluate(processor, properties=[ox.NamedNode(EX + "flag")])) == triples(processor.evaluate(target(), properties=[ox.NamedNode(EX + "flag")]))


@pytest.mark.parametrize("make", [StarGraph, StarDataset])
def test_a_graph_first_method_takes_one_argument_and_the_right_kind(make):
    g = graph(make)
    processor = StarShaclProcessor(shapes(SHAPES))
    for call in (
        lambda: g.apply_srl_rules(SRL, None),
        lambda: g.apply_srl_rules(SRL, entailment=None),
        lambda: g.apply_shacl_rules(processor, mode="x"),
        lambda: g.validate(processor, allow_warnings=True),
        lambda: g.validate(processor, {}),
        lambda: g.evaluate(processor, rules=True),
        lambda: g.evaluate(processor, {}),
    ):
        with pytest.raises(TypeError):
            call()
    for call, text in (
        (lambda: g.apply_srl_rules(42), "SRL text or a StarRuleSet"),
        (lambda: g.apply_shacl_rules(42), "StarShaclProcessor or a shapes graph"),
        (lambda: g.validate(42), "StarShaclProcessor or a shapes graph"),
        (lambda: g.evaluate(42), "StarShaclProcessor or a shapes graph"),
    ):
        with pytest.raises(TypeError, match=text):
            call()
