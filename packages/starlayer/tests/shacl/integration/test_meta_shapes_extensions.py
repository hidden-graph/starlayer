"""Regression suite for starShacl's own meta-shacl preflight
(``starlayer.shacl/meta_shapes.py``), which replaces reliance on pySHACL's own
``meta_shacl`` kwarg (confirmed to have no extension point - it always
validates against its own hardcoded, process-cached ``shacl-shacl.pickle``).

Two confirmed problems motivated this: 11 brand-new SHACL 1.2 predicates
were silently under-validated (no rule at all), and 8 shadowed predicates
whose value space SHACL 1.2 widened (list-valued sh:class/sh:datatype/
sh:nodeKind, path-valued sh:equals/sh:disjoint/sh:lessThan/
sh:lessThanOrEquals, sh:closed sh:ByTypes) were *actively rejected* by
pySHACL's still-SHACL-1.0/1.1-era bundled meta-shapes, under starShacl's
own default ``meta_shacl=True``.
"""

import pytest

# The meta-shapes build is a build-time tool, not part of the library: it lives
# in scripts/, which pytest puts on sys.path (pyproject.toml's `pythonpath`).
from build_meta_shapes import (
    RELAXED_PATHS,
    VALIDATION_SHAPES_PATH,
    build_meta_shapes_graph,
    load_wg_shapes,
)
from starlayer.errors import reraise_unless
from starlayer.graph import StarGraph as Graph
from starlayer.shacl import ShapeError, StarShacl
from starlayer.shacl.meta_shapes import (
    load_meta_shapes_graph,
    meta_validate,
    sparql_query_problems,
)
from tests.support.terms import NamedNode, Namespace, lit

EX = Namespace("http://example.org/")
SH = Namespace("http://www.w3.org/ns/shacl#")
SHSH_SHAPE_SHAPE = NamedNode("http://www.w3.org/ns/shacl-shacl#ShapeShape")


def _validate(data_ttl: str, shapes_ttl: str, **kwargs):
    data = Graph()
    data.parse(data=data_ttl, format="turtle")
    shapes = Graph()
    shapes.parse(data=shapes_ttl, format="turtle")
    # meta_shacl is off by default (a development-time check); these tests are about it
    kwargs.setdefault("meta_shacl", True)
    # a bad shapes graph is refused when the processor is built, so the options the meta check reads are bound there too
    follow_imports = kwargs.pop("follow_imports", True)
    processor = StarShacl(source=shapes, follow_imports=follow_imports, **kwargs)  # every option is the processor's
    return processor.validate(data_graph=data)


_TRIVIAL_DATA = "@prefix ex: <http://example.org/> . ex:r1 a ex:Record ."

# A custom list-parameter function called from a rule's node expression, in SHACL 1.2 forms.
_FUNCTION_CALL_SHAPES = """
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> .
@prefix ex: <http://example.org/> .

ex:identity a sh:ListParameterExpressionFunction ;
  sh:bodyExpression [ shnex:arg 0 ] ;
  sh:parameter [ a sh:Parameter ; sh:path shnex:arg0 ; sh:name "value" ] .

ex:FunctionExprShape a sh:NodeShape ;
  sh:targetNode ex:alice ;
  sh:rule [
    a sh:TripleRule ;
    sh:subject [ shnex:var "focusNode" ] ;
    sh:predicate ex:derivedFn ;
    sh:object [ ex:identity ( [ shnex:pathValues ex:says ] ) ] ;
  ] .
"""


# ---------------------------------------------------------------------------
# The 8 previously-actively-rejected shadowed-predicate forms - the
# regression-fix core of this suite. Each must now pass meta_shacl=True
# (the default) without raising, since starShacl's own components fully
# support these SHACL 1.2 forms.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "label,shapes_ttl",
    [
        (
            "list-valued sh:class",
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:class ( ex:A ex:B ) .
            """,
        ),
        (
            "list-valued sh:datatype",
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
              sh:property [ sh:path ex:p ; sh:datatype ( xsd:string xsd:integer ) ] .
            """,
        ),
        (
            "list-valued sh:nodeKind",
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
              sh:property [ sh:path ex:p ; sh:nodeKind ( sh:IRI sh:Literal ) ] .
            """,
        ),
        (
            "path-valued sh:equals",
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
              sh:property [ sh:path ex:p ; sh:equals ( ex:q ex:r ) ] .
            """,
        ),
        (
            "path-valued sh:disjoint",
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
              sh:property [ sh:path ex:p ; sh:disjoint ( ex:q ex:r ) ] .
            """,
        ),
        (
            "path-valued sh:lessThan",
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
              sh:property [ sh:path ex:p ; sh:lessThan ( ex:q ex:r ) ] .
            """,
        ),
        (
            "path-valued sh:lessThanOrEquals",
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
              sh:property [ sh:path ex:p ; sh:lessThanOrEquals ( ex:q ex:r ) ] .
            """,
        ),
        (
            "sh:closed sh:ByTypes",
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:closed sh:ByTypes .
            """,
        ),
    ],
)
def test_widened_shadowed_predicate_passes_default_meta_shacl(label, shapes_ttl) -> None:
    # The point here is that meta-shacl (the shapes-graph well-formedness
    # preflight) doesn't reject this SHACL 1.2 form - not that the trivial
    # data used happens to satisfy the resulting constraint too (real data
    # conformance for these predicates is already covered by
    # tests/integration/test_native_component_composition.py). A raised
    # exception before this line would mean meta-shacl rejected the shape;
    # reaching this line at all is the thing under test.
    _validate(_TRIVIAL_DATA, shapes_ttl)


# ---------------------------------------------------------------------------
# New SHACL 1.2 predicates: malformed usage is now caught (closing the
# silent-pass-through gap); well-formed usage still passes.
# ---------------------------------------------------------------------------


def test_malformed_unique_values_for_now_caught() -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:uniqueValuesFor "not a property" .
            """,
        )
    assert "metashacl" in str(exc_info.value).lower()


def test_malformed_min_list_length_now_caught_cleanly_not_a_raw_crash() -> None:
    """Previously this crashed with a raw, unhandled ``ValueError`` from
    the component's own __init__ (int("not-a-number")) since nothing
    caught it earlier - now the meta-shacl preflight rejects it first,
    with a clean SHACL-style report, before that component ever runs.
    """
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:minListLength "not-a-number" .
            """,
        )
    message = str(exc_info.value)
    assert "metashacl" in message.lower()
    assert "ValueError" not in message


def test_malformed_some_value_now_caught() -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
              sh:property [ sh:path ex:p ; sh:someValue "not a shape" ] .
            """,
        )
    assert "metashacl" in str(exc_info.value).lower()


# ---------------------------------------------------------------------------
# The remaining 8 of the 11 new SHACL 1.2 predicates: previously had
# well-formed-usage coverage (below) but no malformed-usage regression test,
# despite the changelog's "malformed uses of the 11 new predicates now
# caught cleanly" claim - found via a test-coverage audit that specifically
# looked for this pattern (well-formed-only coverage masquerading as full
# coverage of a "done" row). Mirrors the three malformed-usage tests above.
# ---------------------------------------------------------------------------


def test_malformed_single_line_now_caught() -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
              sh:property [ sh:path ex:p ; sh:singleLine "not a boolean" ] .
            """,
        )
    assert "metashacl" in str(exc_info.value).lower()


def test_malformed_subset_of_now_caught() -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
              sh:property [ sh:path ex:p ; sh:subsetOf "not an IRI" ] .
            """,
        )
    assert "metashacl" in str(exc_info.value).lower()


def test_malformed_root_class_now_caught() -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
              sh:property [ sh:path ex:p ; sh:rootClass "not an IRI or a list" ] .
            """,
        )
    assert "metashacl" in str(exc_info.value).lower()


def test_malformed_member_shape_now_caught() -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
              sh:property [ sh:path ex:p ; sh:memberShape "not a shape" ] .
            """,
        )
    assert "metashacl" in str(exc_info.value).lower()


def test_member_shape_value_must_be_a_node_shape_not_a_property_shape() -> None:
    """Found 2026-08-01 by diffing against the official SHACL 1.2 WG draft
    meta-shapes (tests/vendor/shacl12-vocabularies/shacl-shacl.ttl) - it
    requires sh:memberShape's value conform to shsh:NodeShapeShape
    specifically, not shsh:ShapeShape generically (which also accepts a
    property shape). A property shape has no natural "does this node
    conform" semantics without an implicit sh:path, unlike a node shape.
    """
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:BadPropShapeMember a sh:PropertyShape ; sh:path ex:p .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
              sh:property [ sh:path ex:tags ; sh:memberShape ex:BadPropShapeMember ] .
            """,
        )
    assert "metashacl" in str(exc_info.value).lower()


def test_member_shape_value_as_a_node_shape_still_passes() -> None:
    # As with test_well_formed_new_predicate_usage_still_passes: the point
    # is that meta-shacl doesn't reject this well-formed shape - a raised
    # exception would mean meta-shacl rejected it.
    _validate(
        _TRIVIAL_DATA,
        """
        @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
        ex:GoodNodeShapeMember a sh:NodeShape .
        ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
          sh:property [ sh:path ex:tags ; sh:memberShape ex:GoodNodeShapeMember ] .
        """,
    )


def test_malformed_max_list_length_now_caught_cleanly_not_a_raw_crash() -> None:
    """Mirrors ``test_malformed_min_list_length_now_caught_cleanly_not_a_raw_crash``:
    ``MaxListLengthConstraintComponent.__init__`` does the same unguarded
    ``int(...)`` coercion as ``MinListLengthConstraintComponent`` - without
    the meta-shacl preflight, a non-numeric value would raise a raw
    ``ValueError`` from inside the component instead of a clean SHACL-style
    meta-shacl report.
    """
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:maxListLength "not-a-number" .
            """,
        )
    message = str(exc_info.value)
    assert "metashacl" in message.lower()
    assert "ValueError" not in message


def test_malformed_unique_members_now_caught() -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:uniqueMembers "not a boolean" .
            """,
        )
    assert "metashacl" in str(exc_info.value).lower()


def test_malformed_reifier_shape_now_caught() -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
              sh:property [ sh:path ex:p ; sh:reifierShape "not a shape" ] .
            """,
        )
    assert "metashacl" in str(exc_info.value).lower()


def test_malformed_reification_required_now_caught() -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:reificationRequired "not a boolean" .
            """,
        )
    assert "metashacl" in str(exc_info.value).lower()


# --- Gaps found and closed 2026-08-01 by diffing against the official
# SHACL 1.2 WG draft meta-shapes (tests/vendor/shacl12-vocabularies/
# shacl-shacl.ttl) - none of these are among the 11 new predicates the
# tests above cover; found only by comparison, not from this project's
# own spec reading. See docs/shacl12-gap-matrix.md's "Official SHACL 1.2
# meta-shapes (shsh:) comparison" section.


def test_data_graph_owl_imports_without_ontology_type_is_an_info_note_that_does_not_block() -> None:
    """Mirrors the official draft's own shsh:DataGraphImportsShape (Info severity): a note, in the meta check's report, that does not
    make the shapes graph invalid (decision 2026-11-28).

    follow_imports=False: the owl:imports here is incidental probe data, not a genuine cross-module dependency."""
    shapes = Graph()
    shapes.parse(
        data="""
        @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        ex:MyDataGraph a sh:DataGraph ; owl:imports ex:Other .
        """,
        format="turtle",
    )
    outcome = meta_validate(shacl_graph=shapes)
    assert outcome.conforms is True
    assert "Info" in outcome.report_text
    _validate(_TRIVIAL_DATA, "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix owl: <http://www.w3.org/2002/07/owl#> . ex:MyDataGraph a sh:DataGraph ; owl:imports ex:Other .", follow_imports=False)


def test_data_graph_with_owl_ontology_type_passes() -> None:
    _validate(
        _TRIVIAL_DATA,
        """
        @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        ex:MyDataGraph a sh:DataGraph, owl:Ontology ; owl:imports ex:Other .
        """,
        follow_imports=False,
    )


def test_empty_sh_in_list_now_caught() -> None:
    """Mirrors the official draft's own shsh:inSubjectsShape (Warning
    severity - an unsatisfiable sh:in ()) can never match any value."""
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
              sh:property [ sh:path ex:p ; sh:in () ] .
            """,
        )
    assert "metashacl" in str(exc_info.value).lower()


def test_empty_sh_xone_list_now_caught() -> None:
    """Unlike sh:in above, this is Violation severity, not Warning like the
    official draft's own shsh:xoneSubjectsShape - pySHACL's own shape
    loader unconditionally rejects an empty sh:and/sh:or/sh:xone list with
    a raw ShapeLoadError the moment real validation runs, regardless of
    allow_warnings, so a Warning severity here would advertise a working
    opt-out that doesn't actually exist. See test_allow_warnings_below for
    the confirmation that allow_warnings genuinely works for sh:in but not
    sh:xone."""
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:xone () .
            """,
        )
    assert "metashacl" in str(exc_info.value).lower()


