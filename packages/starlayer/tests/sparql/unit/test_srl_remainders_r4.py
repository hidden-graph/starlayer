"""SRL evaluation remainders of GitHub issues #79 and #96."""

import warnings

import pytest
from starlayer.errors import FormatError
from starlayer.graph import StarDataset, StarGraph
from starlayer.graph import StarGraph as Graph
from starlayer.sparql.srl import StarRuleSet
from tests.support.terms import Namespace

warnings.simplefilter("ignore")
E = Namespace("http://e/")
PREFIX = "PREFIX : <http://e/>\n"


def _graph(data="@prefix : <http://e/> . :a :p :b . :b :p :c ."):
    g = Graph()
    g.parse(data=data, format="turtle")
    return g


def test_now_is_one_instant_for_the_whole_evaluation():
    rules = StarRuleSet(PREFIX + "RULE { ?o :t ?n } WHERE { ?s :p ?o SET(?n := NOW()) }")
    inferred = rules.apply_srl_rules(_graph())
    assert len(inferred) == 2
    assert len({o for _, _, o in inferred}) == 1


def test_now_differs_between_evaluations():
    rules = StarRuleSet(PREFIX + "RULE { :x :t ?n } WHERE { :a :p :b SET(?n := NOW()) }")
    first = {o for _, _, o in rules.apply_srl_rules(_graph())}
    second = {o for _, _, o in rules.apply_srl_rules(_graph())}
    assert first != second


def test_infer_accepts_a_starlayer_dataset():
    rules = StarRuleSet(PREFIX + "RULE { ?x :q ?y } WHERE { ?x :p ?y }")
    ds = StarDataset()
    ds.add((E.a, E.p, E.b))
    assert {tuple(x for x in t) for t in rules.apply_srl_rules(ds)} == {(E.a, E.q, E.b)}


def test_document_base_wins_over_the_base_argument():
    text = "BASE <http://b/x/>\nRULE { ?x <q> ?y } WHERE { ?x <p> ?y }"
    assert StarRuleSet(text, base="http://c/").rules[0].head[0].predicate.value == "http://b/x/q"


def test_base_argument_is_the_initial_base():
    text = "RULE { ?x <q> ?y } WHERE { ?x <p> ?y }"
    assert StarRuleSet(text, base="http://c/").rules[0].head[0].predicate.value == "http://c/q"


def test_undeclared_prefix_is_a_format_error_when_the_rule_set_is_run():
    from starlayer.graph import StarGraph

    rules = StarRuleSet("RULE { ?x u:q ?y } WHERE { ?x u:p ?y }")  # nothing is looked up until a graph is given
    with pytest.raises(FormatError) as info:
        rules.apply_srl_rules(StarGraph(prefixes={}))
    assert "undeclared prefix" in str(info.value)


@pytest.mark.parametrize("make", [Graph, StarGraph])
def test_triple_function_in_set(make):
    g = make()
    g.add((E.a, E.p, E.b))
    rules = StarRuleSet(PREFIX + "RULE { ?s :t ?n } WHERE { ?s :p ?o SET(?n := TRIPLE(?s, :p, ?o)) }")
    inferred = rules.apply_srl_rules(g)
    # a plain rdflib Graph cannot hold a triple term, so a result that has one comes back as a StarGraph (pyoxigraph terms); a StarGraph
    # input gives pyoxigraph terms as well
    import pyoxigraph as ox

    nodes = [E.a, E.p, E.b, E.t]
    assert set(inferred) == {(nodes[0], nodes[3], ox.Triple(nodes[0], nodes[1], nodes[2]))}


def test_triple_term_syntax_in_set_and_filter():
    g = _graph()
    set_rule = StarRuleSet(PREFIX + "RULE { ?s :t ?n } WHERE { ?s :p ?o SET(?n := <<( ?s :p ?o )>>) }")
    assert len(set_rule.apply_srl_rules(g)) == 2
    keep = StarRuleSet(
        PREFIX + "RULE { ?s :t ?o } WHERE { ?s :p ?o FILTER(TRIPLE(?s, :p, ?o) = <<( :a :p :b )>>) }"
    )
    assert set(keep.apply_srl_rules(g)) == {(E.a, E.t, E.b)}
    typed = StarRuleSet(PREFIX + "RULE { ?s :t ?o } WHERE { ?s :p ?o FILTER(isTRIPLE(<<( ?s :p ?o )>>)) }")
    assert len(typed.apply_srl_rules(g)) == 2
