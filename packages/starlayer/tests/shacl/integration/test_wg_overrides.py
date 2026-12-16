"""The meta-shapes graph is the W3C Working Group's SHACL-for-SHACL plus additions (scripts/build_meta_shapes.py).

These tests keep the additions honest as the Working Group's file evolves. Each addition exists because the pinned file
rejects a shapes graph SHACL 1.2 allows, so each test shows that the pinned file *still* rejects it. When a test here
fails after the pinned copy is updated, upstream has fixed the problem: drop the matching addition from
build_meta_shapes.py and rebuild. Run ``python scripts/check_wg_shacl_shacl.py`` to see whether upstream has moved."""

import re

import pytest
from build_meta_shapes import (
    RELAXED_PATHS,
    WG_VENDORED_FROM_PATH,
    build_meta_shapes_graph,
    load_wg_shapes,
    wg_file_sha256,
)
from starlayer.graph import StarLayerGraph as Graph
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.shacl import validate
from tests.support.terms import NamedNode

SH = "http://www.w3.org/ns/shacl#"
_PREFIXES = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
    "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> . @prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> . "
)

# Valid SHACL 1.2 shapes graphs, one per predicate whose Working Group rule is still too strict ...
STILL_TOO_STRICT = {
    "nodeKind": "ex:S a sh:NodeShape ; sh:nodeKind ( sh:IRI sh:Literal ) .",
    "disjoint": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:disjoint ( ex:a ex:b ) ] .",
    "equals": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:equals ( ex:a ex:b ) ] .",
    "lessThan": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:lessThan ( ex:a ex:b ) ] .",
    "lessThanOrEquals": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:lessThanOrEquals ( ex:a ex:b ) ] .",
    "targetNode": "ex:S a sh:NodeShape ; sh:targetNode [ shnex:instancesOf ex:T ] .",
    # Dynamic SHACL (Node Expressions 8): a scalar parameter computed by a node expression
    "minCount": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:minCount [ shnex:pathValues ( ex:a ex:b ) ] ] .",
    "maxCount": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:maxCount [ shnex:pathValues ( ex:a ex:b ) ] ] .",
    "minLength": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:minLength [ shnex:pathValues ( ex:a ex:b ) ] ] .",
    "maxLength": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:maxLength [ shnex:pathValues ( ex:a ex:b ) ] ] .",
    "minExclusive": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:minExclusive [ shnex:pathValues ( ex:a ex:b ) ] ] .",
    "minInclusive": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:minInclusive [ shnex:pathValues ( ex:a ex:b ) ] ] .",
    "maxExclusive": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:maxExclusive [ shnex:pathValues ( ex:a ex:b ) ] ] .",
    "maxInclusive": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:maxInclusive [ shnex:pathValues ( ex:a ex:b ) ] ] .",
    "pattern": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:pattern [ shnex:pathValues ( ex:a ex:b ) ] ] .",
    "class": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:class [ shnex:pathValues ( ex:a ex:b ) ] ] .",
    "datatype": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:datatype [ shnex:pathValues ( ex:a ex:b ) ] ] .",
    "languageIn": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:languageIn [ shnex:pathValues ( ex:a ex:b ) ] ] .",
    "flags": "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:pattern \"a\" ; sh:flags [ shnex:pathValues ( ex:a ex:b ) ] ] .",
    # SHACL 1.2 Core: sh:deactivated is a node expression (GitHub issue #197)
    "deactivated": "ex:S a sh:NodeShape ; sh:deactivated [ shnex:pathValues ex:archived ] .",
}
# ... and ones the Working Group has already fixed, which its file must keep accepting.
FIXED_UPSTREAM = {
    "class": "ex:S a sh:NodeShape ; sh:class ( ex:A ex:B ) .",
    "datatype": "ex:S a sh:NodeShape ; sh:datatype ( xsd:string xsd:integer ) .",
    "closed ByTypes": "ex:S a sh:NodeShape ; sh:closed sh:ByTypes .",
}


def _conforms(shapes_ttl: str, meta: Graph) -> bool:
    shapes = Graph()
    shapes.parse(data=_PREFIXES + shapes_ttl, format="turtle")
    return validate(shapes, meta, entailment=StarEntailment(ignore_imports=True)).conforms


@pytest.fixture(scope="module")
def wg_alone() -> Graph:
    return load_wg_shapes()


@pytest.fixture(scope="module")
def assembled() -> Graph:
    return build_meta_shapes_graph()


def test_the_pinned_file_matches_its_provenance_record() -> None:
    recorded = re.search(r"SHA-256 of the file: `([0-9a-f]{64})`", open(WG_VENDORED_FROM_PATH).read())
    assert recorded, "VENDORED_FROM.md must record the file's SHA-256"
    assert wg_file_sha256() == recorded.group(1), (
        "the pinned Working Group file changed but VENDORED_FROM.md was not updated (or the reverse)"
    )


def test_the_overrides_cover_every_relaxed_path() -> None:
    assert {p.value.removeprefix(str(SH)) for p in RELAXED_PATHS} == set(STILL_TOO_STRICT)


@pytest.mark.parametrize("name", sorted(STILL_TOO_STRICT))
def test_the_working_group_file_still_rejects_it_and_the_assembled_graph_accepts_it(name, wg_alone, assembled) -> None:
    ttl = STILL_TOO_STRICT[name]
    assert not _conforms(ttl, wg_alone), (
        f"the pinned Working Group file now accepts a list-valued/path-valued sh:{name}: upstream fixed it, so "
        f"remove sh:{name} from RELAXED_PATHS in scripts/build_meta_shapes.py and rebuild"
    )
    assert _conforms(ttl, assembled)


