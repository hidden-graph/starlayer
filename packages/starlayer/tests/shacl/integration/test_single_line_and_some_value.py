import pytest
from starlayer.graph import StarGraph
from starlayer.shacl import ShapeError, StarShaclProcessor
from tests.support.terms import Namespace

from ._rdflib_view import rd
from ._shape_loader import load_shape

EX = Namespace("http://example.org/")
SH = Namespace("http://www.w3.org/ns/shacl#")
# Mirrors the SHACL 1.2 Core spec's own examples for sh:singleLine and
# sh:someValue.


def _violation_components(result) -> set:
    return {o for _, _, o in rd(result.report_graph).triples((None, SH.sourceConstraintComponent, None))}


def test_single_line_conforms_and_allows_explicit_multiline_opt_out() -> None:
    shapes = StarGraph()
    shapes.parse(data=load_shape("shacl12_single_line.ttl"), format="turtle")

    data = StarGraph()
    data.parse(
        data="""
            @prefix ex: <http://example.org/> .
            @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
            ex:t1 a ex:Thing ; rdfs:label "hello" ; rdfs:comment "line1\\nline2" .
        """,
        format="turtle",
    )

    validator = StarShaclProcessor(shacl_graph=shapes)
    validator.meta_shacl = False
    result = validator.validate(data_graph=data)

    assert result.conforms is True


def test_single_line_violates_when_value_contains_line_break() -> None:
    shapes = StarGraph()
    shapes.parse(data=load_shape("shacl12_single_line.ttl"), format="turtle")

    data = StarGraph()
    data.parse(
        data="""
            @prefix ex: <http://example.org/> .
            @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
            ex:t2 a ex:Thing ; rdfs:label "hello\\nworld" .
        """,
        format="turtle",
    )

    validator = StarShaclProcessor(shacl_graph=shapes)
    validator.meta_shacl = False
    result = validator.validate(data_graph=data)

    assert result.conforms is False
    assert SH.SingleLineConstraintComponent in _violation_components(result)


def test_single_line_string_literal_false_is_rejected_not_silently_enabled() -> None:
    """Found 2026-07-20 via the same audit that caught the analogous
    sh:closed "false" bug (see tests/integration/test_closed_by_types.py):
    SingleLineConstraintComponent.__init__ used bare bool(value) instead of
    checking the literal's datatype - bool("false") is True in Python
    regardless of the string's content, so sh:singleLine "false" was
    silently *enabling* the check instead of disabling it. Now raises a
    clean ShapeError instead.
    """
    shapes = StarGraph()
    shapes.parse(
        data="""
            @prefix ex: <http://example.org/> .
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Thing ;
              sh:property [ sh:path ex:title ; sh:singleLine "false" ] .
        """,
        format="turtle",
    )
    data = StarGraph()
    data.parse(
        data="""
            @prefix ex: <http://example.org/> .
            ex:t1 a ex:Thing ; ex:title "line1\\nline2" .
        """,
        format="turtle",
    )

    with pytest.raises(ShapeError, check=lambda e: e.kind == "compile", match="xsd:boolean literal"):
        StarShaclProcessor(shacl_graph=shapes, meta_shacl=False).validate(data_graph=data)


def test_some_value_conforms_when_one_value_matches() -> None:
    shapes = StarGraph()
    shapes.parse(data=load_shape("shacl12_some_value.ttl"), format="turtle")

    data = StarGraph()
    data.parse(
        data="""
            @prefix ex: <http://example.org/> .
            ex:farmer1 a ex:Farmer ; ex:tendsAnimal ex:duck1, ex:cow1 .
            ex:duck1 a ex:Duck .
        """,
        format="turtle",
    )

    validator = StarShaclProcessor(shacl_graph=shapes)
    validator.meta_shacl = False
    result = validator.validate(data_graph=data)

    assert result.conforms is True


def test_some_value_violates_when_no_value_matches() -> None:
    shapes = StarGraph()
    shapes.parse(data=load_shape("shacl12_some_value.ttl"), format="turtle")

    data = StarGraph()
    data.parse(
        data="""
            @prefix ex: <http://example.org/> .
            ex:farmer2 a ex:Farmer ; ex:tendsAnimal ex:cow1, ex:cow2 .
        """,
        format="turtle",
    )

    validator = StarShaclProcessor(shacl_graph=shapes)
    validator.meta_shacl = False
    result = validator.validate(data_graph=data)

    assert result.conforms is False
    assert SH.SomeValueConstraintComponent in _violation_components(result)
