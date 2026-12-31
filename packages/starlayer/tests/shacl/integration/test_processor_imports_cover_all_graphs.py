"""The processor's ``imports_loader`` / ``follow_imports`` read the ``owl:imports`` of every graph it holds that can import: the shapes graph, the
``scoring_graph`` and the ``meta_shapes_extra`` graphs (the data graph keeps its own loader, the ontology the ``StarEntailment``'s)."""

import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError, ShapeError
from starlayer.graph import StarGraph, StarLoader
from starlayer.shacl import StarShacl, explain_widgets, select_widgets, validate

PRE = ("@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://example.org/> . @prefix owl: <http://www.w3.org/2002/07/owl#> . "
       "@prefix shui: <http://www.w3.org/ns/shacl-ui/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n")
LIB = "http://example.org/lib/"
NODE, NAME = ox.NamedNode("http://example.org/P"), ox.NamedNode("http://example.org/name")
TEXT_AREA = ox.NamedNode("http://www.w3.org/ns/shacl-ui/TextAreaEditor")


def graph(body: str) -> StarGraph:
    return StarGraph().parse(data=PRE + body, format="turtle")


@pytest.fixture
def loader(tmp_path):
    (tmp_path / "scores.ttl").write_text(
        PRE + "<http://example.org/lib/scores> a owl:Ontology .\n[] a shui:WidgetScore ; shui:widget shui:TextAreaEditor ; shui:score 1000 .\n")
    (tmp_path / "rule.ttl").write_text(
        PRE + "<http://example.org/lib/rule> a owl:Ontology .\n"
        "[] a sh:NodeShape ; sh:targetClass sh:NodeShape ; sh:property [ sh:path rdfs:label ; sh:minCount 1 ] .\n")
    return StarLoader(base={LIB: tmp_path})


@pytest.fixture
def shapes():
    return graph("ex:P a sh:NodeShape ; sh:property [ sh:path ex:name ] .")


@pytest.fixture
def scoring():
    return graph("<http://example.org/sc> owl:imports <http://example.org/lib/scores> .")


@pytest.fixture
def extra():
    return graph("<http://example.org/extra> owl:imports <http://example.org/lib/rule> .")


def default_widget(selection):
    return next(iter(selection.values())).default_widget


# the scoring graph -------------------------------------------------------------------------------------------------


def test_scoring_graph_import_without_a_loader_raises(shapes, scoring) -> None:
    with pytest.raises(ExecutionError, check=lambda e: e.kind == "import" and ox.NamedNode(LIB + "scores") in e.unresolved):
        StarShacl(source=shapes, scoring_graph=scoring).select_widgets(node_shape=NODE, role="editor")


def test_scoring_graph_import_is_read_with_the_processors_loader(shapes, scoring, loader) -> None:
    scoring.imports_loader = StarLoader()  # the graph's own loader is not read
    processor = StarShacl(source=shapes, scoring_graph=scoring, imports_loader=loader)
    assert default_widget(processor.select_widgets(node_shape=NODE, role="editor")) == TEXT_AREA
    trace = processor.explain_widgets(node_shape=NODE, path=NAME, role="editor")
    assert any(c.widget == TEXT_AREA for c in trace.candidates)


def test_scoring_graph_import_is_not_read_when_the_processor_does_not_follow(shapes, scoring) -> None:
    processor = StarShacl(source=shapes, scoring_graph=scoring, follow_imports=False)
    assert default_widget(processor.select_widgets(node_shape=NODE, role="editor")) != TEXT_AREA
    processor.explain_widgets(node_shape=NODE, path=NAME, role="editor")  # nothing raised


def test_module_functions_apply_the_loader_to_the_scoring_graph(shapes, scoring, loader) -> None:
    with pytest.raises(ExecutionError, check=lambda e: e.kind == "import"):
        explain_widgets(node_shape=NODE, path=NAME, shacl_graph=shapes, scoring_graph=scoring, role="editor")
    kwargs = dict(node_shape=NODE, shacl_graph=shapes, scoring_graph=scoring, role="editor")
    assert default_widget(select_widgets(**kwargs, imports_loader=loader)) == TEXT_AREA
    trace = explain_widgets(node_shape=NODE, path=NAME, shacl_graph=shapes, scoring_graph=scoring, role="editor", imports_loader=loader)
    assert any(c.widget == TEXT_AREA for c in trace.candidates)
    select_widgets(**kwargs, follow_imports=False)


# meta_shapes_extra ---------------------------------------------------------------------------------------------------


