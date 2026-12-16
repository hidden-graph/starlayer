"""SPARQL Extensions 4.2.1 (issue 194): a shape that gives a declared constraint component a parameter value the parameter's own
constraints forbid is ill-formed; StarLayer raises ShapeError kind "compile" when the plan is compiled instead of running the component."""

import pytest
from starlayer.graph import StarLayerGraph
from starlayer.shacl import ShapeError, StarShaclProcessor, validate

PREFIXES = """@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> . @prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> .
"""
DATA = PREFIXES + "ex:a ex:score 80 ."


def graph(ttl: str) -> StarLayerGraph:
    g = StarLayerGraph()
    g.parse(data=PREFIXES + ttl, format="turtle")
    return g


def shapes(parameter: str, given: str, optional_second: bool = False) -> StarLayerGraph:
    second = "sh:parameter [ sh:path ex:other ; sh:optional true ] ;" if optional_second else ""
    return graph(f"""
    ex:C a sh:ConstraintComponent ; sh:parameter [ sh:path ex:p ; {parameter} ] ; {second}
      sh:validator [ a sh:SPARQLAskValidator ; sh:ask "ASK {{ FILTER (?value >= 0) }}" ] .
    ex:S a sh:NodeShape ; sh:targetSubjectsOf ex:score ; sh:property [ sh:path ex:score ; {given} ] .""")


CASES = [
    ("sh:datatype xsd:integer", 'ex:p "abc"', "datatype"),
    ("sh:nodeKind sh:IRI", 'ex:p "abc"', "IRI"),
    ("sh:class ex:K", "ex:p ex:notK", "K"),
    ("sh:in (1 2)", "ex:p 3", "3"),
    ('sh:pattern "^a"', 'ex:p "b"', "pattern"),
    ("sh:datatype xsd:integer", 'ex:p 1, "abc"', "abc"),  # several values: each one is checked
]


@pytest.mark.parametrize(("parameter", "given", "word"), CASES)
def test_ill_formed_parameter_value_is_a_compile_error(parameter, given, word) -> None:
    g = shapes(parameter, given)
    with pytest.raises(ShapeError) as raised:
        StarShaclProcessor(shacl_graph=g)
    message = str(raised.value)
    assert raised.value.kind == "compile"
    assert "example.org/C" in message and "example.org/p" in message and word in message


def test_module_function_raises_per_call() -> None:
    data = graph("ex:a ex:score 80 .")
    with pytest.raises(ShapeError) as raised:
        validate(data, shapes("sh:datatype xsd:integer", 'ex:p "abc"'))
    assert raised.value.kind == "compile"


def test_well_formed_values_still_validate() -> None:
    data = graph("ex:a ex:score 80 .")
    g = shapes("sh:datatype xsd:integer", "ex:p 1", optional_second=True)  # ex:other is optional and missing (two values of ex:p would be ill-formed, issue 174)
    assert StarShaclProcessor(shacl_graph=g).validate(data_graph=data, meta_shacl=False).conforms is True
    assert validate(data, g).conforms is True


def test_node_expression_value_is_not_refused_at_compile() -> None:
    g = shapes("sh:datatype xsd:integer", "ex:p [ shnex:pathValues ex:score ]")
    StarShaclProcessor(shacl_graph=g)  # (a computed value is checked when it is computed)


def test_shape_that_does_not_use_the_component_is_not_checked() -> None:
    # ex:p on a shape of its own that no component use reaches is still a use: it is the shape's parameter. A component that no
    # shape gives a parameter of is not run at all.
    g = graph("""
    ex:C a sh:ConstraintComponent ; sh:parameter [ sh:path ex:p ; sh:datatype xsd:integer ] ;
      sh:validator [ a sh:SPARQLAskValidator ; sh:ask "ASK { }" ] .
    ex:S a sh:NodeShape ; sh:targetSubjectsOf ex:score ; sh:property [ sh:path ex:score ; sh:minCount "1"^^xsd:integer ] .""")
    StarShaclProcessor(shacl_graph=g)
