"""Dynamic SHACL (Node Expressions section 8): a scalar constraint parameter computed by a node expression at each focus node.

Each parameter is checked against a static twin: the shape that writes the value the expression computes must report the same results.
"""

import pytest
from starlayer.errors import ShapeError
from starlayer.graph import StarGraph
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


def graph(ttl: str) -> StarGraph:
    g = StarGraph()
    g.parse(data=PREFIXES + ttl, format="turtle")
    return g


def shape(body: str, target: str = "sh:targetClass ex:Person") -> StarGraph:
    return graph(f"ex:S a sh:NodeShape ; {target} ; sh:property [ sh:path ex:v ; {body} ] .")


def outcome(report) -> list:
    return sorted((str(r.focus), str(r.component)) for r in report.results)


# Two countries state the limit; a person's limit is the one their country states.
def people(rows: list, limits: dict) -> StarGraph:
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
    computed = validate(data_graph=people(ROWS, {"X": x, "Y": y}), shacl_graph=shape(f"{parameter} {COMPUTED}"))
    expected = []
    for static_value, country in ((x, "X"), (y, "Y")):
        own = [row for row in ROWS if row[1] == country]
        expected += outcome(validate(data_graph=people(own, {country: static_value}), shacl_graph=shape(f"{parameter} {static_value}")))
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
    report = validate(data_graph=data, shacl_graph=shape("sh:minInclusive [ shnex:pathValues ( ex:country ex:minAge ) ]"))
    assert sorted(str(r.focus).rsplit("/", 1)[-1] for r in report.results) == ["a>", "d>"]
    assert any("at least 35" in str(r.messages) for r in report.results), "the message names the computed bound"
    assert any("at least 18" in str(r.messages) for r in report.results)


def test_a_constant_expression_computes_the_same_value_everywhere():
    data = people(ROWS, {"X": "1", "Y": "1"})
    report = validate(data_graph=data, shacl_graph=shape("sh:maxCount [ shnex:sum ( 0 1 ) ]"))
    assert outcome(report) == outcome(validate(data_graph=data, shacl_graph=shape("sh:maxCount 1")))


@pytest.mark.parametrize("expression", ["[ shnex:pathValues ( ex:country ex:nothing ) ]", "[ shnex:pathValues ( ex:country ex:several ) ]"])
def test_an_expression_with_no_node_or_several_is_an_error(expression):
    data = graph("ex:X ex:several 1, 2 . ex:a a ex:Person ; ex:country ex:X ; ex:v 1 .")
    with raises_kind("expression"):
        validate(data_graph=data, shacl_graph=shape(f"sh:minCount {expression}"))


def test_a_computed_value_is_checked_as_a_written_one_is():
    data = graph("ex:X ex:limit ex:notANumber . ex:a a ex:Person ; ex:country ex:X ; ex:v 1 .")
    for parameter, reason in (("sh:minInclusive", "needs a literal"), ("sh:minCount", "non-negative")):
        with pytest.raises(ShapeError, match=reason) as info:
            validate(data_graph=data, shacl_graph=shape(f"{parameter} {COMPUTED}"))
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
    report = validate(data_graph=data, shacl_graph=shape(f"sh:pattern {COMPUTED}"))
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
    computed = validate(data_graph=data, shacl_graph=shape("sh:languageIn [ shnex:pathValues ( ex:country ex:langs ) ]"))
    expected = []
    for country, written in (("X", '( "en" "fr" )'), ("Y", '( "de" )'), ("Z", '( "en-US" )')):
        own = graph("\n".join(line for line in LANGUAGE_ROWS.split("\n") if f"ex:country ex:{country}" in line))
        expected += outcome(validate(data_graph=own, shacl_graph=shape(f"sh:languageIn {written}")))
    assert outcome(computed) == sorted(expected)
    assert sorted(str(r.focus).rsplit("/", 1)[-1] for r in computed.results) == ["c>", "e>", "f>"]
    assert any('language tag in "de"' in str(r.messages) for r in computed.results), "the message lists the computed ranges"


def test_a_computed_language_list_may_be_empty_so_every_value_fails():
    data = graph('ex:a a ex:Person ; ex:country ex:X ; ex:v "hi"@en .')
    report = validate(data_graph=data, shacl_graph=shape("sh:languageIn [ shnex:pathValues ( ex:country ex:langs ) ]"))
    assert [str(r.focus).rsplit("/", 1)[-1] for r in report.results] == ["a>"]