def test_empty_sh_xone_list_still_rejected_by_meta_shacl_even_with_allow_warnings() -> None:
    """Confirms the severity choice above is honest, and specifically that
    it's OUR meta-shacl preflight (not pySHACL's own independent
    ShapeLoadError, which fires regardless of severity and would make this
    test pass for the wrong reason) that's still rejecting it:
    allow_warnings=True does NOT let an empty sh:xone list through - it's
    Violation severity (never suppressible) here, not Warning like sh:in
    (see test_allow_warnings_on_validate_relaxes_warning_severity_meta_shacl_check,
    where allow_warnings genuinely does let sh:in () through). Asserting
    "metashacl" in the message - not just any Exception - is essential:
    without the severity fix, this same call still raises (pySHACL's own
    loader crashes independently), but with a plain ShapeLoadError that
    never mentions "metashacl" at all - confirmed by temporarily reverting
    the severity to sh:Warning and re-running this exact assertion, which
    then fails as expected.
    """
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:xone () .
            """,
            allow_warnings=True,
        )
    assert "metashacl" in str(exc_info.value).lower()


def test_non_empty_sh_in_and_xone_still_pass() -> None:
    _validate(
        _TRIVIAL_DATA,
        """
        @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
        ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
          sh:property [ sh:path ex:p ; sh:in ( "a" "b" ) ] ;
          sh:xone ( [ sh:property [ sh:path ex:p ] ] [ sh:property [ sh:path ex:q ] ] ) .
        """,
    )


def test_empty_sh_ignored_properties_now_caught() -> None:
    """Mirrors the official draft's own minListLength addition to
    sh:ignoredProperties - unlike sh:in/sh:xone above, this one has no
    severity override in the official draft either, so it's a hard
    sh:Violation like the malformed-predicate tests above, not a Warning."""
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:closed true ;
              sh:ignoredProperties () .
            """,
        )
    assert "metashacl" in str(exc_info.value).lower()


def test_empty_sh_language_in_now_caught() -> None:
    """Mirrors the official draft's own minListLength addition to
    sh:languageIn."""
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
              sh:property [ sh:path ex:p ; sh:languageIn () ] .
            """,
        )
    assert "metashacl" in str(exc_info.value).lower()


def test_non_empty_sh_ignored_properties_and_language_in_still_pass() -> None:
    _validate(
        _TRIVIAL_DATA,
        """
        @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
        ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:closed true ;
          sh:ignoredProperties ( rdf:type ) ;
          sh:property [ sh:path ex:p ; sh:languageIn ( "en" ) ] .
        """,
    )


@pytest.mark.parametrize(
    "label,shapes_ttl",
    [
        (
            "sh:uniqueValuesFor (IRI)",
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:uniqueValuesFor ex:id .
            """,
        ),
        (
            "sh:someValue (real shape)",
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:Inner a sh:NodeShape ; sh:property [ sh:path ex:q ; sh:minCount 1 ] .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:property [ sh:path ex:p ; sh:someValue ex:Inner ] .
            """,
        ),
        (
            "sh:minListLength (integer)",
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:property [ sh:path ex:p ; sh:minListLength 2 ] .
            """,
        ),
        (
            "sh:reifierShape (real shape)",
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:Inner a sh:NodeShape ; sh:property [ sh:path ex:q ; sh:minCount 1 ] .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:property [ sh:path ex:p ; sh:reifierShape ex:Inner ] .
            """,
        ),
    ],
)
def test_well_formed_new_predicate_usage_still_passes(label, shapes_ttl) -> None:
    # As above: the point is that meta-shacl doesn't reject a well-formed
    # shapes graph using these predicates, not that the trivial data
    # (which has no ex:p at all) happens to satisfy the resulting
    # constraint - a raised exception would mean meta-shacl rejected it.
    _validate(_TRIVIAL_DATA, shapes_ttl)


# ---------------------------------------------------------------------------
# Regression control: a genuinely malformed SHACL 1.0/1.1 shape must still
# be caught (no regression on pySHACL's own base coverage) - complements
# tests/integration/test_meta_shacl_integration.py's own coverage of this.
# ---------------------------------------------------------------------------


def test_genuinely_malformed_shacl_11_shape_still_caught() -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:property [ sh:minCount 1 ] .
            """,
        )
    assert "metashacl" in str(exc_info.value).lower()


def test_meta_shacl_false_still_skips_preflight_entirely() -> None:
    """With meta_shacl=False the preflight does not run (no meta error); the engine's own plan step still rejects the shape."""
    with pytest.raises(ShapeError) as exc_info:
        _validate(
            _TRIVIAL_DATA,
            """
            @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:uniqueValuesFor "not a property" .
            """,
            meta_shacl=False,
        )
    assert exc_info.value.kind == "compile"


# ---------------------------------------------------------------------------
# meta_shapes_extra extensibility hook - the "let other users/editors add
# their own rules" requirement, exercised end-to-end through the public
# StarShacl.validate() API, not just at the graph-assembly level.
# ---------------------------------------------------------------------------


def test_meta_shapes_extra_hook_enforced_end_to_end() -> None:
    custom_rule = Graph()
    custom_rule.parse(
        data="""
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        [] a sh:NodeShape ;
          sh:targetClass sh:NodeShape ;
          sh:property [ sh:path rdfs:label ; sh:minCount 1 ] .
        """,
        format="turtle",
    )
    shapes_ttl = """
        @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
        ex:S a sh:NodeShape ; sh:targetClass ex:Record .
    """

    # Without the custom rule, this shape is perfectly well-formed.
    assert _validate(_TRIVIAL_DATA, shapes_ttl).conforms is True

    # With the custom rule (every NodeShape must carry rdfs:label), the
    # same shape is now caught as ill-formed by meta-shacl.
    with pytest.raises(Exception) as exc_info:
        _validate(_TRIVIAL_DATA, shapes_ttl, meta_shapes_extra=[custom_rule])
    assert "metashacl" in str(exc_info.value).lower()


# ---------------------------------------------------------------------------
# build_meta_shapes_graph() / meta_validate() unit-level checks
# ---------------------------------------------------------------------------


def test_the_working_group_file_is_only_added_to_never_edited() -> None:
    """Nothing in the pinned Working Group file is deleted or changed by the build except the property shapes of a term the Profiling draft no longer
    defines (``DROPPED_SH_TERMS``): every other triple is in the assembled graph, and the relaxed rules are switched off with sh:deactivated, not removed."""
    from build_meta_shapes import DROPPED_SH_TERMS

    wg = load_wg_shapes()
    assembled = build_meta_shapes_graph(wg_graph=wg)
    dropped = {s for s, p, o in wg if p == SH.path and getattr(o, "value", None) in DROPPED_SH_TERMS}
    missing = {t for t in set(wg) - set(assembled) if t[0] not in dropped and t[2] not in dropped}
    assert not missing, f"{len(missing)} Working Group triples are missing from the assembled graph, e.g. {sorted(missing)[:3]}"
    for path in RELAXED_PATHS:
        rules = [
            bn
            for bn in assembled.objects(SHSH_SHAPE_SHAPE, SH.property)
            if (bn, SH.path, path) in assembled
        ]
        assert rules, f"the Working Group no longer has a rule for {path}; drop it from RELAXED_PATHS"
        assert all((bn, SH.deactivated, lit(True)) in assembled for bn in rules)


@pytest.mark.deferred
def test_stored_meta_shapes_file_matches_a_fresh_build() -> None:
    """meta_validate() reads the stored shacl12-shacl.ttl, so it must equal
    what build_meta_shapes_graph() produces. On failure, run
    scripts/build_starontology.py (an asset file or the pinned Working Group
    file was edited)."""
    from starlayer.graph import isomorphic

    assert isomorphic(load_meta_shapes_graph(), build_meta_shapes_graph()), (
        "starontology's shacl12-shacl.ttl is out of date - run scripts/build_starontology.py"
    )


def test_meta_validate_reads_the_stored_file_and_the_library_has_no_build_code() -> None:
    """The build lives in scripts/; the library only reads the stored file."""
    import starlayer.shacl.meta_shapes as ms

    assert not hasattr(ms, "build_meta_shapes_graph")
    assert not hasattr(ms, "load_wg_shapes")
    shapes = Graph()
    shapes.parse(data="@prefix sh: <http://www.w3.org/ns/shacl#> . <urn:s> a sh:NodeShape .", format="turtle")
    outcome = ms.meta_validate(shacl_graph=shapes)
    conforms = outcome.conforms
    assert conforms



def test_load_meta_shapes_graph_returns_independent_copies() -> None:
    first = load_meta_shapes_graph()
    n = len(first)
    first.add((EX.a, EX.b, EX.c))
    assert len(load_meta_shapes_graph()) == n


def test_meta_validate_raises_meta_shacl_error_with_expected_message() -> None:
    shapes = Graph()
    shapes.parse(
        data="""
        @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
        ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:property [ sh:minCount 1 ] .
        """,
        format="turtle",
    )
    with pytest.raises(ShapeError, check=lambda e: e.kind == "meta") as exc_info:
        meta_validate(shacl_graph=shapes)
    assert "does not validate against the SHACL shapes for shapes (MetaSHACL)" in str(exc_info.value)
    assert exc_info.value.problems == ("the property shape of ex:S: violates sh:xone", "the property shape of ex:S, sh:path: Needs at least 1 value, found 0")


# ---------------------------------------------------------------------------
# Well-formedness rules for SHACL 1.2 Rules / SPARQL Extensions predicates
# (sh:sparql, sh:rule, sh:condition, sh:ConstraintComponent) - previously
# had zero meta-shacl coverage at all, so a malformed use crashed with a
# raw exception (e.g. ConstraintLoadError/RuleLoadError) instead of a clean
# meta-shacl report. meta_validate() raises ShapeError of kind meta.
# ShapeError of kind meta on rejection (see the test above), not a returned
# conforms=False - every "malformed" case below asserts that raise.
# ---------------------------------------------------------------------------

_RULES_PREFIX_SHNEX = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> . "
_RULES_PREFIX = _RULES_PREFIX_SHNEX  # (the shnex: prefix is there for [ shnex:var "focusNode" ], what sh:this was in SHACL-AF)


class TestSparqlWellFormedness:
    def test_valid_sh_sparql_passes(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:sparql [ sh:select "PREFIX ex: <http://example.org/> SELECT $this WHERE { FILTER NOT EXISTS { $this ex:email ?e } }" ] .
            """,
            format="turtle",
        )
        outcome = meta_validate(shacl_graph=shapes)
        conforms = outcome.conforms
        assert conforms is True

    def test_sh_sparql_missing_select_is_rejected(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:sparql [ sh:message "oops" ] .
            """,
            format="turtle",
        )
        with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
            meta_validate(shacl_graph=shapes)


