"""Dynamic SHACL (Node Expressions section 8): a scalar constraint parameter computed by a node expression at each focus node.

Each parameter is checked against a static twin: the shape that writes the value the expression computes must report the same results.
"""

import pytest
from starlayer.errors import ShapeError
from starlayer.graph import StarLayerGraph
from starlayer.shacl import validate
from starlayer.shacl.engine.dynamic import Dynamic
from starlayer.shacl.engine.terms import engine_view
from tests.support.errors import raises_kind

PREFIXES = """
@prefix ex: <http://example.org/> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
"""


def graph(ttl: str) -> StarLayerGraph:
    g = StarLayerGraph()
    g.parse(data=PREFIXES + ttl, format="turtle")
    return g


def shape(body: str, target: str = "sh:targetClass ex:Person") -> StarLayerGraph:
    return graph(f"ex:S a sh:NodeShape ; {target} ; sh:property [ sh:path ex:v ; {body} ] .")


def outcome(report) -> list:
    return sorted((str(r.focus), str(r.component)) for r in report.results)


# Two countries state the limit; a person's limit is the one their country states.
def people(rows: list, limits: dict) -> StarLayerGraph:
    lines = [f"ex:{c} ex:limit {lim} ." for c, lim in limits.items()]
    for name, country, values in rows:
        lines.append(f"ex:{name} a ex:Person ; ex:country ex:{country} ; " + " ; ".join(f"ex:v {v}" for v in values) + " .")
    return graph("\n".join(lines))


COMPUTED = "[ shnex:pathValues ( ex:country ex:limit ) ]"
ROWS = [("a", "X", ["1", "2"]), ("b", "Y", ["1", "2"]), ("c", "X", ['"abc"']), ("d", "Y", ['"abcdef"']), ("e", "X", [])]


@pytest.mark.parametrize(
    ("parameter", "x", "y"),
    [
        ("sh:minCount", "2", "1"),
        ("sh:maxCount", "1", "3"),
        ("sh:minLength", "5", "1"),
        ("sh:maxLength", "3", "9"),
        ("sh:minInclusive", "2", "1"),
        ("sh:minExclusive", "1", "0"),
        ("sh:maxInclusive", "1", "5"),
        ("sh:maxExclusive", "2", "9"),
        ("sh:hasValue", "2", "7"),
        ("sh:pattern", '"^a"', '"^z"'),
    ],
)
def test_a_computed_parameter_gives_the_results_of_its_static_twin(parameter, x, y):
    computed = validate(people(ROWS, {"X": x, "Y": y}), shape(f"{parameter} {COMPUTED}"))
    expected = []
    for static_value, country in ((x, "X"), (y, "Y")):
        own = [row for row in ROWS if row[1] == country]
        expected += outcome(validate(people(own, {country: static_value}), shape(f"{parameter} {static_value}")))
    assert outcome(computed) == sorted(expected)


def test_the_spec_example_a_minimum_age_by_country():
    data = graph(
        """
        ex:USA ex:minAge 35 . ex:UK ex:minAge 18 .
        ex:a a ex:Person ; ex:country ex:USA ; ex:v 30 .
        ex:b a ex:Person ; ex:country ex:USA ; ex:v 40 .
        ex:c a ex:Person ; ex:country ex:UK ; ex:v 20 .
        ex:d a ex:Person ; ex:country ex:UK ; ex:v 10 .
        """
    )
    report = validate(data, shape("sh:minInclusive [ shnex:pathValues ( ex:country ex:minAge ) ]"))
    assert sorted(str(r.focus).rsplit("/", 1)[-1] for r in report.results) == ["a>", "d>"]
    assert any("at least 35" in str(r.messages) for r in report.results), "the message names the computed bound"
    assert any("at least 18" in str(r.messages) for r in report.results)


def test_a_constant_expression_computes_the_same_value_everywhere():
    data = people(ROWS, {"X": "1", "Y": "1"})
    report = validate(data, shape("sh:maxCount [ shnex:sum ( 0 1 ) ]"))
    assert outcome(report) == outcome(validate(data, shape("sh:maxCount 1")))


@pytest.mark.parametrize("expression", ["[ shnex:pathValues ( ex:country ex:nothing ) ]", "[ shnex:pathValues ( ex:country ex:several ) ]"])
def test_an_expression_with_no_node_or_several_is_an_error(expression):
    data = graph("ex:X ex:several 1, 2 . ex:a a ex:Person ; ex:country ex:X ; ex:v 1 .")
    with raises_kind("expression"):
        validate(data, shape(f"sh:minCount {expression}"))


def test_a_computed_value_is_checked_as_a_written_one_is():
    data = graph("ex:X ex:limit ex:notANumber . ex:a a ex:Person ; ex:country ex:X ; ex:v 1 .")
    for parameter, reason in (("sh:minInclusive", "needs a literal"), ("sh:minCount", "non-negative")):
        with pytest.raises(ShapeError, match=reason) as info:
            validate(data, shape(f"{parameter} {COMPUTED}"))
        assert info.value.kind == "compile"


def _property_shape(plan):
    (node,) = plan.all_shape_nodes()
    return plan.shape(plan.shape(node).property_shapes[0])


