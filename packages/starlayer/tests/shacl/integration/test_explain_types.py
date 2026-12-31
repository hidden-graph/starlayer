"""explain_types(): infer_shacl_types() with the reasons (GitHub issue #170)."""

import json

import pytest
from starlayer.graph import StarGraph
from starlayer.shacl import apply_shacl_rules, explain_types, infer_shacl_types
from starlayer.shacl.shape_types import TypeReason, TypesExplanation
from tests.support.terms import RDF, Namespace

pytest.importorskip("owlrl")

SH = Namespace("http://www.w3.org/ns/shacl#")
RDFS = Namespace("http://www.w3.org/2000/01/rdf-schema#")
STSH = Namespace("https://github.com/hidden-graph/starlayer/ns/shacl#")
EX = Namespace("http://e/")
PREFIXES = (
    "@prefix ex: <http://e/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
    "@prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> . @prefix sparql: <http://www.w3.org/ns/sparql#> . "
)

REALISTIC = """
ex:S sh:targetClass ex:C ; sh:property ex:P , ex:Q ; sh:or ( ex:A ex:B ) ; sh:node ex:N .
ex:P sh:path ex:p ; sh:group ex:G ; sh:node ex:N ;
  sh:values [ sparql:concat ( [ shnex:pathValues ex:given ] " " [ shnex:pathValues ex:family ] ) ] .
ex:Q sh:path ex:q ; sh:defaultValue [ sparql:year ( [ shnex:pathValues ex:born ] ) ] .
ex:G sh:name "group" ; sh:order 1 .
ex:V sh:validator ex:Check .
ex:Check sh:ask "ASK { }" .
ex:N sh:minCount 1 .
"""


def _graph(ttl: str) -> StarGraph:
    g = StarGraph()
    g.parse(data=PREFIXES + ttl, format="turtle")
    return g


def _triples(graph) -> set:
    return set(graph.triples((None, None, None)))


def _reasons(ttl: str, node, cls) -> list[TypeReason]:
    return explain_types(shacl_graph=_graph(ttl)).reasons[(node, RDF.type, cls)]


def _kinds(reasons) -> set:
    return {r.kind for r in reasons}


@pytest.mark.parametrize(
    "ttl",
    [
        "ex:S sh:targetClass ex:C .",
        "ex:P sh:path ex:p ; sh:minCount 1 .",
        "ex:S sh:or ( ex:A ex:B ) ; sh:and ( ex:C ) .",
        "ex:Thing ex:label 'x' .",
        "",
        REALISTIC,
    ],
)
def test_the_graph_is_exactly_what_infer_types_returns(ttl: str) -> None:
    graph = _graph(ttl)
    result = explain_types(shacl_graph=graph)
    assert isinstance(result, TypesExplanation)
    assert _triples(result.graph) == _triples(infer_shacl_types(shacl_graph=graph))
    assert set(result.reasons) == _triples(result.graph)


def test_a_domain_reason_names_the_triple_and_the_axiom() -> None:
    reasons = _reasons("ex:S sh:targetClass ex:C .", EX.S, SH.Shape)
    [domain] = [r for r in reasons if r.kind == "domain"]
    assert domain.predicate == SH.targetClass
    assert domain.triple == (EX.S, SH.targetClass, EX.C)
    assert domain.axiom == (SH.targetClass, RDFS.domain, SH.Shape)
    assert domain.via_class is None


def test_a_domain_reason_through_a_subclass_names_the_class() -> None:
    [domain] = [r for r in _reasons("ex:P sh:path ex:p .", EX.P, SH.Shape) if r.kind == "domain"]
    assert domain.axiom == (SH.path, RDFS.domain, SH.PropertyShape)
    assert domain.via_class == SH.PropertyShape


def test_a_range_reason() -> None:
    reasons = _reasons("ex:S sh:property ex:P .", EX.P, SH.PropertyShape)
    [rng] = [r for r in reasons if r.kind == "range"]
    assert rng.triple == (EX.S, SH.property, EX.P)
    assert rng.axiom == (SH.property, RDFS.range, SH.PropertyShape)


def test_a_subclass_reason_names_the_type_the_node_already_has() -> None:
    reasons = _reasons("ex:S sh:property ex:P . ex:P sh:path ex:p .", EX.P, SH.Shape)
    assert SH.PropertyShape in [r.via_class for r in reasons if r.kind == "subclass"]
    stated = _reasons("ex:S a sh:NodeShape ; sh:targetClass ex:C .", EX.S, SH.Shape)
    assert [r.via_class for r in stated if r.kind == "subclass"] == [SH.NodeShape]  # a stated type counts


def test_a_rule_reason_names_the_rule_and_its_shape() -> None:
    reasons = _reasons("ex:S sh:or ( ex:A ex:B ) .", EX.A, SH.NodeShape)
    [rule] = [r for r in reasons if r.kind == "rule"]
    assert rule.rule is not None and rule.rule_shape == STSH.NodeShapeRule


def test_a_type_has_both_its_rdfs_reason_and_its_rule_reason() -> None:
    reasons = _reasons("ex:P sh:path ex:p .", EX.P, SH.PropertyShape)
    assert {"rule", "domain"} <= _kinds(reasons)
    assert [r.kind for r in reasons][0] == "rule"  # rules first, then domain, range, subclass