class TestRuleWellFormedness:
    def test_valid_triple_rule_passes(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:rule [ a sh:TripleRule ; sh:subject [ shnex:var "focusNode" ] ; sh:predicate ex:p ; sh:object [ sh:path ex:q ] ] .
            """,
            format="turtle",
        )
        outcome = meta_validate(shacl_graph=shapes)
        conforms = outcome.conforms
        assert conforms is True

    def test_triple_rule_missing_object_is_accepted_it_is_the_focus_node(self) -> None:
        """SHACL 1.2 Inference Rules 11.2: an absent sh:subject, sh:predicate or sh:object is the focus node (GitHub issue #67)."""
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:rule [ a sh:TripleRule ; sh:subject [ shnex:var "focusNode" ] ; sh:predicate ex:p ] .
            """,
            format="turtle",
        )
        assert meta_validate(shacl_graph=shapes).conforms is True

    def test_triple_rule_with_two_objects_is_rejected(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:rule [ a sh:TripleRule ; sh:subject [ shnex:var "focusNode" ] ; sh:predicate ex:p ; sh:object [ shnex:var "focusNode" ], ex:o ] .
            """,
            format="turtle",
        )
        with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
            meta_validate(shacl_graph=shapes)

    def test_valid_sparql_rule_passes(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:rule [ a sh:SPARQLRule ; sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { $this ex:x ex:y } WHERE {}" ] .
            """,
            format="turtle",
        )
        outcome = meta_validate(shacl_graph=shapes)
        conforms = outcome.conforms
        assert conforms is True

    def test_sparql_rule_missing_construct_is_rejected(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:rule [ a sh:SPARQLRule ] .
            """,
            format="turtle",
        )
        with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
            meta_validate(shacl_graph=shapes)


def _triple_rule_shape(obj_expr: str, *, prefix: str = _RULES_PREFIX_SHNEX) -> str:
    return (
        prefix
        + f"""
        ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
          sh:rule [ a sh:TripleRule ; sh:subject [ shnex:var "focusNode" ] ; sh:predicate ex:p ; sh:object {obj_expr} ] .
        """
    )


class TestNodeExpressionWellFormedness:
    """stsh:NodeExpressionShape, wired into stsh:RuleShape's sh:subject/
    sh:predicate/sh:object checks - deliberately "shallow but broad": accepts
    any recognized top-level node-expression form (constant, a known sh:/
    shnex: defining predicate, or a structurally-shaped SHACL Function call)
    without recursing into the internal correctness of whichever form
    matched. See the rdfs:comment on stsh:NodeExpressionShape/
    stsh:NodeExpressionFunctionCallShape in shacl12-validation-shapes.ttl for
    the exact scope boundary, and docs/shacl12-gap-matrix.md.
    """

    @pytest.mark.parametrize(
        "label,obj_expr",
        [
            ("constant IRI", "ex:SomeConstant"),
            ("old sh:path form", "[ sh:path ex:q ]"),
            ("old sh:union form", "[ sh:union ( ex:a ex:b ) ]"),
            ("old sh:intersection form", "[ sh:intersection ( ex:a ex:b ) ]"),
            ("old sh:filterShape form", "[ sh:filterShape ex:SomeShape ; sh:nodes ( ex:a ) ]"),
            ("shnex:pathValues", "[ shnex:pathValues ex:q ]"),
            ("shnex:if", "[ shnex:if ( true ex:a ex:b ) ]"),
            ("shnex:concat", "[ shnex:concat ( ex:a ex:b ) ]"),
            ("shnex:count", "[ shnex:count ( ex:a ex:b ) ]"),
            ("shnex:instancesOf", "[ shnex:instancesOf ex:Class ]"),
            # The remaining 17 of shnex:'s 22 operators - previously untested
            # at the meta-shacl well-formedness level (only pathValues/if/
            # concat/count/instancesOf were, above). Confirmed live each
            # passes stsh:NodeExpressionShape before adding, per this
            # project's "verify coverage adversarially" testing discipline
            # (see this package's CLAUDE.md) - stsh:NodeExpressionShape is
            # documented "shallow but broad" (recognizes the defining
            # predicate only, doesn't recurse into an operator's own internal
            # argument-count/type correctness), so these are deliberately
            # unremarkable well-formed instances, not edge cases.
            ("shnex:filterShape", "[ shnex:filterShape ex:SomeShape ; shnex:nodes ( ex:a ) ]"),
            ("shnex:var", '[ shnex:var "focusNode" ]'),
            ("shnex:exists", "[ shnex:exists ex:a ]"),
            ("shnex:distinct", "[ shnex:distinct ( ex:a ex:b ) ]"),
            ("shnex:remove", "[ shnex:remove ex:a ; shnex:nodes ( ex:a ex:b ) ]"),
            ("shnex:intersection", "[ shnex:intersection ( ex:a ex:b ) ]"),
            ("shnex:orderBy", "[ shnex:orderBy ex:a ; shnex:nodes ( ex:a ex:b ) ]"),
            ("shnex:limit", "[ shnex:limit 2 ; shnex:nodes ( ex:a ex:b ) ]"),
            ("shnex:offset", "[ shnex:offset 1 ; shnex:nodes ( ex:a ex:b ) ]"),
            ("shnex:flatMap", "[ shnex:flatMap ex:a ; shnex:nodes ( ex:a ex:b ) ]"),
            ("shnex:findFirst", "[ shnex:findFirst ex:SomeShape ; shnex:nodes ( ex:a ) ]"),
            ("shnex:matchAll", "[ shnex:matchAll ex:SomeShape ; shnex:nodes ( ex:a ) ]"),
            ("shnex:min", "[ shnex:min ( ex:a ex:b ) ]"),
            ("shnex:max", "[ shnex:max ( ex:a ex:b ) ]"),
            ("shnex:sum", "[ shnex:sum ( ex:a ex:b ) ]"),
            ("shnex:nodesMatching", "[ shnex:nodesMatching ex:SomeShape ]"),
            ("shnex:conformsToShape", "[ shnex:conformsToShape ( ex:a ex:SomeShape ) ]"),
            ("SHACL Function call", "[ ex:identity ( [ sh:path ex:says ] ) ]"),
        ],
    )
    def test_recognized_node_expression_forms_pass(self, label, obj_expr) -> None:
        shapes = Graph()
        shapes.parse(data=_triple_rule_shape(obj_expr), format="turtle")
        outcome = meta_validate(shacl_graph=shapes)
        conforms = outcome.conforms
        assert conforms is True, label

    def test_compound_path_expression_passes(self) -> None:
        # A real (non-trivial) property path exercises shsh:PathNodeShape's
        # own recursive grammar underneath stsh:NodeExpressionShape, not just
        # a bare IRI - also a regression guard for the max_validation_depth
        # bump in meta_shapes.meta_validate (this nesting previously tripped
        # pySHACL's "Validation path too deep!" guard at its 15 default).
        shapes = Graph()
        shapes.parse(
            data=_triple_rule_shape(
                "[ sh:path ( ex:a [ sh:inversePath ex:b ] [ sh:zeroOrMorePath ex:c ] ) ]"
            ),
            format="turtle",
        )
        outcome = meta_validate(shacl_graph=shapes)
        conforms = outcome.conforms
        assert conforms is True

    @pytest.mark.parametrize(
        "label,obj_expr",
        [
            ("unknown predicate, no list object", "[ ex:bogusThing ex:x ]"),
            ("empty blank node", "[]"),
            ("typo'd shnex predicate", "[ shnex:pathValuess ex:q ]"),
            ("structurally invalid path", "[ sh:path [ sh:bogusPathKind ex:x ] ]"),
        ],
    )
    def test_malformed_node_expression_forms_are_rejected(self, label, obj_expr) -> None:
        shapes = Graph()
        shapes.parse(data=_triple_rule_shape(obj_expr), format="turtle")
        with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
            meta_validate(shacl_graph=shapes)

    def test_real_function_call_fixture_still_works_end_to_end(self) -> None:
        # Not just meta-validation - a function-call shape (modelled on
        # rdf12_node_expression_function.ttl, in SHACL 1.2 forms), run through the
        # full apply_rules() pipeline with meta_shacl=True, confirming the
        # new well-formedness rule doesn't reject real, working shapes.
        from starlayer.graph import StarGraph

        data = StarGraph()
        data.parse(data="@prefix ex: <http://example.org/> . ex:alice ex:says \"hello\" .", format="turtle")

        shapes = StarGraph()
        shapes.parse(data=_FUNCTION_CALL_SHAPES, format="turtle")

        processor = StarShacl(source=shapes)
        processor.meta_shacl = True
        result = processor.apply_shacl_rules(data_graph=data)
        processor.rules = True
        processor.meta_shacl = True
        assert processor.validate(data_graph=data).conforms is True
        derived = list(result.triples((EX.alice, EX.derivedFn, None)))
        assert len(derived) == 1


class TestConditionWellFormedness:
    """sh:condition's value has a stricter requirement than sh:someValue/
    sh:memberShape/sh:reifierShape: unlike those three (auto-typed by
    starlayer.shacl.native_components.SHAPE_EXPECTING_PREDICATES before pySHACL
    runs), sh:condition's value is NOT auto-typed - pySHACL's own
    lookup_shape_from_node requires it to already be explicitly
    `a sh:NodeShape`/`a sh:PropertyShape`, confirmed via a live
    apply_rules() reproduction that raises RuleLoadError otherwise. The
    meta-shacl rule (stsh:ExplicitlyTypedShapeReferenceShape) mirrors that
    real runtime requirement exactly.
    """

    def test_explicitly_typed_condition_passes(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:rule [ a sh:TripleRule ; sh:condition ex:AdultShape ;
                        sh:subject [ shnex:var "focusNode" ] ; sh:predicate ex:p ; sh:object ex:v ] .
            ex:AdultShape a sh:NodeShape ; sh:class ex:Adult .
            """,
            format="turtle",
        )
        outcome = meta_validate(shacl_graph=shapes)
        conforms = outcome.conforms
        assert conforms is True

    def test_untyped_condition_passes_meta_validate_standalone(self) -> None:
        """meta_validate() called standalone (not through the full
        validate() pipeline) doesn't see the auto-typing injection that
        starlayer.shacl.validator.StarShacl._ensure_native_component_shapes_typed()
        applies before meta-validation runs as part of a real validate()/
        apply_rules() call - so, exactly like sh:someValue/sh:memberShape/
        sh:reifierShape already do, an untyped reference here still
        vacuously conforms in isolation. That's fine: the real guarantee
        (an untyped sh:condition value works correctly, auto-typed
        transparently) is tested end-to-end via the full pipeline in
        tests/integration/test_rule_condition.py, not via this function in
        isolation - see that file's test_condition_shape_does_not_need_explicit_typing.
        """
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:rule [ a sh:TripleRule ; sh:condition ex:AdultShape ;
                        sh:subject [ shnex:var "focusNode" ] ; sh:predicate ex:p ; sh:object ex:v ] .
            ex:AdultShape sh:class ex:Adult .
            """,
            format="turtle",
        )
        outcome = meta_validate(shacl_graph=shapes)
        conforms = outcome.conforms
        assert conforms is True

    def test_reference_to_a_non_shape_vacuously_conforms_consistent_with_other_shape_referencing_predicates(
        self,
    ) -> None:
        """Known, accepted characteristic shared by all four shape-
        referencing predicates (sh:someValue/sh:memberShape/
        sh:reifierShape/sh:condition), not unique to sh:condition: pySHACL's
        own shsh:NodeShapeShape is entirely maxCount-0 "must not have"
        rules, so any IRI lacking real SHACL-specific structure vacuously
        satisfies stsh:ShapeReferenceShape regardless of whether it's an
        intentional shape. Not tightened further deliberately - a stricter
        check risks rejecting legitimately minimal/empty shapes, which are
        valid SHACL, and would make sh:condition inconsistent with the
        other three again.
        """
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:rule [ a sh:TripleRule ; sh:condition ex:NotAShape ;
                        sh:subject [ shnex:var "focusNode" ] ; sh:predicate ex:p ; sh:object ex:v ] .
            ex:NotAShape a ex:SomeRandomClass .
            """,
            format="turtle",
        )
        outcome = meta_validate(shacl_graph=shapes)
        conforms = outcome.conforms
        assert conforms is True

    def test_list_of_explicitly_typed_conditions_passes(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:rule [ a sh:TripleRule ; sh:condition ( ex:AdultShape ex:ActiveShape ) ;
                        sh:subject [ shnex:var "focusNode" ] ; sh:predicate ex:p ; sh:object ex:v ] .
            ex:AdultShape a sh:NodeShape ; sh:class ex:Adult .
            ex:ActiveShape a sh:NodeShape ; sh:hasValue ex:active .
            """,
            format="turtle",
        )
        outcome = meta_validate(shacl_graph=shapes)
        conforms = outcome.conforms
        assert conforms is True


class TestConstraintComponentWellFormedness:
    def test_valid_custom_constraint_component_passes(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:MinScoreConstraintComponent a sh:ConstraintComponent ;
              sh:parameter [ sh:path ex:minScore ] ;
              sh:validator [ a sh:SPARQLAskValidator ; sh:ask "ASK { FILTER (?value >= ?minScore) }" ] .
            """,
            format="turtle",
        )
        outcome = meta_validate(shacl_graph=shapes)
        conforms = outcome.conforms
        assert conforms is True

    def test_constraint_component_missing_parameter_is_rejected(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:BadComponent a sh:ConstraintComponent ;
              sh:validator [ a sh:SPARQLAskValidator ; sh:ask "ASK {}" ] .
            """,
            format="turtle",
        )
        with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
            meta_validate(shacl_graph=shapes)

    def test_validator_missing_ask_is_rejected(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:BadComponent a sh:ConstraintComponent ;
              sh:parameter [ sh:path ex:minScore ] ;
              sh:validator [ a sh:SPARQLAskValidator ] .
            """,
            format="turtle",
        )
        with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
            meta_validate(shacl_graph=shapes)

    def test_component_with_no_validator_form_at_all_is_rejected(self) -> None:
        """pySHACL's own make_validator_for_shape raises "Cannot select a
        validator to use, according to the rules" if none of
        sh:validator/sh:nodeValidator/sh:propertyValidator are present -
        previously uncaught by meta-shacl (only checked the *shape* of
        whichever validator form was present, not that one existed at all).
        """
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:BadComponent a sh:ConstraintComponent ;
              sh:parameter [ sh:path ex:minScore ] .
            """,
            format="turtle",
        )
        with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
            meta_validate(shacl_graph=shapes)

    def test_component_with_node_validator_only_still_passes(self) -> None:
        """Confirms the at-least-one-validator check is a genuine OR, not
        an accidental requirement for sh:validator specifically.
        """
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:GoodComponent a sh:ConstraintComponent ;
              sh:parameter [ sh:path ex:minScore ] ;
              sh:nodeValidator [ a sh:SPARQLSelectValidator ; sh:select "SELECT $this WHERE {}" ] .
            """,
            format="turtle",
        )
        outcome = meta_validate(shacl_graph=shapes)
        conforms = outcome.conforms
        assert conforms is True


def _shui_ui_graph():
    from starlayer import starontology

    return starontology.get_ontology_graph("shacl_shacl_ui")


class TestShuiWellFormedness:
    """shui: (SHACL 1.2 User Interfaces) has zero data-validation semantics
    of its own, but its own predicates still have expected value shapes
    worth checking - scoped to the three predicates actually documented
    (shui:editor/shui:viewer/shui:propertyRole), all of which reference a
    named widget/role instance and so must be IRIs.
    """

    # the well-formedness shapes live in the UI companion since 2026-10-23 (GitHub issue #23)
    _SHUI_PREFIX = _RULES_PREFIX + "@prefix shui: <http://www.w3.org/ns/shacl-ui/> . "

    def test_valid_shui_editor_passes(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=self._SHUI_PREFIX
            + """
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:property [ sh:path ex:birthDate ; shui:editor shui:DatePickerEditor ] .
            """,
            format="turtle",
        )
        outcome = meta_validate(shacl_graph=shapes, meta_shapes_extra=[_shui_ui_graph()])
        conforms = outcome.conforms
        assert conforms is True

    def test_shui_editor_as_literal_is_rejected(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=self._SHUI_PREFIX
            + """
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:property [ sh:path ex:birthDate ; shui:editor "not-an-iri" ] .
            """,
            format="turtle",
        )
        with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
            meta_validate(shacl_graph=shapes, meta_shapes_extra=[_shui_ui_graph()])

    def test_valid_shui_property_role_passes(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=self._SHUI_PREFIX
            + """
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:property [ sh:path ex:name ; shui:propertyRole shui:LabelRole ] .
            """,
            format="turtle",
        )
        outcome = meta_validate(shacl_graph=shapes, meta_shapes_extra=[_shui_ui_graph()])
        conforms = outcome.conforms
        assert conforms is True

    def test_shui_viewer_as_blank_node_is_rejected(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=self._SHUI_PREFIX
            + """
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:property [ sh:path ex:homepage ; shui:viewer [ a ex:SomeBlankThing ] ] .
            """,
            format="turtle",
        )
        with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
            meta_validate(shacl_graph=shapes, meta_shapes_extra=[_shui_ui_graph()])

    def test_valid_shui_widget_score_passes(self) -> None:
        """stsh:WidgetScoreShape (starontology.trig, 2026-10-16) -
        mirrors the upstream spec's own formal shui:WidgetScore shape,
        confirmed stable (unlike shui:WidgetAcceptMatcher, deliberately
        left unconstrained - see starlayer.shacl.ui.widget_selection's
        own module docstring)."""
        shapes = Graph()
        shapes.parse(
            data=self._SHUI_PREFIX
            + """
            ex:S1 a shui:WidgetScore ; shui:widget shui:DatePickerEditor ; shui:score 9.0 .
            """,
            format="turtle",
        )
        outcome = meta_validate(shacl_graph=shapes, meta_shapes_extra=[_shui_ui_graph()])
        conforms = outcome.conforms
        assert conforms is True

    def test_shui_widget_score_with_non_numeric_score_is_rejected(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=self._SHUI_PREFIX
            + """
            ex:S1 a shui:WidgetScore ; shui:widget shui:DatePickerEditor ; shui:score "high" .
            """,
            format="turtle",
        )
        with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
            meta_validate(shacl_graph=shapes, meta_shapes_extra=[_shui_ui_graph()])

    def test_shui_widget_score_missing_widget_is_rejected(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=self._SHUI_PREFIX
            + """
            ex:S1 a shui:WidgetScore ; shui:score 9.0 .
            """,
            format="turtle",
        )
        with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
            meta_validate(shacl_graph=shapes, meta_shapes_extra=[_shui_ui_graph()])


class TestSparqlPrefixesWellFormedness:
    """sh:prefixes/sh:declare - confirmed functionally implemented
    (the engine's SPARQL prefix declarations)
    and confirmed working end-to-end through starShacl's full pipeline
    (tests/integration/test_sparql_shacl_integration.py). Unlike
    sh:resultAnnotation/sh:annotationProperty/etc. (confirmed to have zero
    implementation anywhere in pySHACL, not even its own consts.py
    predicate registry - so no meta-shacl rule was written for those, there
    being nothing to protect against).
    """

    def test_valid_prefixes_declaration_passes(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
            ex:PrefixSet sh:declare [ sh:prefix "myex" ; sh:namespace "http://example.org/"^^xsd:anyURI ] .
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:sparql [ sh:prefixes ex:PrefixSet ; sh:select "SELECT $this WHERE {}" ] .
            """,
            format="turtle",
        )
        outcome = meta_validate(shacl_graph=shapes)
        conforms = outcome.conforms
        assert conforms is True

    def test_declare_missing_namespace_is_rejected(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:PrefixSet sh:declare [ sh:prefix "myex" ] .
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:sparql [ sh:prefixes ex:PrefixSet ; sh:select "SELECT $this WHERE {}" ] .
            """,
            format="turtle",
        )
        with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
            meta_validate(shacl_graph=shapes)

    def test_declare_prefix_wrong_datatype_is_rejected(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
            ex:PrefixSet sh:declare [ sh:prefix 42 ; sh:namespace "http://example.org/"^^xsd:anyURI ] .
            ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
              sh:sparql [ sh:prefixes ex:PrefixSet ; sh:select "SELECT $this WHERE {}" ] .
            """,
            format="turtle",
        )
        with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
            meta_validate(shacl_graph=shapes)


class TestSparqlQueryTextValidation:
    """sparql_query_problems (starlayer.shacl/meta_shapes.py): the structural
    meta-shacl checks above confirm sh:select/sh:ask/sh:construct is a
    well-formed xsd:string literal in the right place, but never actually
    parse it as SPARQL - confirmed live that
    sh:ask "this is not valid SPARQL at all !!!" conformed cleanly before
    this check existed. This class exercises sparql_query_problems
    directly (decoupled from meta_validate's own structural requirements,
    which it doesn't care about) plus one full
    end-to-end pass through StarShacl.validate(meta_shacl=True)."""

    def test_malformed_select_text_is_a_problem(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX + 'ex:S sh:select "this is not valid SPARQL at all !!!" .',
            format="turtle",
        )
        problems = list(sparql_query_problems(shapes))
        assert len(problems) == 1 and "sh:select" in problems[0][2]

    def test_malformed_ask_text_is_a_problem(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX + 'ex:S sh:ask "this is not valid SPARQL at all !!!" .',
            format="turtle",
        )
        problems = list(sparql_query_problems(shapes))
        assert len(problems) == 1 and "sh:ask" in problems[0][2]

    def test_malformed_construct_text_is_a_problem(self) -> None:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX + 'ex:S sh:construct "this is not valid SPARQL at all !!!" .',
            format="turtle",
        )
        problems = list(sparql_query_problems(shapes))
        assert len(problems) == 1 and "sh:construct" in problems[0][2]

    def test_well_formed_query_passes(self) -> None:
        # A bare "ex:" reference with no PREFIX in the query text and no
        # sh:declare/sh:prefixes on the shapes graph fails at *real*
        # execution too (confirmed directly: pySHACL's own
        # resolvePName raises "Unknown namespace prefix : ex" for exactly
        # this case even without this check existing) - Turtle's own
        # @prefix, used only to parse the *shapes graph document*, is a
        # different, unrelated prefix scope from what a SPARQL constraint
        # string resolves against. A realistic query is self-contained.
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + 'ex:S sh:select "PREFIX ex: <http://example.org/> SELECT $this WHERE { $this ex:email ?e }" .',
            format="turtle",
        )
        assert list(sparql_query_problems(shapes)) == []

    def test_end_to_end_validate_raises_on_malformed_custom_validator_query(self) -> None:
        # Structurally valid ASK-based custom sh:ConstraintComponent (same
        # shape as test_custom_constraint_components.py's
        # test_ask_based_custom_component_flags_violations), so this
        # exercises the real StarShacl.validate(meta_shacl=True)
        # pipeline end to end, not just sparql_query_problems in
        # isolation - confirming it's actually wired in.
        data = Graph()
        data.parse(data=_RULES_PREFIX + "ex:alice ex:score 80 .", format="turtle")
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + """
            ex:MinScoreConstraintComponent a sh:ConstraintComponent ;
              sh:parameter [ sh:path ex:minScore ] ;
              sh:validator [
                a sh:SPARQLAskValidator ;
                sh:ask "this is not valid SPARQL at all !!!" ;
              ] .
            ex:ScoreShape a sh:NodeShape ;
              sh:targetSubjectsOf ex:score ;
              sh:property [ sh:path ex:score ; ex:minScore 50 ] .
            """,
            format="turtle",
        )
        with pytest.raises(ShapeError, check=lambda e: e.kind == "meta", match="sh:ask"):
            StarShacl(source=shapes, meta_shacl=True).validate(data_graph=data)