def test_sh_in_may_be_a_node_expression_but_a_plain_value_is_still_refused(wg_alone, assembled) -> None:
    """Node Expressions 8 (Dynamic SHACL): the Working Group's minimum list length for sh:in has nothing to measure on an expression."""
    expression = "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:in [ shnex:pathValues ex:q ] ] ."
    assert not _conforms(expression, wg_alone)
    assert _conforms(expression, assembled)
    assert _conforms("ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:in ( ex:a ex:b ) ] .", assembled)
    assert not _conforms("ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:in ex:a ] .", assembled)
    assert not _conforms("ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:in [ ex:nothing 1 ] ] .", assembled)


@pytest.mark.parametrize("parameter", ["minCount", "maxCount", "minLength", "maxLength", "minInclusive", "pattern", "languageIn", "class", "datatype", "nodeKind"])
def test_a_scalar_parameter_may_be_a_node_expression_but_a_plain_wrong_value_is_still_refused(parameter, assembled) -> None:
    """Dynamic SHACL keeps the written value's rules: the wrong kind of plain value, two values and a blank node that is no expression are refused."""
    refused = {
        "minCount": ['"x"', "-1", "1, 2", "[ ex:nothing 1 ]"],
        "maxCount": ['"x"', "-1", "1, 2", "[ ex:nothing 1 ]"],
        "minLength": ["ex:a", "-1", "1, 2", "[ ex:nothing 1 ]"],
        "maxLength": ["ex:a", "-1", "1, 2", "[ ex:nothing 1 ]"],
        "minInclusive": ["ex:a", "1, 2", "[ ex:nothing 1 ]"],
        "pattern": ["1", "\"a\", \"b\"", "[ ex:nothing 1 ]"],
        "class": ['"x"', "[ ex:nothing 1 ]", "( 1 )"],
        "datatype": ['"x"', "[ ex:nothing 1 ]", "ex:a, ex:b"],
        "nodeKind": ["ex:Thing", "[ ex:nothing 1 ]", "( ex:Thing )"],
        "languageIn": ["\"en\"", "()", "( 1 )", "[ ex:nothing 1 ]", "( \"en\" ), ( \"fr\" )"],
    }[parameter]
    for value in refused:
        assert not _conforms(f"ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:{parameter} {value} ] .", assembled), value


@pytest.mark.parametrize("name", sorted(FIXED_UPSTREAM))
def test_what_the_working_group_has_fixed_it_still_accepts(name, wg_alone, assembled) -> None:
    assert _conforms(FIXED_UPSTREAM[name], wg_alone), f"the Working Group file stopped accepting {name}"
    assert _conforms(FIXED_UPSTREAM[name], assembled)


def test_the_working_group_file_accepts_sh_expression_on_a_node_shape_so_nothing_overrides_it(wg_alone, assembled) -> None:
    """Node Expressions 7.1: expression constraints "can be used in any shape". A shape with sh:expression and no
    sh:path is a node shape (Core), and the Working Group's file already accepts it, so there is no override for it
    (there was one until 2026-10-26 that forbade sh:expression on a node shape; it is gone). If a later copy of the
    file rejects it, an override is needed again."""
    node_shape_with_expression = "ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:expression false ."
    assert _conforms(node_shape_with_expression, wg_alone), "the Working Group file now rejects sh:expression on a node shape"
    assert _conforms(node_shape_with_expression, assembled)


def test_every_predicate_the_working_group_file_constrains_is_constrained_by_the_assembled_graph(wg_alone, assembled) -> None:
    def constrained(graph: Graph) -> set[NamedNode]:
        out = {p for ps in graph.subjects(NamedNode(SH + "path"), None) for p in graph.objects(ps, NamedNode(SH + "path"))}
        out |= set(graph.objects(None, NamedNode(SH + "targetSubjectsOf")))
        return {p for p in out if isinstance(p, NamedNode) and str(p).startswith(SH)}

    assert constrained(wg_alone) <= constrained(assembled)


def test_the_assembled_graph_still_rejects_what_it_should(assembled) -> None:
    assert not _conforms("ex:S a sh:NodeShape ; sh:property [ sh:minCount 1 ] .", assembled)  # a sh:property value needs sh:path
    assert not _conforms('ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:minCount "x" ] .', assembled)


def test_meta_validate_works_as_the_first_call_in_a_fresh_process() -> None:
    """The Working Group's meta-shapes use sh:memberShape, which pySHACL only knows once starlayer has registered its
    native components. validate() does that on its first call, but meta_validate() can be called first: it must
    register them itself, or the shipped shacl_shacl graph rejects *itself* (found 2026-10-21)."""
    import subprocess
    import sys

    code = (
        "import warnings; warnings.simplefilter('ignore')\n"
        "from starlayer import starontology\n"
        "from starlayer.shacl.meta_shapes import meta_validate\n"
        "print(meta_validate(starontology.get_ontology_graph('shacl_shacl')).conforms)\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
    assert result.stdout.strip().splitlines()[-1:] == ["True"], result.stdout + result.stderr


@pytest.mark.parametrize("name", ["memberShape", "singleLine", "minListLength", "maxListLength", "uniqueMembers"])
def test_the_working_group_still_has_the_rules_our_asset_does_not_repeat(name, wg_alone) -> None:
    """These rules were removed from shacl12-validation-shapes.ttl because the Working Group's file has the same rule
    (2026-10-21). If a later copy of that file drops one, put it back in the asset."""
    sh_path = NamedNode(SH + "path")
    assert any(wg_alone.subjects(sh_path, NamedNode(SH + name))), f"the Working Group file has no rule for sh:{name}"
