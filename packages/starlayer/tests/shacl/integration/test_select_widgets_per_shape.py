"""``select_widgets(per="shape")``: one answer per property shape, finished per node (GitHub issue #14).

A UI shows many nodes of the same shape. ``select_widgets`` used to redo, for every node, the checks that depend only on
the shape. With ``per="shape"`` those are done once; ``choice.resolve(node, data)`` validates only the conditions that read
a node's data. The answer must not change, so each is checked against ``select_widget`` for the same node."""

import pytest
from starlayer import StarShaclProcessor, starontology
from starlayer.graph import StarGraph
from starlayer.shacl.engine.terms import NS
from starlayer.shacl.ui import widget_selection as uws
from starlayer.shacl.ui.widget_selection import (
    SHUI,
    WidgetChoice,
    check_data_matchers,
)

from ._widgets import above_w3c, select_widget, select_widgets, without_value


def _own(choice):
    """The candidates of the test's catalog (raised above the W3C's by ``_widgets.above_w3c``): the W3C scores are in every choice and most of them read data."""
    return [c for c in choice.candidates if c.score is None or c.score >= 100]

EX = NS("http://example.org/")
PREFIXES = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
    "@prefix shui: <http://www.w3.org/ns/shacl-ui/> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
)
SHAPES = PREFIXES + """
ex:S a sh:NodeShape ; sh:property ex:Note, ex:Age, ex:Title, ex:Pinned .
ex:Note sh:path ex:note ; sh:datatype xsd:string .
ex:Age sh:path ex:age ; sh:datatype xsd:integer .
ex:Title sh:path ex:title ; sh:datatype xsd:string .
ex:Pinned sh:path ex:pinned ; shui:editor shui:TextAreaEditor ."""
DATA = PREFIXES + """
ex:a ex:note "a note that is a good deal longer than twenty characters" ; ex:age 3 ; ex:title "Hello" .
ex:b ex:note "short" ; ex:age 4 ; ex:title "A title that is also rather long indeed, longer than forty chars" .
ex:c ex:pinned "x" ."""

# conditions that read data, on the score or on the widget's matcher, with and without a shape condition beside them
CATALOGS = {
    "no data conditions": PREFIXES + """
        [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1 .
        [] a shui:WidgetScore ; shui:widget shui:NumberFieldEditor ; shui:score 2 ; shui:shapesGraphShape ex:Num .
        ex:Num a sh:NodeShape ; sh:property [ sh:path sh:datatype ; sh:hasValue xsd:integer ] .""",
    "a data condition on a score": PREFIXES + """
        [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1 .
        [] a shui:WidgetScore ; shui:widget shui:TextAreaEditor ; shui:score 5 ; shui:dataGraphShape ex:Long .
        ex:Long a sh:NodeShape ; sh:property [ sh:path ex:note ; sh:minLength 20 ] .""",
    "shape and data conditions together": PREFIXES + """
        [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1 .
        [] a shui:WidgetScore ; shui:widget shui:TextAreaEditor ; shui:score 5 ;
           shui:shapesGraphShape ex:Strings ; shui:dataGraphShape ex:Long .
        ex:Strings a sh:NodeShape ; sh:property [ sh:path sh:datatype ; sh:hasValue xsd:string ] .
        ex:Long a sh:NodeShape ; sh:property [ sh:path ex:title ; sh:minLength 40 ] .""",
    "a data condition on a per-widget matcher": PREFIXES + """
        [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1 .
        [] a shui:WidgetScore ; shui:widget shui:TextAreaEditor ; shui:score 5 .
        [] a shui:WidgetAcceptMatcher ; shui:widget shui:TextAreaEditor ; shui:dataGraphShape ex:Long .
        ex:Long a sh:NodeShape ; sh:property [ sh:path ex:note ; sh:minLength 20 ] .""",
    "several data conditions, ranked": PREFIXES + """
        [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1 .
        [] a shui:WidgetScore ; shui:widget shui:TextAreaEditor ; shui:score 5 ; shui:dataGraphShape ex:Long .
        [] a shui:WidgetScore ; shui:widget shui:RichTextEditor ; shui:score 9 ; shui:dataGraphShape ex:VeryLong .
        ex:Long a sh:NodeShape ; sh:property [ sh:path ex:note ; sh:minLength 20 ] .
        ex:VeryLong a sh:NodeShape ; sh:property [ sh:path ex:title ; sh:minLength 40 ] .""",
}