class TestSparqlQueryStructureValidation:
    """sparql_query_problems(): a literal that *parses* fine can still
    have a real, silent defect a bare parse never catches - most notably
    an unbound projected variable (compiles and runs, just never binds
    one of its own SELECT variables). After a successful parse, the query
    is additionally encoded as an sqe: tree and validated against
    sqe:'s own SPARQL-structure shapes, which have a real check for
    exactly this. Always runs whenever
    sparql_query_problems() itself runs - i.e. whenever meta_shacl=True
    (the default), same as the parse check alongside it - not a separate
    opt-in, since it's cached and the whole point is to actually catch
    this class of bug in real shape libraries, not require remembering to
    turn it on."""

    _UNBOUND_VAR_SELECT = (
        "PREFIX ex: <http://example.org/> SELECT $this ?x WHERE { $this ex:email ?e }"
    )
    _WELL_FORMED_SELECT = (
        "PREFIX ex: <http://example.org/> SELECT $this WHERE { $this ex:email ?e }"
    )

    def _shapes_with(self, query_text: str) -> Graph:
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX + f'ex:S sh:select "{query_text}" .',
            format="turtle",
        )
        return shapes

    def test_unbound_projected_variable_parses_but_fails_structure_check(self) -> None:
        # Confirms this is a real "beyond parsing" finding, not a
        # duplicate of the plain parse check: the raw text parses fine on
        # its own, but sparql_query_problems() still reports it once the
        # structural check runs against it.
        from starlayer.sparql.parse_sparql import parse_sparql

        parse_sparql(
            self._UNBOUND_VAR_SELECT, None, {"ex": str(EX)}
        )  # must not raise - the query is syntactically valid SPARQL

        shapes = self._shapes_with(self._UNBOUND_VAR_SELECT)
        problems = list(sparql_query_problems(shapes))
        assert len(problems) == 1 and "sh:select" in problems[0][2]

    def test_well_formed_query_passes_structure_check(self) -> None:
        shapes = self._shapes_with(self._WELL_FORMED_SELECT)
        assert list(sparql_query_problems(shapes)) == []

    def test_this_only_validator_is_not_a_false_positive(self) -> None:
        # A real, previously-caught bug: $this is bound externally by
        # pySHACL's own execution machinery, never by anything in the
        # query's own pattern - the generic, SHACL-unaware sqe: check would
        # otherwise flag this extremely common, perfectly valid shape as
        # an unbound projected variable.
        shapes = self._shapes_with("SELECT $this WHERE { FILTER(true) }")
        assert list(sparql_query_problems(shapes)) == []

    def test_genuinely_unbound_non_prebound_variable_still_raises_alongside_this(self) -> None:
        # The exemption is narrow: a real defect on a DIFFERENT variable,
        # even in a query that also projects $this, must still raise.
        # (_UNBOUND_VAR_SELECT itself already projects $this alongside
        # the genuinely-unbound ?x.)
        shapes = self._shapes_with(self._UNBOUND_VAR_SELECT)
        problems = list(sparql_query_problems(shapes))
        assert len(problems) == 1 and "sh:select" in problems[0][2]

    def test_bundled_validation_shapes_conform(self) -> None:
        shapes = Graph()
        shapes.parse(VALIDATION_SHAPES_PATH, format="turtle")
        assert list(sparql_query_problems(shapes)) == []

    def test_repeated_call_hits_cache_not_the_sqe_validation_again(self) -> None:
        # The only guard against the new cache silently never engaging:
        # spy on validate_tree itself and confirm a second call
        # against the identical (predicate, text, prefixes) doesn't
        # invoke it again.
        from starlayer.sparql.sqe import shapes as sqe_shapes

        shapes = self._shapes_with(self._WELL_FORMED_SELECT)
        list(sparql_query_problems(shapes))  # warms the cache

        calls = {"n": 0}
        original = sqe_shapes.validate_tree

        def _spy(*args, **kwargs):
            calls["n"] += 1
            return original(*args, **kwargs)

        sqe_shapes.validate_tree = _spy
        try:
            assert list(sparql_query_problems(shapes)) == []
            assert list(sparql_query_problems(shapes)) == []
        finally:
            sqe_shapes.validate_tree = original
        assert calls["n"] == 0

    def _shapes_with_sparql_constraint(self, query_text: str) -> Graph:
        # An ordinary sh:sparql-based SPARQL constraint (not a custom
        # ConstraintComponent) - simpler, and the standard shape for an
        # embedded sh:select in real use.
        shapes = Graph()
        shapes.parse(
            data=_RULES_PREFIX
            + f"""
            ex:EmailShape a sh:NodeShape ;
              sh:targetSubjectsOf ex:email ;
              sh:sparql [ sh:select "{query_text}" ] .
            """,
            format="turtle",
        )
        return shapes

    def test_end_to_end_validate_raises_when_meta_shacl_is_requested(self) -> None:
        # Confirms this runs for real through StarShacl.validate()'s
        # meta_shacl=True path, not just the bare function in isolation.
        data = Graph()
        data.parse(data=_RULES_PREFIX + "ex:alice ex:email ex:bob .", format="turtle")
        shapes = self._shapes_with_sparql_constraint(self._UNBOUND_VAR_SELECT)
        with pytest.raises(ShapeError, check=lambda e: e.kind == "meta", match="sh:select"):
            StarShacl(source=shapes, meta_shacl=True).validate(data_graph=data)

    def test_meta_shacl_is_off_by_default(self) -> None:
        # The preflight is a development-time check on the shapes graph, so a
        # plain validate() does not run it (meta_shacl is off unless asked
        # for); ask for it with meta_shacl=True.
        data = Graph()
        data.parse(data=_RULES_PREFIX + "ex:alice ex:email ex:bob .", format="turtle")
        shapes = self._shapes_with_sparql_constraint(self._UNBOUND_VAR_SELECT)
        StarShacl(source=shapes).validate(data_graph=data)  # must not raise

    def test_disabled_via_meta_shacl_false(self) -> None:
        # meta_shacl=False must still skip this check entirely, the same
        # way it already skips the plain parse check - this is a deeper
        # layer of that same preflight, not independent of it.
        data = Graph()
        data.parse(data=_RULES_PREFIX + "ex:alice ex:email ex:bob .", format="turtle")
        shapes = self._shapes_with_sparql_constraint(self._UNBOUND_VAR_SELECT)
        StarShacl(source=shapes, meta_shacl=False).validate(
            data_graph=data
        )  # must not raise


