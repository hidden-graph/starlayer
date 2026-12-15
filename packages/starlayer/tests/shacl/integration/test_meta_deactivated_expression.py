"""``sh:deactivated`` as a node expression (GitHub issues #197, #199): the shapes about shapes accept one boolean or one node
expression on a shape, on a constraint (the reifier of one constraint triple) and on a rule, the engine evaluates it at each
focus node for all three, and a malformed value is still refused."""

import pytest

from starlayer.graph import StarLayerGraph as Graph
from starlayer.shacl import ShapeError, StarShaclProcessor
from starlayer.shacl.meta_shapes import meta_validate

PREFIXES = """
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> .
@prefix ex: <http://example.org/> .
"""
EXPR = "[ shnex:pathValues ex:archived ]"


def _graph(ttl: str) -> Graph:
    graph = Graph()
    graph.parse(data=PREFIXES + ttl, format="turtle")
    return graph


def _shape(deactivated: str) -> str:
    return f"ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:deactivated {deactivated} ."


def _constraint(deactivated: str) -> str:
    return f"ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property ex:P . ex:P a sh:PropertyShape ; sh:path ex:p ; sh:minCount 1 {{| sh:deactivated {deactivated} |}} ."


def _rule(deactivated: str) -> str:
    return (
        "ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:rule ex:R . "
        f"ex:R a sh:TripleRule ; sh:subject ex:a ; sh:predicate ex:p ; sh:object ex:b ; sh:deactivated {deactivated} ."
    )


def _conforms(ttl: str) -> bool:
    try:
        return meta_validate(_graph(ttl)).conforms
    except ShapeError:
        return False


@pytest.mark.parametrize("build", [_shape, _constraint])
@pytest.mark.parametrize("value", [EXPR, "true", "false"])
def test_shape_and_constraint_accept_a_boolean_or_an_expression(build, value):
    assert _conforms(build(value))


@pytest.mark.parametrize("build", [_shape, _constraint])
@pytest.mark.parametrize(
    "value",
    ["( true false )", '"maybe"', "ex:notAnExpression", '"maybe"^^<http://www.w3.org/2001/XMLSchema#boolean>', f"true, {EXPR}", "[ shnex:bogus 1 ]"],
)
def test_shape_and_constraint_still_refuse_a_malformed_value(build, value):
    assert not _conforms(build(value))


@pytest.mark.parametrize("value", ["true", "false"])
def test_rule_accepts_a_boolean(value):
    assert _conforms(_rule(value))


@pytest.mark.parametrize("value", [EXPR, "true", "false"])
def test_rule_accepts_a_boolean_or_an_expression(value):
    assert _conforms(_rule(value))


@pytest.mark.parametrize(
    "value",
    ["( true false )", '"maybe"', "ex:notAnExpression", '"maybe"^^<http://www.w3.org/2001/XMLSchema#boolean>', f"true, {EXPR}", "[ shnex:bogus 1 ]"],
)
def test_rule_still_refuses_a_malformed_value(value):
    assert not _conforms(_rule(value))


DATA = """
ex:x a ex:T . ex:y a ex:T ; ex:archived true .
"""


def _violations(shapes: str) -> set[str]:
    processor = StarShaclProcessor(shacl_graph=_graph(shapes), meta_shacl=True)
    report = processor.validate(data_graph=_graph(DATA))
    return {str(r.focus).strip('<>') for r in report.results}


def test_engine_evaluates_an_expression_on_a_shape_per_focus_node():
    shapes = "ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property [ sh:path ex:q ; sh:minCount 1 ] ; sh:deactivated " + EXPR + " ."
    assert _violations(shapes) == {"http://example.org/x"}  # ex:y is archived: the shape is off for it


def test_engine_evaluates_an_expression_on_a_constraint_per_focus_node():
    shapes = f"ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property [ sh:path ex:q ; sh:minCount 1 {{| sh:deactivated {EXPR} |}} ] ."
    assert _violations(shapes) == {"http://example.org/x"}


def test_engine_evaluates_an_expression_on_a_rule_per_focus_node():
    """Issue #199: the rule is off for ex:y (archived) and fires for ex:x."""
    shapes = (
        "ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:rule ex:R . "
        "ex:R a sh:TripleRule ; sh:subject [ shnex:var \"focusNode\" ] ; sh:predicate ex:seen ; sh:object ex:yes ; sh:deactivated " + EXPR + " ."
    )
    result = StarShaclProcessor(shacl_graph=_graph(shapes)).apply_rules(data_graph=_graph(DATA), meta_shacl=False)
    inferred = {str(subject).strip("<>") for subject in result.inferred_graph.subjects()}
    assert inferred == {"http://example.org/x"}
