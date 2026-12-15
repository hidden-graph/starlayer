"""A rule's ``sh:deactivated`` as a node expression (GitHub issue #199): evaluated like a shape's, per focus node for a rule hung on a shape, once for a
global rule; a rule that reads data for it is re-evaluated when that data changes; one that cannot be analysed is never skipped."""

from __future__ import annotations

import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import StarLayerGraph
from starlayer.shacl.engine import rules as rules_module
from starlayer.shacl.engine.rules import apply_rules

PFX = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> . @prefix sparql: <http://www.w3.org/ns/sparql#> . "
EX = "http://example.org/"


def graph(ttl: str) -> StarLayerGraph:
    g = StarLayerGraph()
    g.parse(data=PFX + ttl, format="turtle")
    return g


def inferred(shapes: str, data: str = "") -> set[tuple[str, str, str]]:
    result = apply_rules(graph(data), graph(shapes))
    return {tuple(str(t.value if hasattr(t, "value") else t).replace(EX, "ex:") for t in triple) for triple in result.inferred}


SEEN = ("ex:a", "ex:p", "ex:b")


def global_rule(deactivated: str) -> str:
    return f"ex:R a sh:TripleRule ; sh:subject ex:a ; sh:predicate ex:p ; sh:object ex:b ; sh:deactivated {deactivated} ."


def test_a_global_rule_is_off_when_the_expression_is_true():
    assert inferred(global_rule("[ sparql:equals ( 1 1 ) ]")) == set()


def test_a_global_rule_fires_when_the_expression_is_not_exactly_true():
    assert inferred(global_rule("[ sparql:equals ( 1 2 ) ]")) == {SEEN}
    assert inferred(global_rule("( true false )")) == {SEEN}  # two outputs: not exactly true


def test_a_boolean_literal_behaves_as_before():
    assert inferred(global_rule("true")) == set()
    assert inferred(global_rule("false")) == {SEEN}


def test_a_global_rule_has_no_focus_node():
    """``shnex:var "focusNode"`` yields nothing there, which is not ``true``: the rule fires."""
    assert inferred(global_rule('[ shnex:var "focusNode" ]')) == {SEEN}


def test_a_shape_rule_is_decided_per_focus_node():
    shapes = (
        "ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:rule ex:R . "
        'ex:R a sh:TripleRule ; sh:subject [ shnex:var "focusNode" ] ; sh:predicate ex:seen ; sh:object ex:yes ; sh:deactivated [ shnex:pathValues ex:archived ] .'
    )
    data = "ex:x a ex:T . ex:y a ex:T ; ex:archived true ."
    assert inferred(shapes, data) == {("ex:x", "ex:seen", "ex:yes")}


def test_a_sparql_rule_is_decided_per_focus_node():
    shapes = (
        "ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:rule ex:R . "
        "ex:R a sh:SPARQLRule ; sh:construct 'CONSTRUCT { $this <http://example.org/seen> true } WHERE {}' ; sh:deactivated [ shnex:pathValues ex:archived ] ."
    )
    data = "ex:x a ex:T . ex:y a ex:T ; ex:archived true ."
    assert {t[0] for t in inferred(shapes, data)} == {"ex:x"}


def test_an_expression_that_cannot_be_evaluated_fails_the_rule():
    with pytest.raises(ExecutionError) as caught:
        inferred(global_rule("[ shnex:pathValues ex:p ; shnex:focusNode [ sparql:divide ( 1 0 ) ] ]"))
    assert caught.value.kind == "expression"


CHANGING = """
ex:Stop a sh:TripleRule ; sh:subject ex:a ; sh:predicate ex:stop ; sh:object false .
ex:D a sh:TripleRule ; sh:subject ex:a ; sh:predicate ex:p ; sh:object ex:b ;
    sh:deactivated [ shnex:pathValues ex:stop ; shnex:focusNode ex:a ] .
"""
CHANGING_DATA = "ex:a ex:stop true ."


def test_a_rule_is_run_again_when_what_its_expression_reads_changes(monkeypatch):
    """Deactivated at first (ex:stop is true); after ``ex:a ex:stop false`` is inferred the output is two nodes, so the rule fires. The same in every mode."""
    results = {}
    for name, skip, semi in (("default", True, True), ("no skip", False, True), ("no delta", True, False)):
        with monkeypatch.context() as m:
            m.setattr(rules_module._Run, "skip_unchanged", skip)
            m.setattr(rules_module._Run, "semi_naive", semi)
            results[name] = inferred(CHANGING, CHANGING_DATA)
    assert results["default"] == results["no skip"] == results["no delta"]
    assert SEEN in results["default"]


def test_the_reads_of_the_expression_are_the_rules_reads():
    from starlayer.shacl.engine.plan import Plan

    def reads(deactivated: str):
        shapes = graph(global_rule(deactivated))
        run = rules_module._Run(rules_module.new_overlay(graph("")), Plan(shapes_graph=shapes), 10, None)
        return run._reads_of(rules_module.read_rule(shapes, rules_module.all_rule_nodes(shapes)[0]))

    assert reads("[ shnex:pathValues ex:stop ; shnex:focusNode ex:a ]") == (frozenset({rules_module.URIRef(EX + "stop")}), False)
    assert reads("[ sparql:equals ( 1 1 ) ]") == (None, True)  # cannot be analysed: volatile, never skipped