class TestShapesGraphFormCoverage:
    """GitHub issues #21 and #22: property shapes for the predicates a shapes-graph form needs."""

    _PREFIX = _RULES_PREFIX + "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> . "

    def _conforms(self, body: str) -> bool:
        shapes = Graph()
        shapes.parse(data=self._PREFIX + body, format="turtle")
        try:
            return meta_validate(shacl_graph=shapes).conforms
        except ShapeError as error:
            reraise_unless(error, "meta")
            return False

    def test_is_defined_by_takes_an_iri_or_blank_node_not_a_literal(self) -> None:
        assert self._conforms("ex:S a sh:NodeShape ; rdfs:isDefinedBy ex:G .")
        assert not self._conforms('ex:S a sh:NodeShape ; rdfs:isDefinedBy "x" .')

    def test_sh_property_takes_an_iri_or_blank_node(self) -> None:
        assert not self._conforms('ex:S a sh:NodeShape ; sh:property "x" .')

    def test_sh_values_must_be_a_node_expression(self) -> None:
        assert self._conforms("ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:values [ shnex:pathValues ex:q ] ] .")
        assert not self._conforms("ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:values [ ex:nonsense 1 ] ] .")

    def test_a_shape_has_at_most_one_sh_path(self) -> None:
        assert not self._conforms("ex:S a sh:NodeShape ; sh:property [ sh:path ex:p, ex:q ] .")

    def test_two_defining_graphs_is_a_warning_and_a_warning_blocks(self) -> None:
        """GitHub issue #18: advice, a Warning result; like any result of SHACL's default set it makes the shapes graph invalid, and the report names the problem."""
        shapes = Graph()
        shapes.parse(data=self._PREFIX + "ex:S a sh:NodeShape ; rdfs:isDefinedBy ex:G1, ex:G2 .", format="turtle")
        with pytest.raises(ShapeError, check=lambda e: e.kind == "meta") as error:
            meta_validate(shacl_graph=shapes)
        assert (None, NamedNode("http://www.w3.org/ns/shacl#resultSeverity"), NamedNode("http://www.w3.org/ns/shacl#Warning")) in error.value.report_graph

    def test_one_defining_graph_gives_no_warning(self) -> None:
        shapes = Graph()
        shapes.parse(data=self._PREFIX + "ex:S a sh:NodeShape ; rdfs:isDefinedBy ex:G1 .", format="turtle")
        outcome = meta_validate(shacl_graph=shapes)
        report_graph = outcome.report_graph
        assert (None, NamedNode("http://www.w3.org/ns/shacl#resultSeverity"), None) not in report_graph


# ---------------------------------------------------------------------------
# Result annotations (SHACL SPARQL Extensions, Section 5)
# ---------------------------------------------------------------------------

_ANNOTATED = """
    @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
    ex:S a sh:NodeShape ; sh:targetClass ex:Record ;
      sh:sparql [ sh:select "SELECT $this WHERE { }" ; sh:message "m" ; sh:resultAnnotation %s ] .
"""


def test_a_well_formed_result_annotation_passes() -> None:
    _validate(_TRIVIAL_DATA, _ANNOTATED % "[ sh:annotationProperty ex:time ; sh:annotationVarName \"when\" ; sh:annotationValue 1, \"x\" ]")


@pytest.mark.parametrize(
    "annotation",
    [
        '[ sh:annotationVarName "when" ]',  # no property
        "[ sh:annotationProperty ex:time, ex:other ]",  # two properties
        '[ sh:annotationProperty "time" ]',  # a literal, not an IRI
        "[ sh:annotationProperty ex:time ; sh:annotationVarName 7 ]",  # a variable name that is not a string
        '[ sh:annotationProperty ex:time ; sh:annotationVarName "a", "b" ]',  # two variable names
        '"not an annotation"',  # a literal, not an IRI or a blank node
    ],
)
def test_a_malformed_result_annotation_is_caught(annotation) -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(_TRIVIAL_DATA, _ANNOTATED % annotation)
    assert "metashacl" in str(exc_info.value).lower()


# ---------------------------------------------------------------------------
# Parameter declarations (SHACL SPARQL Extensions 4.2.1, Node Expressions 6.1)
# ---------------------------------------------------------------------------

_PREFIXES = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> . "


def _component(parameters: str) -> str:
    return _PREFIXES + f"ex:C a sh:ConstraintComponent ; sh:validator [ a sh:SPARQLAskValidator ; sh:ask 'ASK {{ }}' ] ; sh:parameter {parameters} ."


@pytest.mark.parametrize(
    "shapes",
    [
        _component("[ sh:path ex:minScore ]"),
        _component("[ sh:path ex:minScore ], [ sh:path ex:flags ; sh:optional true ]"),
        _component("[ sh:path <http://example.org/a_1> ; sh:optional false ]"),
        _PREFIXES + "ex:F a sh:NamedParameterExpressionFunction ; sh:parameter [ sh:path ex:x ; sh:keyParameter true ], [ sh:path ex:y ] ; sh:bodyExpression [ shnex:var 'x' ] .",
        _PREFIXES + "ex:L a sh:ListParameterExpressionFunction ; sh:parameter [ sh:path shnex:arg0 ], [ sh:path shnex:arg1 ] ; sh:bodyExpression [ shnex:var 'x' ] .",
    ],
)
def test_well_formed_parameters_pass(shapes) -> None:
    _validate(_TRIVIAL_DATA, shapes)


@pytest.mark.parametrize(
    "shapes",
    [
        _component("[ sh:path <http://example.org/a-b> ]"),  # not a valid variable name
        _component("[ sh:path ex:this ]"),  # a reserved name
        _component("[ sh:path ex:value ]"),
        _component("[ sh:path ex:p ], [ sh:path <http://other.example/p> ]"),  # two parameters with the same name
        _component("[ sh:path ex:p ; sh:optional true ]"),  # nothing non-optional
        _component("[ sh:path ex:p ; sh:optional 'yes' ]"),  # not a boolean
        _component("[ sh:path ex:p ; sh:optional true, false ]"),  # two values
        _PREFIXES + "ex:F a sh:NamedParameterExpressionFunction ; sh:parameter [ sh:path ex:x ] ; sh:bodyExpression [ shnex:var 'x' ] .",  # no key parameter
        _PREFIXES + "ex:F a sh:NamedParameterExpressionFunction ; sh:parameter [ sh:path ex:x ; sh:keyParameter 1 ] ; sh:bodyExpression [ shnex:var 'x' ] .",
    ],
)
def test_malformed_parameters_are_caught(shapes) -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(_TRIVIAL_DATA, shapes)
    assert "metashacl" in str(exc_info.value).lower()


# ---------------------------------------------------------------------------
# Rule sets (SHACL Inference Rules, "Rule Sets")
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "shapes",
    [
        _PREFIXES + "ex:RS a sh:RuleSet ; sh:hasRule ex:R1, [ a sh:SPARQLRule ; sh:construct 'CONSTRUCT { } WHERE { }' ] ; sh:includesRuleSet ex:RS2 . ex:R1 a sh:TripleRule . ex:RS2 a sh:RuleSet .",
        _PREFIXES + "ex:RS a sh:RuleSet ; sh:includesRuleSet ex:RS .",  # a cycle is fine
        _PREFIXES + "ex:RS a sh:RuleSet .",
    ],
)
def test_well_formed_rule_sets_pass(shapes) -> None:
    _validate(_TRIVIAL_DATA, shapes)


@pytest.mark.parametrize(
    "shapes",
    [
        _PREFIXES + "[ a sh:RuleSet ; sh:includesRuleSet ex:RS2 ] .",  # a blank node rule set
        _PREFIXES + "ex:RS a sh:RuleSet ; sh:includesRuleSet [ a sh:RuleSet ] .",  # a blank node included
        _PREFIXES + "ex:RS a sh:RuleSet ; sh:includesRuleSet 'ex:RS2' .",  # a literal
        _PREFIXES + "ex:RS sh:hasRule ex:R1 . ex:R1 a ex:NotARule .",  # a rule of no kind
        _PREFIXES + "ex:RS a sh:RuleSet ; sh:hasRule 'a rule' .",  # a literal
    ],
)
def test_malformed_rule_sets_are_caught(shapes) -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(_TRIVIAL_DATA, shapes)
    assert "metashacl" in str(exc_info.value).lower()


# ---------------------------------------------------------------------------
# Custom node expression functions and label templates
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "shapes",
    [
        _PREFIXES + "ex:F a sh:NamedParameterExpressionFunction ; sh:parameter [ sh:path ex:x ; sh:keyParameter true ] ; sh:bodyExpression [ shnex:var 'x' ] .",
        _PREFIXES + "ex:L a sh:ListParameterExpressionFunction ; sh:bodyExpression [ shnex:concat ( [ shnex:arg 0 ] ) ] .",
        _component("[ sh:path ex:p ]").replace(" .", " ; sh:labelTemplate 'p is {?p}', 'p ist {?p}'@de .", 1) if False else _component("[ sh:path ex:p ]") + " ex:C sh:labelTemplate 'p is {?p}', 'p ist {?p}'@de .",
    ],
)
def test_well_formed_custom_functions_and_label_templates_pass(shapes) -> None:
    _validate(_TRIVIAL_DATA, shapes)


@pytest.mark.parametrize(
    "shapes",
    [
        _PREFIXES + "ex:F a sh:NamedParameterExpressionFunction ; sh:parameter [ sh:path ex:x ; sh:keyParameter true ] .",  # no body
        _PREFIXES + "ex:F a sh:NamedParameterExpressionFunction ; sh:parameter [ sh:path ex:x ; sh:keyParameter true ] ; sh:bodyExpression [ shnex:var 'x' ], [ shnex:var 'y' ] .",  # two bodies
        _PREFIXES + "[ a sh:NamedParameterExpressionFunction ; sh:parameter [ sh:path ex:x ; sh:keyParameter true ] ; sh:bodyExpression [ shnex:var 'x' ] ] .",  # a blank node function
        _component("[ sh:path ex:p ]") + " ex:C sh:labelTemplate 7 .",  # not a string
        _component("[ sh:path ex:p ]") + " ex:C sh:labelTemplate ex:T .",  # an IRI
    ],
)
def test_malformed_custom_functions_and_label_templates_are_caught(shapes) -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(_TRIVIAL_DATA, shapes)
    assert "metashacl" in str(exc_info.value).lower()


# ---------------------------------------------------------------------------
# The settings of a shui:Configuration and the links from a data graph (SHACL UI 3.4; the vocabulary's sh:DataGraph)
# ---------------------------------------------------------------------------

_UI = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shui: <http://www.w3.org/ns/shacl-ui/> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> . "


def _ui_check(ttl: str):
    shapes = Graph()
    shapes.parse(data=_UI + ttl, format="turtle")
    return meta_validate(shacl_graph=shapes, meta_shapes_extra=[_shui_ui_graph()])


@pytest.mark.parametrize(
    "ttl",
    [
        "ex:G a sh:Graph ; shui:defaultNamespace 'http://example.org/' ; shui:languagePreference ( 'en' '' ) ; shui:timeZone 'Europe/Paris' ; shui:defaultOrder 5 ; shui:defaultWidgetScore 40.5 .",
        "ex:G a sh:DataGraph ; sh:shapesGraph ex:S1, ex:S2 ; sh:suggestedShapesGraph ex:S3 .",
        "ex:G shui:labelPreference ( ex:label ( ex:a ex:b ) ) .",
    ],
)
def test_well_formed_configuration_and_data_graph_links_pass(ttl) -> None:
    assert _ui_check(ttl).conforms is True


@pytest.mark.parametrize(
    "ttl",
    [
        "ex:G shui:defaultNamespace 'a', 'b' .",  # two
        "ex:G shui:defaultNamespace ex:NotALiteral .",
        "ex:G shui:timeZone 7 .",  # not a string
        "ex:G shui:defaultOrder 'first' .",  # not a number
        "ex:G shui:defaultWidgetScore 1, 2 .",
        "ex:G shui:languagePreference ( 'en' 7 ) .",  # a list member that is not a string
        "ex:G shui:languagePreference 'en' .",  # not a list
        "ex:G sh:shapesGraph 'ex:S' .",  # a literal
        "ex:G sh:suggestedShapesGraph [ ] .",  # a blank node
    ],
)
def test_malformed_configuration_and_data_graph_links_are_caught(ttl) -> None:
    with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
        _ui_check(ttl)


# ---------------------------------------------------------------------------
# sh:layer, sh:runOnce, sh:expectedPredicate, sh:targetWhere, sh:codeIdentifier, sh:codeType
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "ttl",
    [
        "ex:S a sh:NodeShape ; sh:rule [ a sh:TripleRule ; sh:layer 2 ; sh:runOnce true ; sh:expectedPredicate ex:p, ex:q ] .",
        "ex:S a sh:NodeShape ; sh:targetWhere ex:T . ex:T a sh:NodeShape ; sh:class ex:C .",
        "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:codeIdentifier 'age' ; sh:codeType xsd:integer ] .",
        "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:codeIdentifier '_a1' ] .",
    ],
)
def test_well_formed_rule_settings_target_where_and_code_hints_pass(ttl) -> None:
    _validate(_TRIVIAL_DATA, "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> . " + _PREFIXES + ttl)


