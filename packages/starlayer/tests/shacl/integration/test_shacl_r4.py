"""Fourth round of SHACL fixes (GitHub issues #82, #94, #104, #131, #136): each test fails on the code before the fix.

Where plain pySHACL is the oracle it is run in a separate interpreter (``python -I``) so StarLayer's process-global patches
cannot colour the answer."""


import pytest
from starlayer.graph import StarGraph
from starlayer.shacl import (
    ShapeError,
    StarShacl,
    apply_shacl_rules,
    extract_subgraph,
    validate,
)
from starlayer.shacl.engine.terms import text
from starlayer.shacl.engine.xpath_regex import needs_translation, xpath_regex_to_python
from starlayer.shacl.shape_types import infer_shacl_types
from tests.support.terms import SH, NamedNode, Namespace

EX = Namespace("http://example.org/")
P = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "


def _graph(ttl: str) -> StarGraph:
    graph = StarGraph()
    graph.parse(data=ttl, format="turtle")
    return graph


# --- close_shape / extract_subgraph ------------------------------------------------------------------------------------


@pytest.mark.parametrize(("keyword", "q_min"), [("or", 1), ("xone", 1), ("and", 0)])
def test_closed_form_accepts_the_fragment_of_a_logical_shape(keyword, q_min):
    shapes = _graph(
        P + f"ex:S a sh:NodeShape ; sh:targetClass ex:C ; sh:{keyword} ([sh:property [sh:path ex:p ; sh:minCount 1]] "
        f"[sh:property [sh:path ex:q ; sh:minCount {q_min}]]) ."
    )
    data = _graph(P + "ex:n a ex:C ; ex:p 1 ; ex:z 2 .")
    fragment = extract_subgraph(data_graph=data, shacl_graph=shapes)
    assert len(fragment) > 0
    closed = StarShacl(source=shapes).close_shape(EX.S)
    assert validate(data_graph=fragment, shacl_graph=closed, meta_shacl=False).conforms
    # the closed form is still strict: the whole data graph (with ex:z) does not conform
    assert not validate(data_graph=data, shacl_graph=closed, meta_shacl=False).conforms


def test_closed_form_accepts_the_fragment_of_complex_paths_and_equals():
    shapes = _graph(
        P + "ex:S a sh:NodeShape ; sh:targetClass ex:C ; sh:property [sh:path ex:p ; sh:equals ex:q] ; "
        "sh:property [sh:path (ex:r ex:s) ; sh:minCount 1] ."
    )
    data = _graph(P + "ex:n a ex:C ; ex:p 1 ; ex:q 1 ; ex:r ex:m ; ex:z 2 . ex:m ex:s 3 .")
    fragment = extract_subgraph(data_graph=data, shacl_graph=shapes)
    closed = StarShacl(source=shapes).close_shape(EX.S)
    assert validate(data_graph=fragment, shacl_graph=closed, meta_shacl=False).conforms


def test_extract_subgraph_of_a_deactivated_shape_is_empty():
    shapes = _graph(P + "ex:D a sh:NodeShape ; sh:deactivated true ; sh:targetClass ex:C ; sh:property [sh:path ex:q ; sh:minCount 1] .")
    data = _graph(P + "ex:a a ex:C ; ex:q 2 .")
    assert len(extract_subgraph(data_graph=data, shacl_graph=shapes, shape=EX.D)) == 0
    assert len(extract_subgraph(data_graph=data, shacl_graph=shapes)) == 0


# --- infer_shacl_types -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "ttl",
    [
        "ex:S sh:targetClass ex:C ; sh:property [sh:path ex:p ; sh:node ex:T ; sh:minCount 1] .",
        "ex:S sh:targetClass ex:C ; sh:or ( ex:A ex:B ) . ex:A sh:path ex:q .",
    ],
)
def test_infer_types_is_idempotent_and_never_types_vocabulary_terms(ttl):
    graph = _graph(P + ttl)
    first = infer_shacl_types(shacl_graph=graph).graph
    assert len(first) > 0
    for triple in first:
        graph.add(tuple(t for t in triple))
    assert len(infer_shacl_types(shacl_graph=graph).graph) == 0
    assert not [s for s, _p, _o in first if text(s).startswith(str(SH))]


# --- rules -------------------------------------------------------------------------------------------------------------

_DECLARE = '<http://ex/> sh:declare [ sh:prefix "ex" ; sh:namespace "http://ex/"^^<http://www.w3.org/2001/XMLSchema#anyURI> ] . '
_NO_BINDING_DATA = "<http://ex/q> <http://ex/r> <http://ex/s> ."


def test_global_sparql_rule_resolves_its_own_sh_prefixes_not_the_data_graphs_bindings():
    shapes = _graph(
        P
        + _DECLARE
        + '<http://ex/R> a sh:SPARQLRule ; sh:prefixes <http://ex/> ; sh:construct "CONSTRUCT { ex:g ex:made ex:c } WHERE { }" .'
    )
    result = apply_shacl_rules(data_graph=_graph(_NO_BINDING_DATA), shacl_graph=shapes)
    assert (NamedNode("http://ex/g"), NamedNode("http://ex/made"), NamedNode("http://ex/c")) in result