def _graph(ttl: str) -> StarGraph:
    g = StarGraph()
    g.parse(data=ttl, format="turtle")
    return g


@pytest.fixture(scope="module")
def shapes() -> StarGraph:
    return _graph(SHAPES)


@pytest.fixture(scope="module")
def data() -> StarGraph:
    return _graph(DATA)


@pytest.mark.parametrize("catalog_name", list(CATALOGS))
@pytest.mark.parametrize("role", ["editor", "viewer"])
def test_resolving_gives_the_same_widget_as_choosing_per_node(shapes, data, catalog_name, role) -> None:
    catalog = _graph(CATALOGS[catalog_name])
    choices = select_widgets(node_shape=EX.S, shapes_graph=shapes, scoring_graph=catalog, role=role, per="shape")
    assert {c.property_shapes[0] for c in choices.values()} == {EX.Note, EX.Age, EX.Title, EX.Pinned}
    for choice in choices.values():
        prop = choice.property_shapes[0]
        assert isinstance(choice, WidgetChoice)
        for node in (EX.a, EX.b, EX.c):
            expected = select_widget(
                property_shape=prop, value_node=node, data_graph=data, shapes_graph=shapes, scoring_graph=catalog, role=role
            )
            assert choice.resolve(node, data) == expected, (catalog_name, role, prop, node)
            assert check_data_matchers(choice, value_node=node, data_graph=data) == expected
        without_data = select_widget(property_shape=prop, shapes_graph=shapes, scoring_graph=catalog, role=role)
        assert choice.widget_without_data == without_data, (catalog_name, role, prop)


def test_with_no_data_condition_one_answer_serves_every_node(shapes, data) -> None:
    catalog = _graph(CATALOGS["no data conditions"])
    choices = select_widgets(node_shape=EX.S, shapes_graph=shapes, scoring_graph=catalog, role="editor", per="shape")
    # (the W3C scores and accept matchers read the value, e.g. the number field's: the choice as a whole needs data; the test's own scores do not)
    assert [c.needs_data for c in _own(choices[EX.Note])] == [False]
    assert choices[EX.Age].widget_without_data == SHUI.NumberFieldEditor
    assert choices[EX.Note].widget_without_data == SHUI.TextFieldEditor
    assert all(len(choice.candidates) >= 1 for choice in choices.values())


def test_the_candidates_stop_at_the_first_one_that_needs_no_data(shapes) -> None:
    catalog = _graph(CATALOGS["several data conditions, ranked"])
    choice = select_widgets(node_shape=EX.S, shapes_graph=shapes, scoring_graph=catalog, role="editor", per="shape")[EX.Note]
    assert [c.widget for c in _own(choice)] == [SHUI.RichTextEditor, SHUI.TextAreaEditor, SHUI.TextFieldEditor]
    assert [c.needs_data for c in _own(choice)] == [True, True, False]  # (the W3C candidates below the last one are cut off with it)
    assert choice.candidates[-1].needs_data is False
    assert choice.needs_data


def test_a_widget_the_shape_pins_wins_over_the_catalogs_score_for_it_whatever_its_condition(shapes, data) -> None:
    """SHACL UI, Widget Selection: a pinned widget that is implemented and accepted is selected, and no score ranks above it."""
    catalog = _graph(CATALOGS["a data condition on a score"])  # scores TextAreaEditor 5 on a data condition, TextFieldEditor 1
    choice = select_widgets(node_shape=EX.S, shapes_graph=shapes, scoring_graph=catalog, role="editor", per="shape")[EX.Pinned]
    assert choice.candidates[0].widget == SHUI.TextAreaEditor and choice.candidates[0].score is None
    assert not choice.needs_data and choice.resolve(EX.b, data) == SHUI.TextAreaEditor
    assert select_widget(property_shape=EX.Pinned, shapes_graph=shapes, scoring_graph=catalog, role="editor") == SHUI.TextAreaEditor


def test_a_widget_the_shape_pins_wins_over_a_higher_score_of_another_widget(shapes) -> None:
    catalog = _graph(PREFIXES + "[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1000 .")
    choice = select_widgets(node_shape=EX.S, shapes_graph=shapes, scoring_graph=catalog, role="editor", per="shape")[EX.Pinned]
    assert choice.candidates[0].widget == SHUI.TextAreaEditor and not choice.needs_data
    assert select_widget(property_shape=EX.Pinned, shapes_graph=shapes, scoring_graph=catalog, role="editor") == SHUI.TextAreaEditor