@pytest.mark.parametrize(
    "ttl",
    [
        "ex:S a sh:NodeShape ; sh:rule [ a sh:TripleRule ; sh:layer 'first' ] .",
        "ex:S a sh:NodeShape ; sh:rule [ a sh:TripleRule ; sh:runOnce 'yes' ] .",
        "ex:S a sh:NodeShape ; sh:rule [ a sh:TripleRule ; sh:expectedPredicate 'p' ] .",
        "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:codeIdentifier 5 ] .",
        "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:codeType 'integer' ] .",
        "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:codeIdentifier '1st' ] .",
        "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:codeIdentifier 'a name' ] .",
        "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:codeIdentifier '' ] .",
        "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:codeIdentifier 'a', 'b' ] .",
        "ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:codeType xsd:integer, xsd:string ] .",
    ],
)
def test_malformed_rule_settings_target_where_and_code_hints_are_caught(ttl) -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(_TRIVIAL_DATA, "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> . " + _PREFIXES + ttl)
    assert "metashacl" in str(exc_info.value).lower()


def test_a_target_where_shape_that_is_not_well_formed_is_refused() -> None:
    with pytest.raises(ShapeError):  # (the engine reports the bad sh:minCount itself, or the meta-shapes do)
        _validate(_TRIVIAL_DATA, _PREFIXES + "ex:S a sh:NodeShape ; sh:targetWhere [ sh:path ex:p ; sh:minCount 'x' ] .")


def test_a_list_parameter_function_documents_its_arguments_as_arg0_arg1() -> None:
    _validate(_TRIVIAL_DATA, _PREFIXES + "ex:L a sh:ListParameterExpressionFunction ; sh:parameter [ sh:path shnex:arg0 ], [ sh:path shnex:arg1 ] ; sh:bodyExpression [ shnex:var 'x' ] .")
    assert len(_warnings("ex:L a sh:ListParameterExpressionFunction ; sh:parameter [ sh:path shnex:arg0 ], [ sh:path shnex:arg12 ] ; sh:bodyExpression [ shnex:var 'x' ] .")) == 1, "a multi-digit position is valid; skipping to it is only advice"
    with pytest.raises(Exception) as exc_info:
        _validate(_TRIVIAL_DATA, _PREFIXES + "ex:L a sh:ListParameterExpressionFunction ; sh:parameter [ sh:path ex:first ] ; sh:bodyExpression [ shnex:var 'x' ] .")
    assert "metashacl" in str(exc_info.value).lower()


def _function(name: str, key: str) -> str:
    return f"{name} a sh:NamedParameterExpressionFunction ; sh:parameter [ sh:path {key} ; sh:keyParameter true ] ; sh:bodyExpression [ shnex:var 'x' ] ."


def test_key_parameters_that_are_disjoint_pass() -> None:
    _validate(_TRIVIAL_DATA, _PREFIXES + _function("ex:F", "ex:x") + _function("ex:G", "ex:y") + " ex:G sh:parameter [ sh:path ex:x ] .")  # (a non-key parameter may share a name)


@pytest.mark.parametrize(
    "shapes",
    [
        _PREFIXES + _function("ex:F", "ex:x") + _function("ex:G", "ex:x"),  # the same key parameter on two functions
        _PREFIXES + _function("ex:F", "shnex:count"),  # a built-in function predicate
        _PREFIXES + _function("ex:F", "<http://www.w3.org/ns/sparql#concat>"),  # in the sparql: namespace
    ],
)
def test_key_parameters_that_are_not_disjoint_are_caught(shapes) -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(_TRIVIAL_DATA, shapes)
    assert "metashacl" in str(exc_info.value).lower()


def _select_of(text: str) -> str:
    return _PREFIXES + f'ex:S a sh:NodeShape ; sh:targetClass ex:C ; sh:sparql [ sh:select """{text}""" ; sh:message "m" ] .'


@pytest.mark.parametrize("text", ["SELECT $this WHERE { }", "select $this where { }", "PREFIX ex: <http://example.org/>\nSELECT $this WHERE { $this a ex:C }", "BASE <http://example.org/> SELECT $this WHERE { }"])
def test_the_text_of_sh_select_is_a_select_query(text) -> None:
    _validate(_TRIVIAL_DATA, _select_of(text))


@pytest.mark.parametrize("text", ["", "   ", "ASK { }", "CONSTRUCT { } WHERE { }", "this is not SPARQL"])
def test_empty_or_other_text_is_not_a_sh_select(text) -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(_TRIVIAL_DATA, _select_of(text))
    assert "metashacl" in str(exc_info.value).lower()


def test_a_named_sparql_constraint_or_rule_needs_its_query_wherever_it_is_held() -> None:
    _validate(_TRIVIAL_DATA, _PREFIXES + 'ex:C a sh:SPARQLConstraint ; sh:select "SELECT $this WHERE { }" . ex:R a sh:SPARQLRule ; sh:construct "CONSTRUCT { } WHERE { }" .')
    for bare in ("ex:C a sh:SPARQLConstraint .", "ex:R a sh:SPARQLRule ."):
        with pytest.raises(Exception) as exc_info:
            _validate(_TRIVIAL_DATA, _PREFIXES + bare)
        assert "metashacl" in str(exc_info.value).lower(), bare


_COMPONENT = (
    "ex:C a sh:ConstraintComponent ; sh:parameter [ sh:path ex:low ], [ sh:path ex:high ] ; sh:validator [ a sh:SPARQLAskValidator ; sh:ask 'ASK { }' ] . "
    "ex:One a sh:ConstraintComponent ; sh:parameter [ sh:path ex:min ] ; sh:validator [ a sh:SPARQLAskValidator ; sh:ask 'ASK { }' ] . "
    "ex:Pat a sh:ConstraintComponent ; sh:parameter [ sh:path ex:pat ], [ sh:path ex:flags ; sh:optional true ] ; sh:validator [ a sh:SPARQLAskValidator ; sh:ask 'ASK { }' ] . "
)


@pytest.mark.parametrize("shape", [
    "ex:S a sh:NodeShape ; ex:low 1 ; ex:high 2 .",  # one value of each
    "ex:S a sh:NodeShape ; ex:min 1, 2 .",  # a component with one parameter takes several
    "ex:S a sh:NodeShape ; ex:low 1, 2 .",  # ex:high is missing, so ex:C does not apply to the shape
])
def test_a_component_with_several_required_parameters_accepts_a_shape_with_one_value_of_each(shape) -> None:
    _validate(_TRIVIAL_DATA, _PREFIXES + _COMPONENT + shape)


@pytest.mark.parametrize("shape", [
    "ex:S a sh:NodeShape ; ex:low 1, 2 ; ex:high 3 .",
    "ex:S a sh:NodeShape ; ex:pat 'a' ; ex:flags 'i', 's' .",  # an optional parameter counts: the component declares more than one (sh:pattern with sh:flags)
])
def test_a_shape_with_two_values_for_a_parameter_of_a_component_with_several_is_ill_formed(shape) -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(_TRIVIAL_DATA, _PREFIXES + _COMPONENT + shape)
    assert "metashacl" in str(exc_info.value).lower()


_TYPED_PARAMETER = (
    "ex:Min a sh:ConstraintComponent ; sh:parameter [ sh:path ex:min ; sh:datatype xsd:integer ] ; sh:validator [ a sh:SPARQLAskValidator ; sh:ask 'ASK { }' ] . "
)
_XSD = "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> . "


def test_a_value_for_a_component_parameter_must_satisfy_the_parameter() -> None:
    _validate(_TRIVIAL_DATA, _XSD + _PREFIXES + _TYPED_PARAMETER + "ex:S a sh:NodeShape ; ex:min 5 .")  # an integer
    _validate(_TRIVIAL_DATA, _XSD + _PREFIXES + _TYPED_PARAMETER + "ex:S a sh:NodeShape .")  # no value for the parameter: the component does not apply
    for bad in ('"abc"', '"5"', "5.5"):
        with pytest.raises(Exception) as exc_info:
            _validate(_TRIVIAL_DATA, _XSD + _PREFIXES + _TYPED_PARAMETER + f"ex:S a sh:NodeShape ; ex:min {bad} .")
        assert "metashacl" in str(exc_info.value).lower(), bad


def test_every_constraint_the_parameter_declares_applies_to_its_values() -> None:
    component = "ex:Kind a sh:ConstraintComponent ; sh:parameter [ sh:path ex:kind ; sh:nodeKind sh:IRI ] ; sh:validator [ a sh:SPARQLAskValidator ; sh:ask 'ASK { }' ] . "
    _validate(_TRIVIAL_DATA, _PREFIXES + component + "ex:S a sh:NodeShape ; ex:kind ex:Thing .")
    with pytest.raises(Exception) as exc_info:
        _validate(_TRIVIAL_DATA, _PREFIXES + component + 'ex:S a sh:NodeShape ; ex:kind "text" .')
    assert "metashacl" in str(exc_info.value).lower()


def test_a_parameter_of_a_function_is_not_checked_this_way() -> None:
    """Only a constraint component's parameters constrain what shapes give; the parameters of a function are its arguments."""
    function = "ex:F a sh:NamedParameterExpressionFunction ; sh:parameter [ sh:path ex:amount ; sh:keyParameter true ; sh:datatype xsd:integer ] ; sh:bodyExpression 0 . "
    _validate(_TRIVIAL_DATA, _XSD + _PREFIXES + function + 'ex:S a sh:NodeShape ; ex:amount "text" .')


_PATH_QUERY = 'SELECT $this ?value WHERE { $this $PATH ?value }'


def _path_shapes(body: str) -> str:
    return _PREFIXES + body


@pytest.mark.parametrize("body", [
    'ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:sparql [ sh:select """' + _PATH_QUERY + '""" ; sh:message "m" ] ] .',  # a property shape has a path
    'ex:S a sh:NodeShape ; sh:sparql [ sh:select """SELECT $this WHERE { $this <http://example.org/p> ?v }""" ; sh:message "m" ] .',  # a node shape, a query that names its property
    'ex:C a sh:ConstraintComponent ; sh:parameter [ sh:path ex:q ] ; sh:propertyValidator [ a sh:SPARQLSelectValidator ; sh:select """' + _PATH_QUERY + '""" ] .',
    'ex:C a sh:ConstraintComponent ; sh:parameter [ sh:path ex:q ] ; sh:validator [ a sh:SPARQLAskValidator ; sh:ask """ASK { $this $PATH $value }""" ] .',  # sh:validator serves both kinds of shape
    'ex:C a sh:ConstraintComponent ; sh:parameter [ sh:path ex:q ] ; sh:nodeValidator [ a sh:SPARQLSelectValidator ; sh:select """SELECT $this WHERE { $this <http://example.org/PATHS> ?v }""" ] .',  # a name that only starts with PATH
])
def test_path_may_be_used_where_a_path_is_known(body) -> None:
    _validate(_TRIVIAL_DATA, _path_shapes(body))


@pytest.mark.parametrize("body", [
    'ex:S a sh:NodeShape ; sh:sparql [ sh:select """' + _PATH_QUERY + '""" ; sh:message "m" ] .',
    'ex:S a sh:NodeShape ; sh:sparql [ sh:select """SELECT $this WHERE { $this ?PATH ?v }""" ; sh:message "m" ] .',
    'ex:C a sh:ConstraintComponent ; sh:parameter [ sh:path ex:q ] ; sh:nodeValidator [ a sh:SPARQLSelectValidator ; sh:select """' + _PATH_QUERY + '""" ] .',
])
def test_path_is_not_allowed_in_a_query_of_a_node_shape(body) -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(_TRIVIAL_DATA, _path_shapes(body))
    assert "metashacl" in str(exc_info.value).lower() and "PATH" in str(exc_info.value)


_LIST_FN = "ex:f a sh:ListParameterExpressionFunction ; %s sh:bodyExpression %s ."


def _warnings(body: str) -> list[str]:
    shapes = Graph()
    shapes.parse(data="@prefix sparql: <http://www.w3.org/ns/sparql#> . " + _PREFIXES + body, format="turtle")
    try:
        outcome = meta_validate(shacl_graph=shapes)
        conforms = outcome.conforms
        report_graph = outcome.report_graph
        assert conforms is True
    except ShapeError as error:  # a Warning result makes the shapes graph invalid; the report is in the error
        reraise_unless(error, "meta")
        report_graph = error.report_graph
    violation = NamedNode("http://www.w3.org/ns/shacl#Violation")
    assert (None, NamedNode("http://www.w3.org/ns/shacl#resultSeverity"), violation) not in report_graph, "only advice"
    warning = NamedNode("http://www.w3.org/ns/shacl#Warning")
    return [str(m) for r in report_graph.subjects(NamedNode("http://www.w3.org/ns/shacl#resultSeverity"), warning) for m in report_graph.objects(r, NamedNode("http://www.w3.org/ns/shacl#resultMessage"))]


@pytest.mark.parametrize("key", ["0", "3", "ex:parameter"])
def test_the_key_of_shnex_arg_is_a_position_or_an_iri(key) -> None:
    _validate(_TRIVIAL_DATA, _PREFIXES + _LIST_FN % ("", f"[ shnex:arg {key} ]"))