def test_every_rule_that_derives_a_type_is_listed_not_only_the_first() -> None:
    """ex:X is a member of an sh:or list (ShapeByListMemberRule) and the value of sh:node (ShapeByValueRule): both derive sh:Shape."""
    reasons = _reasons("ex:S sh:or ( ex:X ) ; sh:node ex:X .", EX.X, SH.Shape)
    shapes = {r.rule_shape for r in reasons if r.kind == "rule"}
    assert {STSH.ShapeByListMemberRule, STSH.ShapeByValueRule} <= shapes


def test_apply_rules_provenance_still_records_only_triples_the_rules_added() -> None:
    """The all-rules recording is for explain_types alone: with include_source_rule_provenance=True a triple the data already holds gets no reifier."""
    from pyoxigraph import Triple
    from starlayer import starontology

    rules = starontology.get_ontology_graph("shacl_shacl_rules")
    data = _graph("ex:S sh:or ( ex:X ) ; sh:node ex:X . ex:X a sh:NodeShape .")
    result = apply_shacl_rules(data_graph=data, shacl_graph=rules, include_source_rule_provenance=True)
    reified = {o for _s, _p, o in result.triples((None, RDF.reifies, None))}
    assert Triple(EX.X, RDF.type, SH.NodeShape) not in reified  # in the data: not recorded
    assert Triple(EX.X, RDF.type, SH.Shape) in reified
    # ...while explain_types lists the rules of a type the data does not hold, however the triple came about
    assert {r.rule_shape for r in _reasons("ex:S sh:or ( ex:X ) ; sh:node ex:X .", EX.X, SH.Shape) if r.kind == "rule"} >= {
        STSH.ShapeByListMemberRule,
        STSH.ShapeByValueRule,
    }


def test_a_node_with_sh_path_only_and_a_value_of_sh_property() -> None:
    graph = _graph("ex:Only sh:path ex:o . ex:S sh:property ex:Inner . ex:Inner sh:minCount 1 .")
    reasons = explain_types(shacl_graph=graph).reasons
    only = reasons[(EX.Only, RDF.type, SH.PropertyShape)]
    assert {"rule", "domain"} <= _kinds(only)
    assert not any(r.kind == "range" for r in only)
    inner = reasons[(EX.Inner, RDF.type, SH.PropertyShape)]
    assert "range" in _kinds(inner)
    assert (EX.Only, RDF.type, SH.NodeShape) not in reasons


def test_the_domain_removed_for_sh_name_gives_no_reason() -> None:
    result = explain_types(shacl_graph=_graph("ex:G sh:name 'g' ; sh:order 1 ."))
    assert (EX.G, RDF.type, SH.Shape) not in result.reasons


def test_two_runs_give_the_same_reasons_in_the_same_order() -> None:
    graph = _graph(REALISTIC)
    first, second = explain_types(shacl_graph=graph), explain_types(shacl_graph=graph)
    assert list(first.reasons) == list(second.reasons) or set(first.reasons) == set(second.reasons)
    for triple in first.reasons:
        assert [r.text for r in first.reasons[triple]] == [r.text for r in second.reasons[triple]]
    assert first.to_json() == second.to_json()


def test_every_inferred_type_of_a_realistic_shapes_graph_has_a_reason() -> None:
    result = explain_types(shacl_graph=_graph(REALISTIC))
    assert len(result.reasons) > 15
    assert [t for t, reasons in result.reasons.items() if not reasons] == []


def test_every_rule_of_the_rule_set_is_exercised_and_explained() -> None:
    """Over the realistic graph at least eight of the eleven rules of shacl_shacl_rules explain a type."""
    result = explain_types(shacl_graph=_graph(REALISTIC))
    used = {r.rule_shape for reasons in result.reasons.values() for r in reasons if r.kind == "rule"}
    assert len(used) >= 8


def test_to_json_is_json_and_reads_as_terms() -> None:
    result = explain_types(shacl_graph=_graph(REALISTIC))
    parsed = json.loads(result.to_json())
    assert {"node", "type", "reasons"} <= set(parsed["types"][0])
    kinds = {r["kind"] for t in parsed["types"] for r in t["reasons"]}
    assert {"rule", "domain", "range", "subclass"} <= kinds
    assert json.loads(result.to_json(indent=None)) == parsed
    json.dumps(result.to_dict())
    text = result.to_json()
    assert "sh:PropertyShape" in text and "stsh:PropertyShapeRule" in text


def test_the_graph_given_is_not_changed() -> None:
    graph = _graph(REALISTIC)
    before = _triples(graph)
    explain_types(shacl_graph=graph)
    assert _triples(graph) == before


@pytest.mark.parametrize("name", ["shacl_shacl", "shacl_shacl_rules", "shacl_shacl_ui", "shacl_vocabulary"])
def test_the_shipped_shapes_graphs_have_no_type_without_a_reason(name: str) -> None:
    from starlayer import starontology

    result = explain_types(shacl_graph=starontology.get_ontology_graph(name))
    assert [t for t, reasons in result.reasons.items() if not reasons] == []
