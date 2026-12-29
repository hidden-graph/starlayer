"""SHACL Core 2.1.1 (issue 174): a component with one parameter gets one constraint per value (conjunction); a shape with several values for a
parameter of a component that declares more than one parameter (optional ones count) is ill-formed: ShapeError kind "compile"."""

import pytest
from starlayer.graph import StarGraph
from starlayer.shacl import ShapeError, StarShacl, validate

P = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
DATA = P + "ex:a a ex:Person ; ex:age 10 ."


def graph(ttl: str) -> StarGraph:
    g = StarGraph()
    g.parse(data=P + ttl, format="turtle")
    return g


def shapes(extra_param: str, given: str) -> StarGraph:
    return graph(f"""
    ex:C a sh:ConstraintComponent ; sh:parameter [ sh:path ex:min ] ; {extra_param}
      sh:propertyValidator [ a sh:SPARQLSelectValidator ;
        sh:select "SELECT $this $value WHERE {{ $this $PATH $value . FILTER ($value < $min) }}" ] .
    ex:S a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:age ; {given} ] .""")


def test_one_parameter_two_values_is_a_conjunction() -> None:
    for _ in range(3):
        report = validate(data_graph=graph("ex:a a ex:Person ; ex:age 10 ."), shacl_graph=shapes("", "ex:min 5, 20"))
        assert not report.conforms
        assert len(report.results) == 1


def test_one_parameter_all_values_ok() -> None:
    assert validate(data_graph=graph("ex:a a ex:Person ; ex:age 10 ."), shacl_graph=shapes("", "ex:min 5, 8")).conforms


@pytest.mark.parametrize("extra", ["sh:parameter [ sh:path ex:other ] ;", "sh:parameter [ sh:path ex:other ; sh:optional true ] ;"])
@pytest.mark.parametrize("given", ["ex:min 5, 20 ; ex:other 1", "ex:min 5 ; ex:other 1, 2"])
def test_several_values_with_several_parameters_is_ill_formed(extra, given) -> None:
    g = shapes(extra, given)
    with pytest.raises(ShapeError) as raised:
        StarShacl(source=g)
    assert raised.value.kind == "compile"
    assert "example.org/C" in str(raised.value) and ("example.org/min" in str(raised.value) or "example.org/other" in str(raised.value))
    with pytest.raises(ShapeError):
        validate(data_graph=graph("ex:a a ex:Person ; ex:age 10 ."), shacl_graph=g)


def test_several_parameters_one_value_each_is_fine() -> None:
    g = shapes("sh:parameter [ sh:path ex:other ; sh:optional true ] ;", "ex:min 20 ; ex:other 1")
    assert not validate(data_graph=graph("ex:a a ex:Person ; ex:age 10 ."), shacl_graph=g).conforms