def test_a_shape_with_no_expression_keeps_plain_parameters():
    from starlayer.shacl.engine.executor import constraints_of
    from starlayer.shacl.engine.plan import Plan

    plan = Plan(shapes_graph=engine_view(shape("sh:minCount 1 ; sh:pattern \"a\" ; sh:minInclusive 1"), "shapes graph")).compile()
    kinds = {type(present) for _s, present, *_ in constraints_of(plan, _property_shape(plan))}
    assert Dynamic not in kinds and kinds <= {dict}


def test_a_shape_with_one_pays_for_that_parameter_only():
    from starlayer.shacl.engine.executor import constraints_of
    from starlayer.shacl.engine.plan import Plan

    plan = Plan(shapes_graph=engine_view(shape(f"sh:minCount 1 ; sh:minInclusive {COMPUTED}"), "shapes graph")).compile()
    found = {s.iri.value.rsplit("#", 1)[-1]: type(p) for s, p, *_ in constraints_of(plan, _property_shape(plan))}
    assert found["MinInclusiveConstraintComponent"] is Dynamic and found["MinCountConstraintComponent"] is dict


def test_the_computed_pattern_is_compiled_for_each_value_not_kept_for_the_shape():
    data = graph('ex:P ex:limit "^a" . ex:Q ex:limit "^z" . ex:a a ex:Person ; ex:country ex:P ; ex:v "abc" . ex:b a ex:Person ; ex:country ex:Q ; ex:v "abc" .')
    report = validate(data, shape(f"sh:pattern {COMPUTED}"))
    assert sorted(str(r.focus).rsplit("/", 1)[-1] for r in report.results) == ["b>"]


# ---- stage 2: a list parameter, whose members are the output nodes of the expression ------------------------------------------------


LANGS = 'ex:X ex:langs "en", "fr" . ex:Y ex:langs "de" . ex:Z ex:langs "en-US" .'
LANGUAGE_ROWS = (
    'ex:a a ex:Person ; ex:country ex:X ; ex:v "hi"@en .\n'
    'ex:b a ex:Person ; ex:country ex:X ; ex:v "salut"@fr .\n'
    'ex:c a ex:Person ; ex:country ex:Y ; ex:v "hi"@en .\n'
    'ex:d a ex:Person ; ex:country ex:Y ; ex:v "hallo"@de .\n'
    'ex:e a ex:Person ; ex:country ex:X ; ex:v "plain" .\n'
    'ex:f a ex:Person ; ex:country ex:Z ; ex:v "hello"@en-GB .\n'
    'ex:g a ex:Person ; ex:country ex:Z ; ex:v "hello"@en-US .'
)


def test_a_computed_language_list_gives_the_results_of_its_static_twin():
    data = graph(LANGS + LANGUAGE_ROWS)
    computed = validate(data, shape("sh:languageIn [ shnex:pathValues ( ex:country ex:langs ) ]"))
    expected = []
    for country, written in (("X", '( "en" "fr" )'), ("Y", '( "de" )'), ("Z", '( "en-US" )')):
        own = graph("\n".join(line for line in LANGUAGE_ROWS.split("\n") if f"ex:country ex:{country}" in line))
        expected += outcome(validate(own, shape(f"sh:languageIn {written}")))
    assert outcome(computed) == sorted(expected)
    assert sorted(str(r.focus).rsplit("/", 1)[-1] for r in computed.results) == ["c>", "e>", "f>"]
    assert any('language tag in "de"' in str(r.messages) for r in computed.results), "the message lists the computed ranges"


def test_a_computed_language_list_may_be_empty_so_every_value_fails():
    data = graph('ex:a a ex:Person ; ex:country ex:X ; ex:v "hi"@en .')
    report = validate(data, shape("sh:languageIn [ shnex:pathValues ( ex:country ex:langs ) ]"))
    assert [str(r.focus).rsplit("/", 1)[-1] for r in report.results] == ["a>"]


def test_a_computed_language_member_must_be_a_string():
    data = graph('ex:X ex:langs 5 . ex:a a ex:Person ; ex:country ex:X ; ex:v "hi"@en .')
    with pytest.raises(ShapeError, match="string literal") as info:
        validate(data, shape("sh:languageIn [ shnex:pathValues ( ex:country ex:langs ) ]"))
    assert info.value.kind == "compile"


def test_the_computed_shapes_pass_the_meta_check():
    data = graph(LANGS + LANGUAGE_ROWS)
    body = "sh:languageIn [ shnex:pathValues ( ex:country ex:langs ) ] ; sh:minCount [ shnex:pathValues ( ex:country ex:count ) ]"
    data.parse(data=PREFIXES + "ex:X ex:count 1 . ex:Y ex:count 1 . ex:Z ex:count 1 .", format="turtle")
    assert validate(data, shape(body), meta_shacl=True) is not None


def test_sh_in_computed_at_each_focus_node_gives_the_results_of_its_static_twin():
    data = graph('ex:X ex:code 1, 2 . ex:Y ex:code 3 . ex:a a ex:Person ; ex:country ex:X ; ex:v 1, 3 . ex:b a ex:Person ; ex:country ex:Y ; ex:v 3, 1 .')
    computed = validate(data, shape("sh:in [ shnex:pathValues ( ex:country ex:code ) ]"))
    expected = []
    for country, written, person in (("X", "( 1 2 )", "a"), ("Y", "( 3 )", "b")):
        own = graph(f"ex:{person} a ex:Person ; ex:country ex:{country} ; ex:v " + ("1, 3" if person == "a" else "3, 1") + " .")
        expected += outcome(validate(own, shape(f"sh:in {written}")))
    assert outcome(computed) == sorted(expected)
