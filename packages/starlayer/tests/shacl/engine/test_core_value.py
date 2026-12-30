"""Unit tests for the Core value components of the native SHACL engine (``components/core_value.py``)."""

from __future__ import annotations

import pytest
from starlayer.errors import ShapeError
from starlayer.graph import StarGraph as Graph
from starlayer.shacl.engine import validate
from starlayer.shacl.engine.terms import NS as Namespace
from starlayer.shacl.engine.terms import text

SH = Namespace("http://www.w3.org/ns/shacl#")
EX = Namespace("http://example.com/")
PREFIXES = """
@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://example.com/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> . @prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
"""


def run(shape_body: str, data: str):
    """Validate ``ex:a`` against a property shape on ex:p with the given constraint body."""
    shapes = Graph().parse(
        data=PREFIXES + f"ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property [ sh:path ex:p ; {shape_body} ] .",
        format="turtle",
    )
    data_g = Graph().parse(data=PREFIXES + data, format="turtle")
    return validate(data_g, shapes)


def values(outcome):
    return {r.value for r in outcome.results}


def components(outcome):
    return {r.component for r in outcome.results}


def test_class_uses_subclass_closure_in_data_graph():
    out = run(
        "sh:class ex:Animal",
        "ex:Dog rdfs:subClassOf ex:Animal . ex:a ex:p ex:rex, ex:tree . ex:rex a ex:Dog . ex:tree a ex:Plant .",
    )
    assert values(out) == {EX.tree}
    assert components(out) == {SH.ClassConstraintComponent}


def test_class_literal_value_violates():
    assert not run("sh:class ex:Animal", 'ex:a ex:p "x" .').conforms


def test_class_list_is_a_union():
    out = run("sh:class ( ex:A ex:B )", "ex:a ex:p ex:x, ex:y . ex:x a ex:B .")
    assert values(out) == {EX.y}


def test_datatype_checks_datatype_and_well_formedness():
    out = run(
        "sh:datatype xsd:integer",
        'ex:a ex:p 1, "abc"^^xsd:integer, "s", "2"^^xsd:decimal .',
    )
    assert {text(v) for v in values(out)} == {"abc", "s", "2"}


def test_datatype_langstring_and_plain_string():
    assert run("sh:datatype rdf:langString", 'ex:a ex:p "hi"@en .').conforms
    assert not run("sh:datatype rdf:langString", 'ex:a ex:p "hi" .').conforms
    assert not run("sh:datatype xsd:string", 'ex:a ex:p "hi"@en .').conforms
    assert run("sh:datatype xsd:string", 'ex:a ex:p "hi" .').conforms


def test_datatype_iri_value_violates():
    assert not run("sh:datatype xsd:string", "ex:a ex:p ex:b .").conforms


@pytest.mark.parametrize(
    ("kind", "bad"),
    [
        ("sh:IRI", {"bnode", "lit"}),
        ("sh:BlankNode", {"iri", "lit"}),
        ("sh:Literal", {"iri", "bnode"}),
        ("sh:BlankNodeOrIRI", {"lit"}),
        ("sh:BlankNodeOrLiteral", {"iri"}),
        ("sh:IRIOrLiteral", {"bnode"}),
    ],
)
def test_node_kind(kind, bad):
    out = run(f"sh:nodeKind {kind}", 'ex:a ex:p ex:i, _:b, "l" .')
    seen = set()
    for v in values(out):
        seen.add("iri" if v == EX.i else "lit" if text(v) == "l" else "bnode")
    assert seen == bad


def test_node_kind_list_with_combined_constant_raises():
    with pytest.raises(ShapeError, match=r"sh:nodeKind list may hold only sh:BlankNode, sh:IRI, sh:Literal and sh:TripleTerm"):
        run("sh:nodeKind ( sh:BlankNodeOrIRI sh:Literal )", "ex:a ex:p ex:i, 1 .")


def test_node_kind_list_of_basic_kinds_ok():
    assert run("sh:nodeKind ( sh:IRI sh:Literal )", "ex:a ex:p ex:i, 1 .").conforms


def test_node_kind_single_combined_constant_ok():
    assert run("sh:nodeKind sh:BlankNodeOrIRI", "ex:a ex:p ex:i, _:b .").conforms


def test_node_kind_rejects_unknown_kind():
    with pytest.raises(ShapeError):
        run("sh:nodeKind ex:Nope", "ex:a ex:p ex:b .")


def test_count_reports_no_value():
    out = run("sh:minCount 2", "ex:a ex:p 1 .")
    assert [r.has_value for r in out.results] == [False]
    assert components(out) == {SH.MinCountConstraintComponent}
    out = run("sh:maxCount 1", "ex:a ex:p 1, 2 .")
    assert [r.has_value for r in out.results] == [False]
    assert components(out) == {SH.MaxCountConstraintComponent}
    assert run("sh:minCount 1 ; sh:maxCount 2", "ex:a ex:p 1, 2 .").conforms