@pytest.mark.parametrize("key", ['"zero"', "-1", "1.5", "true"])
def test_the_key_of_shnex_arg_that_is_not_a_position_or_an_iri_is_rejected(key) -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(_TRIVIAL_DATA, _PREFIXES + _LIST_FN % ("", f"[ shnex:arg {key} ]"))
    assert "metashacl" in str(exc_info.value).lower()


def test_a_body_that_reads_an_argument_the_function_does_not_document_is_a_warning() -> None:
    documented = "sh:parameter [ sh:path shnex:arg0 ] , [ sh:path shnex:arg1 ] ;"
    assert _warnings(_LIST_FN % (documented, "[ sparql:concat ( [ shnex:arg 0 ] [ shnex:arg 1 ] ) ]")) == [], "both documented"
    assert _warnings(_LIST_FN % ("", "[ sparql:concat ( [ shnex:arg 0 ] [ shnex:arg 5 ] ) ]")) == [], "documenting is optional: nothing documented, nothing to disagree with"
    found = _warnings(_LIST_FN % (documented, "[ sparql:concat ( [ shnex:arg 0 ] [ sparql:concat ( [ shnex:arg 3 ] ) ] ) ]"))
    assert len(found) == 1 and "argument 3" in found[0], "a position read anywhere in the body, nested"


def test_documented_positions_that_skip_a_number_are_a_warning() -> None:
    assert _warnings(_LIST_FN % ("sh:parameter [ sh:path shnex:arg0 ] , [ sh:path shnex:arg1 ] ;", "[ shnex:arg 0 ]")) == []
    found = _warnings(_LIST_FN % ("sh:parameter [ sh:path shnex:arg0 ] , [ sh:path shnex:arg2 ] ;", "[ shnex:arg 0 ]"))
    assert len(found) == 1 and "arg2" in found[0]


def test_an_argument_parameter_with_a_cardinality_above_one_is_a_warning() -> None:
    fine = "sh:parameter [ sh:path shnex:arg0 ; sh:maxCount 1 ] ;"
    assert _warnings(_LIST_FN % (fine, "[ shnex:arg 0 ]")) == []
    assert _warnings(_LIST_FN % ("sh:parameter [ sh:path shnex:arg0 ] ;", "[ shnex:arg 0 ]")) == [], "no cardinality said: fine"
    for card in ("sh:maxCount 2", "sh:minCount 3"):
        found = _warnings(_LIST_FN % (f"sh:parameter [ sh:path shnex:arg0 ; {card} ] ;", "[ shnex:arg 0 ]"))
        assert len(found) == 1 and "single node" in found[0], card


# ---------------------------------------------------------------------------
# Inference Rules, Appendix A: the syntax rules about rules
# ---------------------------------------------------------------------------

_APPENDIX_A_PREFIXES = "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . " + _PREFIXES


@pytest.mark.parametrize(
    "ttl",
    [
        "ex:S a sh:NodeShape ; sh:rule ex:R . ex:R a sh:SPARQLRule ; sh:construct 'CONSTRUCT { } WHERE { }' ; sh:deactivated true ; sh:layer 1.5 ; sh:order 2 ; sh:runOnce false .",
        "ex:T a sh:SPARQLRuleTemplate ; sh:construct 'CONSTRUCT { } WHERE { }' ; sh:parameter [ sh:path ex:p ] .",
        "ex:T rdfs:subClassOf sh:Rule . ex:Inst a ex:T . ex:RS a sh:RuleSet ; sh:hasRule ex:Inst . ex:T a sh:SPARQLRuleTemplate ; sh:construct 'CONSTRUCT { } WHERE { }' .",
        "ex:S a sh:NodeShape ; sh:rule [ a ex:Custom, sh:TripleRule ] .",  # one of several types is enough
    ],
)
def test_well_formed_rules_by_appendix_a_pass(ttl) -> None:
    _validate(_TRIVIAL_DATA, _APPENDIX_A_PREFIXES + ttl)


@pytest.mark.parametrize(
    "ttl",
    [
        "[] a sh:NodeShape ; sh:rule ex:R . ex:R a sh:TripleRule .",  # rule: the subject of sh:rule is an IRI
        "ex:S a sh:NodeShape ; sh:rule [ ] .",  # rule-type: no rdf:type
        "ex:S a sh:NodeShape ; sh:rule [ a [ ] ] .",  # rule-type: the only type is a blank node
        "ex:R a sh:TripleRule ; sh:deactivated true, false .",  # deactivated-maxCount
        "ex:R a sh:TripleRule ; sh:deactivated 'yes' .",  # deactivated-in
        "ex:R a sh:TripleRule ; sh:layer 1, 2 .",  # rule-layer-maxCount
        "ex:R a sh:TripleRule ; sh:order 1, 2 .",  # rule-order-maxCount
        "ex:R a sh:TripleRule ; sh:order 'first' .",  # rule-order-datatype
        "ex:R a sh:TripleRule ; sh:runOnce true, false .",  # run-once-maxCount
        "ex:R a sh:SPARQLRule ; sh:construct 'CONSTRUCT { } WHERE { }', 'CONSTRUCT { } WHERE { ?a ?b ?c }' .",  # construct-count
        "ex:R a sh:SPARQLRule ; sh:construct 5 .",  # construct-datatype
        "ex:R a sh:TripleRule ; sh:ruleProcessor 5 .",  # ruleProcessor
        "ex:R a sh:TripleRule ; sh:ruleProcessor [ ] .",  # ruleProcessor
        "[] a sh:SPARQLRuleTemplate ; sh:construct 'CONSTRUCT { } WHERE { }' .",  # SPARQLRuleTemplate-nodeKind
        "ex:T a sh:SPARQLRuleTemplate .",  # SPARQLRuleTemplate-construct: none
        "ex:T a sh:SPARQLRuleTemplate ; sh:construct 'CONSTRUCT { } WHERE { }', 'CONSTRUCT { } WHERE { ?a ?b ?c }' .",  # exactly one
        "ex:T a sh:SPARQLRuleTemplate ; sh:construct 7 .",  # a string
        "ex:T a sh:SPARQLRuleTemplate ; sh:construct 'CONSTRUCT { } WHERE { }' ; sh:parameter [ ] .",  # SPARQLRuleTemplate-parameter
        "ex:RS a sh:RuleSet ; sh:hasRule ex:NotRule . ex:NotRule a ex:Other .",  # hasRule: a rule
    ],
)
def test_malformed_rules_by_appendix_a_are_caught(ttl) -> None:
    with pytest.raises(Exception) as exc_info:
        _validate(_TRIVIAL_DATA, _APPENDIX_A_PREFIXES + ttl)
    assert "metashacl" in str(exc_info.value).lower()


def test_a_source_rule_that_is_not_an_iri_is_a_warning_not_an_error() -> None:
    """Inference Rules 9: the values of sh:sourceRule SHOULD be IRIs."""
    shapes = Graph()
    shapes.parse(data=_APPENDIX_A_PREFIXES + "_:r sh:sourceRule [ ] . _:s sh:sourceRule ex:Rule .", format="turtle")

    from tests.support.terms import RDF, Namespace

    sh = Namespace("http://www.w3.org/ns/shacl#")
    with pytest.raises(ShapeError, check=lambda e: e.kind == "meta") as error:
        meta_validate(shacl_graph=shapes)
    report = error.value.report_graph
    assert len(list(report.subjects(RDF.type, sh.ValidationResult))) == 1
    assert (None, sh.resultSeverity, sh.Warning) in report


def test_a_rule_that_names_a_rule_processor_is_an_info_note_because_this_engine_provides_none() -> None:
    """Inference Rules 10: an engine that cannot handle the value must fail when it runs the rule; the note says so beforehand and does not block."""
    from tests.support.terms import RDF, Namespace

    sh = Namespace("http://www.w3.org/ns/shacl#")
    shapes = Graph()
    shapes.parse(data=_APPENDIX_A_PREFIXES + "ex:R a sh:TripleRule ; sh:ruleProcessor 'SRL 1.2' .", format="turtle")

    outcome = meta_validate(shacl_graph=shapes)
    assert outcome.conforms is True
    report = outcome.report_graph
    assert len(list(report.subjects(RDF.type, sh.ValidationResult))) == 1
    assert (None, sh.resultSeverity, sh.Info) in report


# ---------------------------------------------------------------------------
# Instances of a rule template: the values of its parameters (Inference Rules 12)
# ---------------------------------------------------------------------------

_TEMPLATE = (
    _APPENDIX_A_PREFIXES
    + """
    ex:Scale a sh:SPARQLRuleTemplate ; rdfs:subClassOf sh:Rule ;
      sh:parameter [ sh:path ex:factor ; sh:datatype xsd:integer ] , [ sh:path ex:note ; sh:optional true ] ;
      sh:construct "CONSTRUCT { } WHERE { }" .
    """
)


def _template_results(instances: str):
    """``(conforms, severities)``; meta_validate() raises with the report in its message when there is a violation."""
    import re

    from tests.support.terms import RDF, Namespace

    sh = Namespace("http://www.w3.org/ns/shacl#")
    shapes = Graph()
    shapes.parse(data=_TEMPLATE + instances, format="turtle")
    try:
        outcome = meta_validate(shacl_graph=shapes)
        conforms = outcome.conforms
        report = outcome.report_graph
    except ShapeError as error:
        reraise_unless(error, "meta")
        return False, re.findall(r"^(Violation|Warning|Info) in ", error.report_text, re.MULTILINE)
    report = report
    return conforms, [report.value(r, sh.resultSeverity).value.rsplit("#", 1)[-1] for r in report.subjects(RDF.type, sh.ValidationResult)]


def test_an_instance_with_its_parameters_is_well_formed() -> None:
    assert _template_results("ex:R a ex:Scale ; ex:factor 3 . ex:Sub rdfs:subClassOf ex:Scale . ex:S a ex:Sub ; ex:factor 2 ; ex:note 'x' .") == (True, [])


def test_an_instance_without_a_required_parameter_is_a_warning() -> None:
    """A warning, not a violation: an instance is typed before its values are given. A warning still makes the shapes graph invalid; an editor reads it from the error's report and decides what to do with the half-finished edit."""
    assert _template_results("ex:R a ex:Scale .") == (False, ["Warning"])


def test_an_optional_parameter_may_be_left_out() -> None:
    assert _template_results("ex:R a ex:Scale ; ex:factor 3 .") == (True, [])


def test_a_value_that_breaks_the_parameters_own_constraint_is_an_error() -> None:
    conforms, severities = _template_results("ex:R a ex:Scale ; ex:factor 'three' .")
    assert conforms is False and severities == ["Violation"]


def test_two_values_of_a_parameter_are_an_error() -> None:
    conforms, severities = _template_results("ex:R a ex:Scale ; ex:factor 3, 4 .")
    assert conforms is False and "Violation" in severities


# sh:this is an ordinary IRI in SHACL 1.2 (a constant), not the SHACL-AF focus node: valid, but a port from AF silently changes meaning.
_THIS_SHAPE = _PREFIXES + "ex:S a sh:NodeShape ; sh:targetClass ex:Record ; sh:property [ sh:path ex:out ; %s ] ."


@pytest.mark.parametrize(
    "body",
    [
        "sh:values sh:this",
        "sh:defaultValue sh:this",
        "sh:values [ shnex:union ( sh:this ex:a ) ]",
        "sh:values [ shnex:concat ( [ shnex:var \"focusNode\" ] sh:this ) ]",
        "sh:values [ shnex:if sh:this ]",
    ],
)
def test_sh_this_as_a_node_expression_is_a_warning(body) -> None:
    found = [m.replace('\\"', '"') for m in _warnings(_THIS_SHAPE % body)]  # the helper returns the term's N-Triples form, quotes escaped
    assert len(found) == 1 and "ordinary IRI" in found[0] and '[ shnex:var "focusNode" ]' in found[0]


def test_sh_this_warning_blocks_whatever_allow_warnings_says() -> None:
    """With meta_shacl=True a warning raises ShapeError of kind meta from validate(), and the processor's allow_warnings (an option of the data validation) does not change that."""
    shapes = _THIS_SHAPE % "sh:values sh:this"
    with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
        _validate(_TRIVIAL_DATA, shapes)
    with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
        _validate(_TRIVIAL_DATA, shapes, allow_warnings=True)


def test_the_focus_node_variable_and_other_values_give_no_sh_this_warning() -> None:
    assert _warnings(_THIS_SHAPE % 'sh:values [ shnex:var "focusNode" ]') == []
    assert _warnings(_THIS_SHAPE % "sh:values ex:a") == []
    assert _warnings(_PREFIXES + "ex:S a sh:NodeShape ; rdfs:seeAlso sh:this .".replace("rdfs:seeAlso", "<http://www.w3.org/2000/01/rdf-schema#seeAlso>")) == []
    _validate(_TRIVIAL_DATA, _THIS_SHAPE % 'sh:values [ shnex:var "focusNode" ]')


# --- the mistakes the engine otherwise raises a ShapeError for -----------------------------------------------------------------
# Each rule below is paired with the engine: a graph the rule rejects is one the engine refuses (when the processor is built, or when validate() reaches it), and the
# graph that differs by the fix is accepted by both. A rule that rejected what the engine accepts would make meta_shacl=True refuse a working shapes graph.

