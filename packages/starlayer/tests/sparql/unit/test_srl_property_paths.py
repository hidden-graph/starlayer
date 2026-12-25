"""Property paths in SRL rule bodies: only ``/`` and ``^`` are allowed (§5), and
they are expanded into plain triple patterns when the rule is built."""

from __future__ import annotations

import pyoxigraph as ox
import pytest
from starlayer.errors import FormatError
from starlayer.graph import StarGraph
from starlayer.graph.rdflib_bridge import engine_to_foreign as from_engine
from starlayer.sparql import srl, validate_sparql_tree
from starlayer.sparql.srl import StarRuleSet

EX = "http://example.org/"
P = f"PREFIX ex: <{EX}>\n"


def _u(local):
    from rdflib import URIRef

    return URIRef(EX + local)


def _o(local):
    return ox.NamedNode(EX + local)


def _base():
    g = StarGraph()
    g.parse(
        data=f"""@prefix ex: <{EX}> .
        ex:frontend ex:dependsOn ex:app . ex:app ex:dependsOn ex:db . ex:db ex:hasVulnerability ex:vuln1 .""",
        format="turtle",
    )
    return g


def _inferred(rule_text):
    return {tuple(from_engine(x) for x in t) for t in StarRuleSet(P + rule_text).apply_srl_rules(_base())}


def test_a_sequence_path_is_expanded_into_two_triple_patterns_joined_by_a_blank_node():
    body = (
        StarRuleSet(
            P + "RULE { ?x ex:r ?v } WHERE { ?x ex:dependsOn/ex:hasVulnerability ?v }"
        )
        .rules[0]
        .body
    )
    assert len(body) == 2
    first, second = body
    assert first.subject == ox.Variable("x") and first.predicate == _o("dependsOn")
    assert isinstance(first.object, ox.BlankNode) and second.subject == first.object
    assert second.predicate == _o("hasVulnerability") and second.object == ox.Variable("v")


def test_an_inverse_path_swaps_subject_and_object():
    body = (
        StarRuleSet(P + "RULE { ?v ex:r ?x } WHERE { ?v ^ex:hasVulnerability ?x }")
        .rules[0]
        .body
    )
    assert [(t.subject, t.predicate, t.object) for t in body] == [
        (ox.Variable("x"), _o("hasVulnerability"), ox.Variable("v"))
    ]


@pytest.mark.parametrize(
    "rule, expected",
    [
        (
            "RULE { ?x ex:r ?v } WHERE { ?x ex:dependsOn/ex:hasVulnerability ?v }",
            {(_u("app"), _u("r"), _u("vuln1"))},
        ),
        (
            "RULE { ?v ex:r ?x } WHERE { ?v ^ex:hasVulnerability ?x }",
            {(_u("vuln1"), _u("r"), _u("db"))},
        ),
        (
            "RULE { ?v ex:r ?x } WHERE { ?v ^(ex:dependsOn/ex:hasVulnerability) ?x }",
            {(_u("vuln1"), _u("r"), _u("app"))},
        ),
        (
            "RULE { ?x ex:r ?v } WHERE { ?x ex:dependsOn/ex:dependsOn/ex:hasVulnerability ?v }",
            {(_u("frontend"), _u("r"), _u("vuln1"))},
        ),
        (
            "RULE { ?x ex:r ?y } WHERE { ?x ex:dependsOn/^ex:dependsOn ?y }",
            {
                (_u("frontend"), _u("r"), _u("frontend")),
                (_u("app"), _u("r"), _u("app")),
            },
        ),
    ],
)
def test_paths_find_the_right_answers(rule, expected):
    assert _inferred(rule) == expected


def test_a_path_inside_not():
    # frontend depends on something but cannot reach a vulnerability in two steps; app can
    inferred = _inferred(
        "RULE { ?x ex:safe ex:yes } WHERE { ?x ex:dependsOn ?y . NOT { ?x ex:dependsOn/ex:hasVulnerability ?v } }"
    )
    assert inferred == {(_u("frontend"), _u("safe"), _u("yes"))}


@pytest.mark.parametrize(
    "path",
    [
        "ex:dependsOn|ex:hasVulnerability",
        "ex:dependsOn+",
        "ex:dependsOn*",
        "ex:dependsOn?",
        "!ex:dependsOn",
    ],
)
def test_any_other_path_operator_is_rejected_with_a_clear_message(path):
    with pytest.raises(FormatError, match="only the / and \\^ operators"):
        StarRuleSet(P + f"RULE {{ ?x ex:r ?v }} WHERE {{ ?x {path} ?v }}")


def test_a_path_is_not_allowed_in_a_rule_head():
    with pytest.raises(FormatError):
        StarRuleSet(P + "RULE { ?x ex:a/ex:b ?v } WHERE { ?x ex:dependsOn ?v }")


def test_a_rule_using_a_path_depends_on_the_rule_that_produces_its_predicates():
    plan = StarRuleSet(
        P
        + "RULE { ?x ex:hasVulnerability ?v } WHERE { ?x ex:inherits ?y . ?y ex:hasVulnerability ?v }\n"
        + "RULE { ?x ex:r ?v } WHERE { ?x ex:dependsOn/ex:hasVulnerability ?v }"
    ).plan()
    assert (1, 0, "open") in {(e.source, e.target, e.label) for e in plan.edges}


def test_a_path_rule_set_round_trips_through_text_and_rdf_in_its_expanded_form():
    rules = StarRuleSet(
        P + "RULE { ?x ex:r ?v } WHERE { ?x ex:dependsOn/ex:hasVulnerability ?v }"
    )
    text = srl.ruleset_to_text(rules)
    assert srl.ruleset_to_text(StarRuleSet(text)) == text
    graph, root = srl._ruleset_to_tree(rules)
    assert validate_sparql_tree(graph).conforms is True
    assert srl.ruleset_to_text(srl._tree_to_ruleset(graph, root)) == text


def test_a_rejected_path_names_a_default_prefix_as_the_text_wrote_it():
    from starlayer.graph import DEFAULT_PREFIX_SET

    DEFAULT_PREFIX_SET.bind("ex", EX)
    try:
        with pytest.raises(FormatError) as raised:
            StarRuleSet("RULE { ?x ex:q ?y } WHERE { ?x ex:p|ex:r ?y }")
    finally:
        DEFAULT_PREFIX_SET.clear()
    assert "(ex:p|ex:r)" in str(raised.value)
    assert "undeclared-prefix" not in str(raised.value)
    assert "undeclared-prefix" not in raised.value.why
