"""``StarShacl.check()``: says whether the shapes graph holds together without validating any data, and returns the problems as a ``Check``."""

from __future__ import annotations

import pytest

from starlayer.errors import ExecutionError, ShapeError
from starlayer.graph import StarGraph
from starlayer.shacl import StarShacl
from starlayer.sparql import Check
from tests.support.loaders import FakeLoader

P = "@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . @prefix owl: <http://www.w3.org/2002/07/owl#> . "
GOOD = P + "ex:S a sh:NodeShape ; sh:targetClass ex:C ; sh:property [ sh:path ex:p ; sh:minCount 1 ] ."
BAD_COUNT = P + 'ex:S2 a sh:NodeShape ; sh:property [ sh:path ex:q ; sh:minCount "many" ] .'
BAD_META = P + "ex:S3 a sh:NodeShape ; sh:property [ sh:minCount 1 ] ."  # a property shape with no sh:path
IMPORTING = P + "<http://e/o> a owl:Ontology ; owl:imports <http://nowhere/x> . ex:S a sh:NodeShape ; sh:targetClass ex:C ."


def graph(text):
    return StarGraph().parse(data=text, format="turtle")


def raises_for_shapes(shapes, **options):
    """Whether making a processor on these shapes and validating raises something about the shapes."""
    try:
        StarShacl(shapes, **options).validate(StarGraph())
    except (ShapeError, ExecutionError):
        return True
    return False


def test_a_good_shapes_graph_is_ok():
    result = StarShacl(graph(GOOD)).check()
    assert isinstance(result, Check) and result.form == "SHAPES" and result.ok and result.problems == ()


def test_an_empty_shapes_graph_is_ok():
    result = StarShacl(graph("")).check()
    assert result.ok and result.form == "SHAPES"


def test_a_shape_made_malformed_after_construction_is_a_compile_problem_not_an_exception():
    shapes = graph(GOOD)
    processor = StarShacl(shapes)
    shapes.parse(data=BAD_COUNT, format="turtle")
    result = processor.check()
    assert not result.ok and [p.kind for p in result.problems] == ["compile"] and "minCount" in result.problems[0].message
    assert result.problems[0].severity == "error"
    with pytest.raises(ShapeError):
        processor.validate(StarGraph())


def test_a_failing_meta_check_is_a_meta_problem_for_each_result():
    shapes = graph(GOOD)
    processor = StarShacl(shapes, meta_shacl=True)
    shapes.parse(data=BAD_META, format="turtle")
    result = processor.check()
    assert not result.ok and result.problems and {p.kind for p in result.problems} == {"meta"}
    with pytest.raises(ShapeError) as caught:
        processor.validate(StarGraph())
    assert caught.value.kind == "meta" and len(result.problems) == len(caught.value.problems)


def test_the_meta_check_runs_only_when_meta_shacl_says_so():
    shapes = graph(GOOD)
    processor = StarShacl(shapes)
    shapes.parse(data=BAD_META, format="turtle")
    assert all(p.kind != "meta" for p in processor.check().problems)  # a property shape without sh:path is found by compile when meta_shacl is off


def test_an_unresolved_import_is_an_imports_problem_and_validate_raises_it_too():
    processor = StarShacl(graph(IMPORTING))  # no loader: construction defers the import to the first validate()
    result = processor.check()
    assert not result.ok and [p.kind for p in result.problems] == ["imports"]
    with pytest.raises(ExecutionError) as caught:
        processor.validate(StarGraph())
    assert caught.value.kind == "import"


def test_an_import_the_loader_cannot_supply_is_a_problem_and_one_it_supplies_is_not():
    shapes = graph(IMPORTING)
    missing = FakeLoader(lambda iri: None)
    with pytest.raises(ExecutionError):
        StarShacl(shapes, imports_loader=missing)  # a loader that cannot supply it fails at construction, as before
    supplied = FakeLoader(lambda iri: graph(P + "<http://nowhere/x> a owl:Ontology ."))
    assert StarShacl(shapes, imports_loader=supplied).check().ok


def test_follow_imports_false_leaves_the_import_out():
    assert StarShacl(graph(IMPORTING), follow_imports=False).check().ok


def test_check_agrees_with_whether_validate_raises():
    for text, options in [(GOOD, {}), (IMPORTING, {}), (IMPORTING, {"follow_imports": False}), (GOOD, {"meta_shacl": True})]:
        shapes = graph(text)
        assert StarShacl(shapes, **options).check().ok is (not raises_for_shapes(shapes, **options))


def test_check_never_validates_data_and_takes_no_data_graph():
    processor = StarShacl(graph(GOOD))
    data = graph(P + "ex:a a ex:C .")  # a node that violates ex:S; check() cannot be given it
    assert processor.check().ok
    with pytest.raises(TypeError):
        processor.check(data)
    with pytest.raises(TypeError, match="data_graph"):
        processor.check(data_graph=data)


def test_check_changes_nothing_on_the_processor():
    shapes = graph(GOOD)
    processor = StarShacl(shapes, abort_on_first=True)
    before = processor.to_dict()
    processor.check()
    assert processor.to_dict() == before and processor == processor.copy()