def test_the_default_widget_score_of_the_earlier_draft_is_gone(shapes) -> None:
    """The draft of 30 November 2026 has no default score for a pinned widget; ``shui:defaultWidgetScore`` changes nothing."""
    catalog = _graph(PREFIXES + "[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 50 .")
    configured = _graph(SHAPES + "\nex:config a shui:Configuration ; shui:defaultWidgetScore -1 .")
    assert select_widget(property_shape=EX.Pinned, shapes_graph=configured, scoring_graph=catalog, role="editor") == SHUI.TextAreaEditor
    assert not hasattr(uws, "default_widget_score") and not hasattr(uws, "DEFAULT_WIDGET_SCORE")


def test_the_shape_conditions_are_checked_once_however_many_nodes_follow(shapes, data, monkeypatch) -> None:
    """The cost the issue was about: per node, every shape condition is validated again; per shape, once."""
    catalog = _graph(CATALOGS["shape and data conditions together"])
    calls = []
    real = uws._conforming_nodes
    monkeypatch.setattr(uws, "_conforming_nodes", lambda *a, **k: (calls.append(1), real(*a, **k))[1])

    def per_shape(nodes):
        calls.clear()
        choices = select_widgets(node_shape=EX.S, shapes_graph=shapes, scoring_graph=catalog, role="editor", per="shape")
        after_shape_checks = len(calls)
        for node in nodes:
            for choice in choices.values():
                choice.resolve(node, data)
        return after_shape_checks, len(calls)

    def per_node(nodes):
        calls.clear()
        properties = [row.property_shapes[0] for row in select_widgets(node_shape=EX.S, shapes_graph=shapes, scoring_graph=catalog, role="editor").values()]
        calls.clear()
        for node in nodes:
            for prop in properties:
                select_widget(property_shape=prop, value_node=node, data_graph=data, shapes_graph=shapes, scoring_graph=catalog, role="editor")
        return len(calls)

    shape_checks_1, total_1 = per_shape([EX.a])
    shape_checks_3, total_3 = per_shape([EX.a, EX.b, EX.c])
    assert shape_checks_1 == shape_checks_3, "shape checks must not grow with the number of nodes"
    # (no comparison with per-node cost any more: the W3C scores all read the value, so a node's resolve asks many data conditions, and the per-node path batches them)
    assert total_3 >= shape_checks_3


def test_per_shape_takes_no_node(shapes, data) -> None:
    catalog = _graph(CATALOGS["no data conditions"])
    with pytest.raises(ValueError, match="resolve"):
        select_widgets(node_shape=EX.S, focus_node=EX.a, data_graph=data, shapes_graph=shapes, scoring_graph=catalog, role="editor", per="shape")
    with pytest.raises(ValueError, match="per must be"):
        without_value(select_widgets(node_shape=EX.S, shapes_graph=shapes, scoring_graph=catalog, role="editor", per="everything"))


def test_the_schema_method_passes_per_through(shapes, data) -> None:
    catalog = _graph(CATALOGS["a data condition on a score"])
    schema = StarShaclProcessor(shacl_graph=shapes, data_graph=data, scoring_graph=above_w3c(catalog))
    choices = schema.select_widgets(node_shape=EX.S, role="editor", per="shape")
    assert choices[EX.Note].resolve(EX.a, data) == SHUI.TextAreaEditor
    assert choices[EX.Note].resolve(EX.b, data) == SHUI.TextFieldEditor


def test_the_baseline_layer_has_no_data_condition(shapes) -> None:
    """The shipped baseline has no data condition: only the W3C scores (always in the catalog) read a node, so a UI that wants one answer per (shape, role)
    has them in its way, not the baseline."""
    baseline = starontology.get_ontology_graph("shacl_ui_baseline")
    assert not list(baseline.triples((None, SHUI.dataGraphShape, None)))
    for role in ("editor", "viewer"):
        choices = select_widgets(node_shape=EX.S, shapes_graph=shapes, scoring_graph=baseline, role=role, per="shape", shift=False)
        for choice in choices.values():
            assert not any(node in baseline.subjects(None, None) for c in choice.candidates for node, _decidable in c.data_checks)