def test_count_malformed_raises():
    with pytest.raises(ShapeError):
        run('sh:minCount "x"', "ex:a ex:p 1 .")
    with pytest.raises(ShapeError):
        run("sh:maxCount -1", "ex:a ex:p 1 .")


@pytest.mark.parametrize(
    ("param", "bad"),
    [
        ("sh:minExclusive 5", {"5", "4"}),
        ("sh:minInclusive 5", {"4"}),
        ("sh:maxExclusive 5", {"5", "6"}),
        ("sh:maxInclusive 5", {"6"}),
    ],
)
def test_ranges(param, bad):
    out = run(param, "ex:a ex:p 4, 5, 6 .")
    got = {text(v) for v in values(out)}
    assert got == bad


def test_range_mixed_numeric_types_and_incomparable():
    out = run("sh:minInclusive 1.5", 'ex:a ex:p 2, 1.0e0, "x", ex:i, "3"^^xsd:integer .')
    assert {text(v) for v in values(out)} == {"1", "x", "http://example.com/i"}  # the store writes 1.0e0 as "1"^^xsd:double


def test_range_dates_and_strings():
    assert run('sh:maxInclusive "2020-01-02"^^xsd:date', 'ex:a ex:p "2020-01-01"^^xsd:date .').conforms
    assert not run('sh:maxInclusive "2020-01-02"^^xsd:date', 'ex:a ex:p "2020-01-03"^^xsd:date .').conforms
    # dateTime against date is incomparable
    assert not run(
        'sh:maxInclusive "2020-01-02"^^xsd:date', 'ex:a ex:p "2020-01-01T00:00:00"^^xsd:dateTime .'
    ).conforms
    assert run('sh:minInclusive "b"', 'ex:a ex:p "c" .').conforms
    assert not run('sh:minInclusive "b"', 'ex:a ex:p "a" .').conforms


def test_range_ill_typed_is_incomparable():
    assert not run("sh:minInclusive 0", 'ex:a ex:p "zz"^^xsd:integer .').conforms


def test_has_value():
    assert run("sh:hasValue 1", "ex:a ex:p 1, 2 .").conforms
    out = run("sh:hasValue 3", "ex:a ex:p 1, 2 .")
    assert [r.has_value for r in out.results] == [False]
    assert components(out) == {SH.HasValueConstraintComponent}


def test_in():
    out = run('sh:in ( 1 "a" ex:i )', 'ex:a ex:p 1, "a", ex:i, 2, "b" .')
    assert {text(v) for v in values(out)} == {"2", "b"}
    assert components(out) == {SH.InConstraintComponent}


def test_in_malformed_raises():
    with pytest.raises(ShapeError):
        run("sh:in 1", "ex:a ex:p 1 .")


# sh:in as a node expression (Node Expressions 8, Dynamic SHACL): the output at the focus node is the list.
SHNEX_PREFIX = "@prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> . "


def run_in_expression(data: str, targets: str = "ex:a, ex:b"):
    shapes = Graph().parse(
        data=PREFIXES + SHNEX_PREFIX + f"ex:S a sh:NodeShape ; sh:targetNode {targets} ; "
        "sh:property [ sh:path ex:p ; sh:in [ shnex:pathValues ex:q ] ] .",
        format="turtle",
    )
    return validate(Graph().parse(data=PREFIXES + data, format="turtle"), shapes)


def test_in_node_expression_gives_the_members_at_each_focus_node():
    out = run_in_expression("ex:a ex:q 1, 2 ; ex:p 1, 2, 3 . ex:b ex:q 3 ; ex:p 1, 3 .")
    assert {(r.focus, text(r.value)) for r in out.results} == {(EX.a, "3"), (EX.b, "1")}  # 3 is fine at ex:b only
    assert components(out) == {SH.InConstraintComponent}


def test_in_node_expression_with_no_output_allows_nothing():
    out = run_in_expression("ex:a ex:p 1 .", targets="ex:a")
    assert {text(v) for v in values(out)} == {"1"}


def test_in_node_expression_is_not_cached_across_focus_nodes_and_a_list_still_works():
    shapes = Graph().parse(
        data=PREFIXES + SHNEX_PREFIX + "ex:S a sh:NodeShape ; sh:targetNode ex:a, ex:b ; sh:property "
        "[ sh:path ex:p ; sh:in ( 1 ) ], [ sh:path ex:r ; sh:in [ shnex:pathValues ex:q ] ] .",
        format="turtle",
    )
    data = Graph().parse(data=PREFIXES + "ex:a ex:p 1 ; ex:q 5 ; ex:r 5 . ex:b ex:p 1 ; ex:q 6 ; ex:r 5 .", format="turtle")
    assert [(r.focus, text(r.value)) for r in validate(data, shapes).results] == [(EX.b, "5")]


def test_in_blank_node_without_an_expression_still_raises():
    with pytest.raises(ShapeError):
        run("sh:in [ ex:nothing 1 ]", "ex:a ex:p 1 .")