def test_a_computed_language_member_must_be_a_string():
    data = graph('ex:X ex:langs 5 . ex:a a ex:Person ; ex:country ex:X ; ex:v "hi"@en .')
    with pytest.raises(ShapeError, match="string literal") as info:
        validate(data_graph=data, shacl_graph=shape("sh:languageIn [ shnex:pathValues ( ex:country ex:langs ) ]"))
    assert info.value.kind == "compile"


def test_the_computed_shapes_pass_the_meta_check():
    data = graph(LANGS + LANGUAGE_ROWS)
    body = "sh:languageIn [ shnex:pathValues ( ex:country ex:langs ) ] ; sh:minCount [ shnex:pathValues ( ex:country ex:count ) ]"
    data.parse(data=PREFIXES + "ex:X ex:count 1 . ex:Y ex:count 1 . ex:Z ex:count 1 .", format="turtle")
    assert validate(data_graph=data, shacl_graph=shape(body), meta_shacl=True) is not None


def test_sh_in_computed_at_each_focus_node_gives_the_results_of_its_static_twin():
    data = graph('ex:X ex:code 1, 2 . ex:Y ex:code 3 . ex:a a ex:Person ; ex:country ex:X ; ex:v 1, 3 . ex:b a ex:Person ; ex:country ex:Y ; ex:v 3, 1 .')
    computed = validate(data_graph=data, shacl_graph=shape("sh:in [ shnex:pathValues ( ex:country ex:code ) ]"))
    expected = []
    for country, written, person in (("X", "( 1 2 )", "a"), ("Y", "( 3 )", "b")):
        own = graph(f"ex:{person} a ex:Person ; ex:country ex:{country} ; ex:v " + ("1, 3" if person == "a" else "3, 1") + " .")
        expected += outcome(validate(data_graph=own, shacl_graph=shape(f"sh:in {written}")))
    assert outcome(computed) == sorted(expected)


# ---- stage 3: sh:class, sh:datatype and sh:nodeKind; the output nodes are the alternatives (a union, as a list of them is) ----------


def test_a_computed_class_is_a_union_of_the_classes_it_computes():
    data = graph(
        """
        ex:A ex:accepts ex:Animal . ex:B ex:accepts ex:Animal, ex:Thing .
        ex:dog a ex:Animal . ex:rock a ex:Thing . ex:car a ex:Machine .
        ex:a a ex:Person ; ex:country ex:A ; ex:v ex:dog, ex:rock .
        ex:b a ex:Person ; ex:country ex:B ; ex:v ex:dog, ex:rock .
        ex:c a ex:Person ; ex:country ex:B ; ex:v ex:car .
        """
    )
    computed = validate(data_graph=data, shacl_graph=shape("sh:class [ shnex:pathValues ( ex:country ex:accepts ) ]"))
    # a union per focus node: A accepts animals only, B animals or things
    assert sorted(str(r.focus).rsplit("/", 1)[-1] for r in computed.results) == ["a>", "c>"]
    assert any("be an instance of one of" in str(r.messages) for r in computed.results), "the message lists the computed classes"


def test_a_computed_datatype_gives_the_results_of_its_static_twin():
    # (a list of datatypes is a union, so is the output of the expression)
    data = graph(
        """
        ex:A ex:type xsd:integer . ex:B ex:type xsd:string, xsd:integer .
        ex:a a ex:Person ; ex:country ex:A ; ex:v 1 .
        ex:b a ex:Person ; ex:country ex:A ; ex:v "x" .
        ex:c a ex:Person ; ex:country ex:B ; ex:v "x" .
        ex:d a ex:Person ; ex:country ex:B ; ex:v 2.5 .
        """
    )
    computed = validate(data_graph=data, shacl_graph=shape("sh:datatype [ shnex:pathValues ( ex:country ex:type ) ]"))
    expected = []
    for person, written in (("a", "xsd:integer"), ("b", "xsd:integer"), ("c", "( xsd:string xsd:integer )"), ("d", "( xsd:string xsd:integer )")):
        own = graph(
            {
                "a": "ex:a a ex:Person ; ex:v 1 .",
                "b": "ex:b a ex:Person ; ex:v \"x\" .",
                "c": "ex:c a ex:Person ; ex:v \"x\" .",
                "d": "ex:d a ex:Person ; ex:v 2.5 .",
            }[person]
        )
        expected += outcome(validate(data_graph=own, shacl_graph=shape(f"sh:datatype {written}")))
    assert outcome(computed) == sorted(expected)
    assert sorted(str(r.focus).rsplit("/", 1)[-1] for r in computed.results) == ["b>", "d>"]