_ENGINE_PREFIXES = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> . "
    "@prefix sparql: <http://www.w3.org/ns/sparql#> . @prefix owl: <http://www.w3.org/2002/07/owl#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> . "
    "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n"
)
_ENGINE_DATA = "@prefix ex: <http://example.org/> . ex:a a ex:C ; ex:p 1 ."
_STSH = "https://github.com/hidden-graph/starlayer/ns/shacl#"


def _engine_refuses(body: str) -> bool:
    """Whether the engine raises a ShapeError for the shapes graph: when the processor is built, or when it validates a node the shapes reach."""
    shapes, data = Graph(), Graph()
    shapes.parse(data=_ENGINE_PREFIXES + body, format="turtle")
    data.parse(data=_ENGINE_DATA, format="turtle")
    try:
        StarShacl(source=shapes).validate(data_graph=data)
    except ShapeError:
        return True
    return False


def _meta_sources(body: str) -> set[str]:
    """The local names of the shapes (``sh:sourceShape``) that find fault with the shapes graph; empty when it passes the meta check."""
    shapes = Graph()
    shapes.parse(data=_ENGINE_PREFIXES + body, format="turtle")
    try:
        meta_validate(shacl_graph=shapes)
    except ShapeError as error:
        reraise_unless(error, "meta")
        return {s.value.rsplit("#", 1)[-1] for s in error.report_graph.objects(None, SH.sourceShape)}
    return set()


def _rejected_as_the_engine_does(rule: str, bad: str, good: str) -> None:
    assert _engine_refuses(bad), "the case must be one the engine refuses"
    assert rule in _meta_sources(bad)
    assert not _engine_refuses(good), "the fixed graph must be one the engine accepts"
    assert _meta_sources(good) == set()


_SHAPE_REFERENCES = [
    ("sh:node 1", "sh:node ex:T"),
    ("sh:not 1", "sh:not ex:T"),
    ("sh:not 'a'", "sh:not [ ]"),
    ("sh:and ( ex:T 1 )", "sh:and ( ex:T [ ] )"),
    ("sh:or ( 1 )", "sh:or ( ex:T )"),
    ("sh:xone ( ex:T 'a' )", "sh:xone ( ex:T [ ] )"),
    ("sh:property [ sh:path ex:p ; sh:qualifiedValueShape 1 ; sh:qualifiedMinCount 1 ]", "sh:property [ sh:path ex:p ; sh:qualifiedValueShape ex:T ; sh:qualifiedMinCount 1 ]"),
]


@pytest.mark.parametrize("bad, good", _SHAPE_REFERENCES)
def test_a_literal_is_not_a_shape_reference(bad, good) -> None:
    shell = "ex:S a sh:NodeShape ; sh:targetNode ex:a ; %s . ex:T a sh:NodeShape ."
    _rejected_as_the_engine_does("ShapeReferenceKindShape", shell % bad, shell % good)


def test_a_shape_reference_to_a_literal_is_left_alone_when_the_engine_never_checks_it() -> None:
    """A deactivated shape, and a constraint whose triple is deactivated by its reifier, are not read by the engine."""
    for body in (
        "ex:S a sh:NodeShape ; sh:deactivated true ; sh:node 1 .",
        "ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:node 1 ~ ex:r . ex:r sh:deactivated true .",
        "ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:and ( 1 ) ~ ex:r . ex:r sh:deactivated true .",
    ):
        assert not _engine_refuses(body)
        assert "ShapeReferenceKindShape" not in _meta_sources(body)


def test_the_message_of_a_literal_shape_reference_names_the_predicate() -> None:
    shapes = Graph()
    shapes.parse(data=_ENGINE_PREFIXES + "ex:S a sh:NodeShape ; sh:not 7 .", format="turtle")
    with pytest.raises(ShapeError, check=lambda e: e.kind == "meta", match=r"sh:not refers to a shape, an IRI or a blank node, but 7 is a literal"):
        meta_validate(shacl_graph=shapes)


@pytest.mark.parametrize(
    "bad, good",
    [
        ("ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:path ex:p .", "ex:S a sh:PropertyShape ; sh:targetNode ex:a ; sh:path ex:p ."),
        ("ex:S a sh:NodeShape ; sh:path ex:p .", "ex:S sh:path ex:p ."),
        ("ex:S a sh:NodeShape ; sh:deactivated true ; sh:path ex:p .", "ex:S a sh:NodeShape ; sh:deactivated true ."),
        ("ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property ex:P . ex:P a sh:NodeShape ; sh:path ex:p .", "ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property ex:P . ex:P sh:path ex:p ."),
    ],
)
def test_a_node_shape_cannot_have_a_path(bad, good) -> None:
    _rejected_as_the_engine_does("NodeShapeHasNoPathShape", bad, good)


def test_a_class_that_is_only_a_subclass_of_node_shape_is_not_a_node_shape_for_the_engine() -> None:
    body = "ex:Mine <http://www.w3.org/2000/01/rdf-schema#subClassOf> sh:NodeShape . ex:S a ex:Mine ; sh:path ex:p ."
    assert "NodeShapeHasNoPathShape" not in _meta_sources(body)


_REIFIER_PARAMETERS = "sh:reificationRequired true"


@pytest.mark.parametrize(
    "bad, good",
    [
        ("ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:reificationRequired true .", "ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property [ sh:path ex:p ; sh:reificationRequired true ] ."),
        ("ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:reificationRequired false .", "ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property [ sh:path ex:p ; sh:reificationRequired false ] ."),
        ("ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:reifierShape ex:T . ex:T a sh:NodeShape .", "ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property [ sh:path ex:p ; sh:reifierShape ex:T ] . ex:T a sh:NodeShape ."),
        ("ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property [ sh:path [ sh:inversePath ex:p ] ; sh:reificationRequired true ] .", "ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property [ sh:path ex:p ; sh:reificationRequired true ] ."),
        ("ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property [ sh:path ( ex:p ex:q ) ; sh:reificationRequired true ] .", "ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property [ sh:path ex:q ; sh:reificationRequired true ] ."),
        ("ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property [ sh:path [ sh:zeroOrMorePath ex:p ] ; sh:reifierShape ex:T ] . ex:T a sh:NodeShape .", "ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property [ sh:path ex:p ; sh:reifierShape ex:T ] . ex:T a sh:NodeShape ."),
    ],
)
def test_the_reifier_constraints_need_a_property_shape_with_an_iri_path(bad, good) -> None:
    _rejected_as_the_engine_does("ReifierShapeNeedsIRIPathShape", bad, good)


def test_the_reifier_constraints_are_left_alone_when_the_engine_never_reads_them() -> None:
    for body in (
        "ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:deactivated true ; sh:reificationRequired true .",
        "ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:reificationRequired true ~ ex:r . ex:r sh:deactivated true .",
        "ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property [ sh:path ex:p ; sh:deactivated true ; sh:reificationRequired true ] .",
    ):
        assert not _engine_refuses(body)
        assert "ReifierShapeNeedsIRIPathShape" not in _meta_sources(body)


_LIMIT_SHELL = "ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property [ sh:path ex:out ; sh:values [ shnex:%s ; shnex:nodes ( 1 2 3 ) ] ] ."


@pytest.mark.parametrize("operator", ["limit", "offset"])
@pytest.mark.parametrize("bad", ["-1", "'2'", "2.5", "ex:x", "[ shnex:count ( 1 ) ]", "'x'^^xsd:integer"])
def test_limit_and_offset_take_a_non_negative_integer(operator, bad) -> None:
    shell = _LIMIT_SHELL % (operator + " %s")
    _rejected_as_the_engine_does("LimitOffsetShape", shell % bad, shell % "2")


@pytest.mark.parametrize("good", ["0", "+3", "007", "'4'^^xsd:integer"])
def test_limit_and_offset_accept_every_form_of_a_non_negative_integer_the_engine_does(good) -> None:
    body = _LIMIT_SHELL % ("limit " + good)
    assert not _engine_refuses(body) and _meta_sources(body) == set()


_PREFIX_QUERY = 'sh:select "SELECT $this WHERE {}"'


@pytest.mark.parametrize(
    "bad, good",
    [
        (   # two declarations of one prefix in the holder of sh:prefixes
            'ex:H sh:declare [ sh:prefix "x" ; sh:namespace "http://a/" ], [ sh:prefix "x" ; sh:namespace "http://b/" ] . ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:sparql [ sh:prefixes ex:H ; ' + _PREFIX_QUERY + " ] .",
            'ex:H sh:declare [ sh:prefix "x" ; sh:namespace "http://a/" ], [ sh:prefix "y" ; sh:namespace "http://b/" ] . ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:sparql [ sh:prefixes ex:H ; ' + _PREFIX_QUERY + " ] .",
        ),
        (   # one in the holder, one in what it imports
            'ex:H owl:imports ex:I ; sh:declare [ sh:prefix "x" ; sh:namespace "http://a/" ] . ex:I sh:declare [ sh:prefix "x" ; sh:namespace "http://b/" ] . ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:sparql [ sh:prefixes ex:H ; ' + _PREFIX_QUERY + " ] .",
            'ex:H owl:imports ex:I ; sh:declare [ sh:prefix "x" ; sh:namespace "http://a/" ] . ex:I sh:declare [ sh:prefix "x" ; sh:namespace "http://a/" ] . ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:sparql [ sh:prefixes ex:H ; ' + _PREFIX_QUERY + " ] .",
        ),
        (   # no sh:prefixes: the shapes graph node declares it twice
            'ex:G a sh:ShapesGraph ; sh:declare [ sh:prefix "x" ; sh:namespace "http://a/" ], [ sh:prefix "x" ; sh:namespace "http://b/" ] . ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:sparql [ ' + _PREFIX_QUERY + " ] .",
            'ex:G a sh:ShapesGraph ; sh:declare [ sh:prefix "x" ; sh:namespace "http://a/" ], [ sh:prefix "z" ; sh:namespace "http://b/" ] . ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:sparql [ ' + _PREFIX_QUERY + " ] .",
        ),
        (   # no sh:prefixes: two ontologies
            'ex:O1 a owl:Ontology ; sh:declare [ sh:prefix "x" ; sh:namespace "http://a/" ] . ex:O2 a owl:Ontology ; sh:declare [ sh:prefix "x" ; sh:namespace "http://b/" ] . ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:sparql [ ' + _PREFIX_QUERY + " ] .",
            'ex:O1 a owl:Ontology ; sh:declare [ sh:prefix "x" ; sh:namespace "http://a/" ] . ex:O2 a owl:Ontology ; sh:declare [ sh:prefix "y" ; sh:namespace "http://b/" ] . ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:sparql [ ' + _PREFIX_QUERY + " ] .",
        ),
    ],
)
def test_a_prefix_a_query_reads_has_one_namespace(bad, good) -> None:
    _rejected_as_the_engine_does("PrefixConflictShape", bad, good)


def test_a_prefix_declared_twice_with_the_same_namespace_is_fine_and_so_are_conflicts_the_query_does_not_read() -> None:
    same = 'ex:H sh:declare [ sh:prefix "x" ; sh:namespace "http://a/" ], [ sh:prefix "x" ; sh:namespace "http://a/"^^xsd:anyURI ] . ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:sparql [ sh:prefixes ex:H ; ' + _PREFIX_QUERY + " ] ."
    assert not _engine_refuses(same) and "PrefixConflictShape" not in _meta_sources(same)
    # the query names its own holder, so the two ontologies that disagree are not read
    other = ('ex:O1 a owl:Ontology ; sh:declare [ sh:prefix "x" ; sh:namespace "http://a/" ] . ex:O2 a owl:Ontology ; sh:declare [ sh:prefix "x" ; sh:namespace "http://b/" ] . '
             'ex:H sh:declare [ sh:prefix "y" ; sh:namespace "http://c/" ] . ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:sparql [ sh:prefixes ex:H ; ' + _PREFIX_QUERY + " ] .")
    assert not _engine_refuses(other) and "PrefixConflictShape" not in _meta_sources(other)


_CUSTOM_FUNCTIONS = """
ex:Average a sh:NamedParameterExpressionFunction ; sh:parameter ex:AverageOf ; sh:bodyExpression [ shnex:count ( 1 ) ] .
ex:AverageOf a sh:Parameter ; sh:path ex:average ; sh:keyParameter true .
ex:Other a sh:NamedParameterExpressionFunction ; sh:parameter ex:OtherOf ; sh:bodyExpression [ shnex:count ( 2 ) ] .
ex:OtherOf a sh:Parameter ; sh:path ex:other ; sh:keyParameter true .
ex:Twice a sh:ListParameterExpressionFunction ; sh:bodyExpression [ shnex:count ( 3 ) ] .
ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:expression %s .
"""


@pytest.mark.parametrize(
    "bad, good",
    [
        ("[ ex:average ex:x ; ex:other ex:y ]", "[ ex:average ex:x ]"),
        ("[ ex:average ex:x ; ex:Twice ( 1 ) ]", "[ ex:Twice ( 1 ) ]"),
    ],
)
def test_a_node_expression_calls_one_custom_function(bad, good) -> None:
    _rejected_as_the_engine_does("OneCustomFunctionCallShape", _CUSTOM_FUNCTIONS % bad, _CUSTOM_FUNCTIONS % good)


def test_a_custom_function_key_beside_a_built_in_operator_is_read_as_the_operator() -> None:
    body = _CUSTOM_FUNCTIONS % "[ shnex:count ( 1 ) ; ex:average ex:x ]"
    assert not _engine_refuses(body) and "OneCustomFunctionCallShape" not in _meta_sources(body)