@pytest.mark.parametrize(
    "construct",
    ["CONSTRUCT { ?s <http://ex/p> ?o WHERE { ?s ?p ?o }", "CONSTRUCT { ?s zz:p ?o } WHERE { ?s ?p ?o }"],
)
def test_global_sparql_rule_with_a_bad_construct_raises(construct):
    shapes = _graph(P + f'<http://ex/R> a sh:SPARQLRule ; sh:construct "{construct}" .')
    with pytest.raises(ShapeError, match="SPARQL rule failed"):
        apply_shacl_rules(data_graph=_graph(_NO_BINDING_DATA), shacl_graph=shapes)


@pytest.mark.parametrize("form", ["SELECT * WHERE { ?s ?p ?o }", "ASK { ?s ?p ?o }"])
def test_global_sparql_rule_with_a_non_construct_query_raises_a_clear_error(form):
    shapes = _graph(P + f'<http://ex/R> a sh:SPARQLRule ; sh:construct "{form}" .')
    with pytest.raises(ShapeError, match="must be a CONSTRUCT query"):
        apply_shacl_rules(data_graph=_graph(_NO_BINDING_DATA), shacl_graph=shapes)


# --- validate() over composite inverse paths ---------------------------------------------------------------------------

_INVERSE_DATA = ":a :p :b . :b :q :c . :x :p :b ."
_INVERSE_PREFIX = "@prefix : <http://ex/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
_INVERSE_SHAPES = (
    ":S a sh:NodeShape ; sh:targetNode :c ; sh:property [ sh:path [ sh:inversePath ( :p :q ) ] ; sh:hasValue :a ] ."
)


def test_validate_follows_an_inverse_of_a_sequence_path():
    conforms = validate(
        data_graph=_graph(_INVERSE_PREFIX + _INVERSE_DATA), shacl_graph=_graph(_INVERSE_PREFIX + _INVERSE_SHAPES), meta_shacl=False
    ).conforms
    assert conforms


def test_validate_inverse_of_a_sequence_still_reports_a_missing_value():
    shapes = _INVERSE_SHAPES.replace("sh:hasValue :a", "sh:hasValue :nobody")
    assert not validate(data_graph=_graph(_INVERSE_PREFIX + _INVERSE_DATA), shacl_graph=_graph(_INVERSE_PREFIX + shapes), meta_shacl=False).conforms


# --- sh:pattern: XPath regular expressions ------------------------------------------------------------------------------

_PATTERN_SHAPES = P + 'ex:S a sh:NodeShape ; sh:targetNode ex:n ; sh:property [sh:path ex:p ; sh:pattern "{pattern}"] .'


def _pattern_conforms(pattern: str, value: str) -> bool:
    escaped = pattern.replace("\\", "\\\\")
    return validate(data_graph=_graph(P + f'ex:n ex:p "{value}" .'), shacl_graph=_graph(_PATTERN_SHAPES.format(pattern=escaped))).conforms


@pytest.mark.parametrize(
    ("pattern", "value", "expected"),
    [
        (r"^\p{L}+$", "é", True),
        (r"^\p{Lu}$", "é", False),
        (r"^\P{L}$", "1", True),
        (r"^[\p{L}\d]+$", "é1", True),
        (r"^\p{IsBasicLatin}+$", "abc", True),
        (r"^\p{IsBasicLatin}+$", "é", False),
        (r"^\i\c*$", "a-b", True),
        (r"^\i\c*$", "1a", False),
        (r"^[a-z-[aeiou]]+$", "bcd", True),
        (r"^[a-z-[aeiou]]+$", "bad", False),
    ],
)
def test_sh_pattern_accepts_xpath_only_syntax(pattern, value, expected):
    assert _pattern_conforms(pattern, value) is expected


@pytest.mark.parametrize("pattern", [r"^\p{Foo}$", r"^\p{IsFoo}$", "("])
def test_sh_pattern_that_cannot_be_translated_raises_a_clear_error(pattern):
    with pytest.raises(ShapeError, match="invalid sh:pattern"):
        _pattern_conforms(pattern, "a")


def test_translation_leaves_patterns_without_xpath_syntax_untouched():
    for pattern in [r"^[a-z]+\d*", r"\\p", "a|b", r"[\[\]]"]:
        assert not needs_translation(pattern)
        assert xpath_regex_to_python(pattern) == pattern


def test_sh_sparql_on_a_triple_term_value_does_not_see_the_support_triples():
    # Pinned: the unverified #94 item did not reproduce on main; this keeps it so.
    shapes = _graph(
        P
        + 'ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property [ sh:path ex:p ; sh:node ex:T ] . '
        + 'ex:T a sh:NodeShape ; sh:sparql [ sh:message "has properties" ; sh:select "SELECT $this WHERE { $this ?p ?o }" ] .'
    )
    data = _graph(P + "ex:a ex:p <<( ex:x ex:y ex:z )>> .")
    assert validate(data_graph=data, shacl_graph=shapes).conforms


# --- reifier results -----------------------------------------------------------------------------------------------------


def test_reifier_shape_violation_reports_the_reifier_shape_component():
    shapes = _graph(
        P
        + "ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property [ sh:path ex:p ; sh:reificationRequired true ] ."
    )
    result = validate(data_graph=_graph(P + "ex:a ex:p ex:o ."), shacl_graph=shapes)
    assert not result.conforms
    # SHACL 1.2 Core leaves sh:resultMessage to the processor; the component IRI is what the draft fixes.
    components = set(result.report_graph.objects(None, SH.sourceConstraintComponent))
    assert {c for c in components} == {NamedNode(str(SH) + "ReifierShapeConstraintComponent")}
