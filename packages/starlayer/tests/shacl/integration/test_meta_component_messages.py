"""GitHub issue #196: the shapes about constraint components say in plain words what is wrong and what to do, not the engine's
generic wording ("Needs at least 1 value", "violates sh:node", "violates sh:or"); a ``{$name}`` placeholder in an
``sh:labelTemplate`` that no parameter has is reported."""

import pytest
from starlayer.graph import StarGraph as Graph
from starlayer.shacl import ShapeError
from starlayer.shacl.meta_shapes import meta_validate

PREFIXES = """
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix ex: <http://example.org/> .
"""
ASK = "[ sh:ask 'ASK { }' ]"
SELECT = "[ sh:select 'SELECT $this WHERE { }' ]"
COMPONENT = "ex:C a sh:ConstraintComponent ;"


def _problems(ttl: str) -> str:
    graph = Graph()
    graph.parse(data=PREFIXES + ttl, format="turtle")
    try:
        report = meta_validate(shacl_graph=graph)
    except ShapeError as error:
        return str(error)
    assert report.conforms, "expected the shapes to be refused"
    return ""


@pytest.mark.parametrize(
    ("ttl", "words"),
    [
        (f"{COMPONENT} sh:validator {ASK} .", ["needs at least one sh:parameter"]),
        (f"{COMPONENT} sh:parameter [ sh:path ex:p ] ; sh:nodeValidator {ASK} .", ["sh:nodeValidator takes a SELECT validator", "not an ASK"]),
        (f"{COMPONENT} sh:parameter [ sh:path ex:p ] ; sh:propertyValidator {ASK} .", ["sh:propertyValidator takes a SELECT validator", "not an ASK"]),
        (f"{COMPONENT} sh:parameter [ sh:path ex:p ] ; sh:validator {SELECT} .", ["sh:validator takes an ASK validator", "not a SELECT"]),
        (f"{COMPONENT} sh:parameter [ sh:path ex:p ] .", ["needs a validator", "sh:validator, sh:nodeValidator or sh:propertyValidator"]),
        (f"{COMPONENT} sh:parameter [ sh:optional true ] ; sh:validator {ASK} .", ["needs exactly one sh:path"]),
        (f"{COMPONENT} sh:parameter [ sh:path ex:p ] ; sh:labelTemplate 'a {{$q}} b {{$p}}' ; sh:validator {ASK} .", ["placeholder q", "no parameter of that name"]),
    ],
)
def test_the_message_says_what_is_wrong(ttl, words):
    problems = _problems(ttl)
    for word in words:
        assert word in problems, problems
    for generic in ("violates sh:node", "violates sh:or", "Needs at least 1 value, found 0"):
        assert generic not in problems, problems


def test_a_label_template_naming_parameters_and_the_special_variables_is_accepted():
    ttl = f"{COMPONENT} sh:parameter [ sh:path ex:p ] ; sh:labelTemplate 'a {{$p}} b {{?p}} c {{$this}} {{$value}} {{$PATH}}' ; sh:validator {ASK} ."
    assert _problems(ttl) == ""