def test_a_computed_node_kind_gives_the_results_of_its_static_twin():
    data = graph(
        """
        ex:A ex:kind sh:IRI . ex:B ex:kind sh:Literal, sh:BlankNode .
        ex:a a ex:Person ; ex:country ex:A ; ex:v ex:x .
        ex:b a ex:Person ; ex:country ex:A ; ex:v "text" .
        ex:c a ex:Person ; ex:country ex:B ; ex:v "text" .
        ex:d a ex:Person ; ex:country ex:B ; ex:v ex:x .
        """
    )
    report = validate(data_graph=data, shacl_graph=shape("sh:nodeKind [ shnex:pathValues ( ex:country ex:kind ) ]"))
    assert sorted(str(r.focus).rsplit("/", 1)[-1] for r in report.results) == ["b>", "d>"]
    assert any("be" in str(r.messages) and "IRI" in str(r.messages) for r in report.results)


@pytest.mark.parametrize(
    ("parameter", "setup", "reason"),
    [
        ("sh:class", "ex:X ex:t 5 .", "IRIs or blank nodes"),
        ("sh:datatype", "ex:X ex:t 5 .", "IRI or a list of IRIs"),
        ("sh:nodeKind", "ex:X ex:t ex:NotAKind .", "node kinds"),
    ],
)
def test_a_computed_class_datatype_or_node_kind_is_checked_as_a_written_one_is(parameter, setup, reason):
    data = graph(setup + " ex:a a ex:Person ; ex:country ex:X ; ex:v 1 .")
    with pytest.raises(ShapeError, match=reason) as info:
        validate(data_graph=data, shacl_graph=shape(f"{parameter} [ shnex:pathValues ( ex:country ex:t ) ]"))
    assert info.value.kind == "compile"


def test_nothing_computed_for_a_value_type_parameter_accepts_no_value():
    data = graph("ex:X ex:t ex:T . ex:a a ex:Person ; ex:country ex:X ; ex:v 1 .")
    for parameter in ("sh:class", "sh:datatype"):
        report = validate(data_graph=data, shacl_graph=shape(f"{parameter} [ shnex:pathValues ( ex:country ex:nothing ) ]"))
        assert [str(r.focus).rsplit("/", 1)[-1] for r in report.results] == ["a>"], parameter


@pytest.mark.parametrize(("parameter", "member"), [("sh:class", "ex:T"), ("sh:datatype", "xsd:integer"), ("sh:nodeKind", "sh:IRI")])
def test_the_value_type_parameters_pass_the_meta_check_when_computed(parameter, member):
    data = graph(f"ex:X ex:t {member} . ex:a a ex:Person ; ex:country ex:X ; ex:v 1 .")
    assert validate(data_graph=data, shacl_graph=shape(f"{parameter} [ shnex:pathValues ( ex:country ex:t ) ]"), meta_shacl=True).conforms is not None


# ---- forms: a computed count or sh:in is evaluated at the node and unknown without one -------------------------------------------------


def _form(shapes_ttl: str, data_ttl: str, node: str | None):
    from rdflib import URIRef
    from starlayer.graph.rdflib_bridge import foreign_to_engine
    from starlayer.shacl import build_form

    form = build_form(node_shape=foreign_to_engine(URIRef("http://example.org/PS")), shapes_graph=graph(shapes_ttl), data_graph=graph(data_ttl))
    if node is not None:
        form = form.load_data(foreign_to_engine(URIRef(node)))
    return form


FORM_SHAPES = (
    "ex:PS a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:v ; "
    "sh:minCount [ shnex:pathValues ( ex:country ex:least ) ] ; sh:maxCount [ shnex:pathValues ( ex:country ex:most ) ] ; "
    "sh:in [ shnex:pathValues ( ex:country ex:allowed ) ] ] ."
)
FORM_DATA = "ex:X ex:least 2 ; ex:most 4 ; ex:allowed ex:p, ex:q . ex:Y ex:least 0 ; ex:most 1 ; ex:allowed ex:r . ex:a a ex:Person ; ex:country ex:X . ex:b a ex:Person ; ex:country ex:Y ."


def test_a_form_without_a_node_does_not_know_a_computed_count_and_says_so():
    (field,) = _form(FORM_SHAPES, FORM_DATA, None).fields
    assert (field.min_count, field.max_count, field.required, field.choices) == (None, None, False, None)
    assert field.computed == ("sh:in", "sh:maxCount", "sh:minCount")