def test_meta_extra_import_without_a_loader_raises(shapes, extra) -> None:
    with pytest.raises(ExecutionError, check=lambda e: e.kind == "import" and ox.NamedNode(LIB + "rule") in e.unresolved):
        StarShacl(source=shapes, meta_shacl=True, meta_shapes_extra=[extra], imports_loader=StarLoader()).validate(graph("ex:a ex:b ex:c ."))
    processor = StarShacl(source=shapes, meta_shacl=True, meta_shapes_extra=[extra])  # no loader: a call may bring one, as for the shapes graph
    with pytest.raises(ExecutionError, check=lambda e: e.kind == "import"):
        processor.validate(graph("ex:a ex:b ex:c ."))
    assert [p.kind for p in processor.check().problems] == ["imports"]


def test_meta_extra_import_is_read_with_the_processors_loader(shapes, extra, loader) -> None:
    data = graph("ex:a ex:b ex:c .")
    with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):  # the imported shape wants an rdfs:label on every node shape
        StarShacl(source=shapes, meta_shacl=True, meta_shapes_extra=[extra], imports_loader=loader)
    with pytest.raises(ExecutionError, check=lambda e: e.kind == "import"):
        validate(data_graph=data, shacl_graph=shapes, meta_shacl=True, meta_shapes_extra=[extra])
    with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
        validate(data_graph=data, shacl_graph=shapes, meta_shacl=True, meta_shapes_extra=[extra], imports_loader=loader)


def test_meta_extra_import_is_not_read_when_the_processor_does_not_follow(shapes, extra) -> None:
    processor = StarShacl(source=shapes, meta_shacl=True, meta_shapes_extra=[extra], follow_imports=False)
    assert processor.validate(graph("ex:a ex:b ex:c .")).conforms
    assert validate(data_graph=graph("ex:a ex:b ex:c ."), shacl_graph=shapes, meta_shacl=True, meta_shapes_extra=[extra], follow_imports=False).conforms


def test_refresh_imports_asks_the_loader_again_for_the_other_graphs(shapes, scoring, loader, tmp_path) -> None:
    processor = StarShacl(source=shapes, scoring_graph=scoring, imports_loader=loader)
    assert default_widget(processor.select_widgets(node_shape=NODE, role="editor")) == TEXT_AREA
    (tmp_path / "scores.ttl").write_text(PRE + "<http://example.org/lib/scores> a owl:Ontology .\n")
    processor.refresh_imports()
    assert default_widget(processor.select_widgets(node_shape=NODE, role="editor")) != TEXT_AREA


# check() and build_form() read the scoring graph's imports as select_widgets() does ----------------------------------


def test_check_reports_an_unresolved_scoring_graph_import_as_an_imports_problem(shapes, scoring, loader) -> None:
    problems = StarShacl(source=shapes, scoring_graph=scoring).check().problems
    assert [p.kind for p in problems] == ["imports"] and LIB + "scores" in problems[0].message
    assert StarShacl(source=shapes, scoring_graph=scoring, imports_loader=loader).check().ok
    assert StarShacl(source=shapes, scoring_graph=scoring, follow_imports=False).check().ok
    assert StarShacl(source=shapes, scoring_graph=scoring).check().ok is False


def test_build_form_reads_the_scoring_graph_imports_with_the_processors_settings(shapes, scoring, loader) -> None:
    from starlayer.shacl import build_form

    def widget(form):
        return form.field(NAME).default_widget if hasattr(form, "field") else next(f for f in form.fields if f.path_term == NAME).default_widget

    with pytest.raises(ExecutionError, check=lambda e: e.kind == "import" and ox.NamedNode(LIB + "scores") in e.unresolved):
        StarShacl(source=shapes, scoring_graph=scoring).build_form(NODE)
    with pytest.raises(ExecutionError, check=lambda e: e.kind == "import"):
        build_form(node_shape=NODE, shacl_graph=shapes, scoring_graph=scoring)
    assert widget(StarShacl(source=shapes, scoring_graph=scoring, imports_loader=loader).build_form(NODE)) == TEXT_AREA
    assert widget(build_form(node_shape=NODE, shacl_graph=shapes, scoring_graph=scoring, imports_loader=loader)) == TEXT_AREA
    assert widget(StarShacl(source=shapes, scoring_graph=scoring, follow_imports=False).build_form(NODE)) != TEXT_AREA
    assert widget(build_form(node_shape=NODE, shacl_graph=shapes, scoring_graph=scoring, follow_imports=False)) != TEXT_AREA