def test_a_form_at_a_node_evaluates_the_computed_counts_and_choices_there():
    for node, least, most, allowed in (("http://example.org/a", 2, 4, {"p", "q"}), ("http://example.org/b", 0, 1, {"r"})):
        (field,) = _form(FORM_SHAPES, FORM_DATA, node).fields
        assert (field.min_count, field.max_count, field.required) == (least, most, bool(least))
        assert {str(c.term.value).rsplit("/", 1)[-1] for c in field.choices} == allowed
        assert field.computed == ("sh:in", "sh:maxCount", "sh:minCount")


def test_a_form_of_a_shape_with_no_expression_says_nothing_computed():
    (field,) = _form("ex:PS a sh:NodeShape ; sh:property [ sh:path ex:v ; sh:minCount 1 ] .", "ex:a a ex:Person .", None).fields
    assert field.computed == () and field.min_count == 1


# ---- extract_subgraph: the triples a computed parameter's expression reads are in the fragment -----------------------------------------


def test_the_fragment_keeps_what_a_computed_parameter_reads():
    from rdflib import URIRef
    from starlayer.graph.rdflib_bridge import foreign_to_engine
    from starlayer.shacl import extract_subgraph

    data = graph("ex:X ex:minAge 18 . ex:X ex:note \"unrelated\" . ex:a a ex:Person ; ex:country ex:X ; ex:v 20 ; ex:other 1 .")
    shapes = shape("sh:minInclusive [ shnex:pathValues ( ex:country ex:minAge ) ]")
    fragment = extract_subgraph(data_graph=data, shacl_graph=shapes, shape=foreign_to_engine(URIRef("http://example.org/S")), focus_node=foreign_to_engine(URIRef("http://example.org/a")))
    triples = {(str(s.value).rsplit("/", 1)[-1], str(p.value).rsplit("/", 1)[-1]) for s, p, _o in fragment.triples((None, None, None))}
    assert ("a", "country") in triples and ("X", "minAge") in triples and ("a", "v") in triples, triples
    assert ("X", "note") not in triples and ("a", "other") not in triples, "only what the check read"


# ---- an expression that is constant is computed once ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("expression", "constant"),
    [
        ("[ shnex:sum ( 1 2 ) ]", True),
        ("[ shnex:sum ( [ shnex:sum ( 1 2 ) ] 3 ) ]", True),
        ("[ shnex:pathValues ( ex:country ex:limit ) ]", False),
        ("[ shnex:sum ( [ shnex:pathValues ( ex:country ex:limit ) ] 1 ) ]", False),
        ("[ shnex:focusNode ex:x ; shnex:pathValues ex:limit ]", False),
        ("[ shnex:count [ shnex:instancesOf ex:Thing ] ]", False),
        ('[ <http://www.w3.org/ns/sparql#rand> () ]', False),
        ("[ shnex:var \"x\" ]", False),
    ],
)
def test_which_expressions_are_found_constant(expression, constant):
    from starlayer.shacl.engine.dynamic import is_constant
    from starlayer.shacl.engine.plan import SH

    shapes = shape(f"sh:maxCount {expression}")
    engine = engine_view(shapes, "shapes graph")
    (value,) = [o for _s, p, o in engine.triples((None, None, None)) if p == SH.maxCount]
    assert is_constant(engine, value) is constant


def test_a_constant_expression_is_evaluated_once_and_gives_the_results_of_its_static_twin(monkeypatch):
    from starlayer.shacl.engine import dynamic

    data = people(ROWS, {"X": "1", "Y": "1"})
    calls = []
    real = dynamic.evaluate_expression
    monkeypatch.setattr(dynamic, "evaluate_expression", lambda *a, **k: calls.append(1) or real(*a, **k))
    report = validate(data_graph=data, shacl_graph=shape("sh:maxCount [ shnex:sum ( 0 1 ) ]"))
    assert outcome(report) == outcome(validate(data_graph=data, shacl_graph=shape("sh:maxCount 1")))
    assert len(calls) == 1, "once for the run, not once for each focus node"


def test_an_expression_that_reads_the_data_is_evaluated_at_each_focus_node(monkeypatch):
    from starlayer.shacl.engine import dynamic

    data = people(ROWS, {"X": "1", "Y": "1"})
    calls = []
    real = dynamic.evaluate_expression
    monkeypatch.setattr(dynamic, "evaluate_expression", lambda *a, **k: calls.append(1) or real(*a, **k))
    validate(data_graph=data, shacl_graph=shape(f"sh:maxCount {COMPUTED}"))
    assert len(calls) == 5, "the five people"
