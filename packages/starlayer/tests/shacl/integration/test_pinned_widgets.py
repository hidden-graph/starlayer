"""SHACL UI, Widget Selection (draft of 30 November 2026): a shape pins a widget with ``shui:editor`` / ``shui:viewer``.

A pinned widget that the application implements and the Accept Function accepts is selected, and no score ranks above it. One that is not
implemented, or not accepted, is not used and selection falls back to the scoring system as if nothing were pinned."""

import pytest
from starlayer.graph import StarGraph
from starlayer.shacl.engine.terms import NS

from ._widgets import above_w3c, explain_widgets, scored_by, select_widget, select_widgets, without_value

EX = NS("http://example.org/")
SHUI = NS("http://www.w3.org/ns/shacl-ui/")
PREFIXES = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
    "@prefix shui: <http://www.w3.org/ns/shacl-ui/> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
)
SHAPES = PREFIXES + """
ex:S a sh:NodeShape ; sh:property ex:Note .
ex:Note sh:path ex:note ; sh:datatype xsd:string ; shui:editor shui:TextAreaEditor ."""
DATA = PREFIXES + """
ex:long ex:note "a note that is a good deal longer than twenty characters" .
ex:short ex:note "short" ."""
SCORES = PREFIXES + """
[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1 .
[] a shui:WidgetScore ; shui:widget shui:TextFieldWithLangEditor ; shui:score 99 ."""
LONG = PREFIXES + "ex:Long a sh:NodeShape ; sh:property [ sh:path ex:note ; sh:minLength 20 ] ."
NOT_A_NUMBER = PREFIXES + "ex:Num a sh:NodeShape ; sh:property [ sh:path sh:datatype ; sh:hasValue xsd:integer ] ."


def _graph(ttl):
    g = StarGraph()
    g.parse(data=ttl, format="turtle")
    return g


@pytest.fixture(scope="module")
def shapes():
    return _graph(SHAPES)


@pytest.fixture(scope="module")
def data():
    return _graph(DATA)


def _select(shapes, scoring, **kw):
    return select_widget(property_shape=EX.Note, shapes_graph=shapes, scoring_graph=_graph(scoring), role="editor", **kw)


def test_a_pinned_widget_wins_over_every_score(shapes):
    assert _select(shapes, SCORES) == SHUI.TextAreaEditor
    assert select_widget(property_shape=EX.Note, shapes_graph=shapes, role="editor") == SHUI.TextAreaEditor, "no catalog: the pinned widget"


def test_a_pinned_widget_the_shape_condition_of_its_matcher_rejects_falls_back_to_the_scores(shapes):
    matcher = NOT_A_NUMBER + "[] a shui:WidgetAcceptMatcher ; shui:widget shui:TextAreaEditor ; shui:shapesGraphShape ex:Num ."
    assert _select(shapes, SCORES + matcher) == SHUI.TextFieldWithLangEditor, "rejected: the highest score decides"
    accepted = PREFIXES + "ex:Str a sh:NodeShape ; sh:property [ sh:path sh:datatype ; sh:hasValue xsd:string ] ." \
        "[] a shui:WidgetAcceptMatcher ; shui:widget shui:TextAreaEditor ; shui:shapesGraphShape ex:Str ."
    assert _select(shapes, SCORES + accepted) == SHUI.TextAreaEditor


def test_the_data_condition_of_a_pinned_widgets_matcher_decides_for_each_node(shapes, data):
    matcher = LONG + "[] a shui:WidgetAcceptMatcher ; shui:widget shui:TextAreaEditor ; shui:dataGraphShape ex:Long ."
    scoring = SCORES + matcher
    assert _select(shapes, scoring, value_node=EX.long, data_graph=data) == SHUI.TextAreaEditor
    assert _select(shapes, scoring, value_node=EX.short, data_graph=data) == SHUI.TextFieldWithLangEditor
    assert _select(shapes, scoring) == SHUI.TextAreaEditor, "no focus node: a matcher with only a data condition accepts"


def test_a_pinned_widget_the_application_does_not_implement_is_listed_and_the_scores_decide(shapes):
    result = select_widgets(property_shape=EX.Note, shapes_graph=shapes, scoring_graph=_graph(SCORES), role="editor",
                            implemented=[SHUI.TextFieldEditor, SHUI.TextFieldWithLangEditor])
    assert result[EX.Note].default_widget == SHUI.TextFieldWithLangEditor
    assert result.unimplemented_pinned == (SHUI.TextAreaEditor,)
    assert scored_by(_graph(SCORES), result.unimplemented) == ()


def test_nothing_implemented_lists_the_pinned_widget_apart_from_the_scored_ones(shapes):
    result = select_widgets(property_shape=EX.Note, shapes_graph=shapes, scoring_graph=_graph(SCORES), role="editor", implemented=[SHUI.IRIEditor])
    assert result[EX.Note].default_widget is None
    assert result.unimplemented_pinned == (SHUI.TextAreaEditor,)
    assert scored_by(_graph(SCORES), result.unimplemented) == (SHUI.TextFieldEditor, SHUI.TextFieldWithLangEditor)  # (the W3C widgets it also scores are unimplemented too)


def test_a_pinned_widget_with_a_data_condition_is_decided_for_each_node(shapes, data):
    scoring = _graph(SCORES + LONG + "[] a shui:WidgetAcceptMatcher ; shui:widget shui:TextAreaEditor ; shui:dataGraphShape ex:Long .")
    from starlayer.shacl.ui import widget_selection as uws

    side = uws._shape_side(shapes, uws._catalog(scoring))
    choice = side.field((EX.Note,), shapes, "editor", None, side.batch(shapes, EX.S)).choice
    assert choice.needs_data and choice.candidates[0].widget == SHUI.TextAreaEditor and choice.candidates[0].score is None
    assert choice.widget_without_data == SHUI.TextAreaEditor
    for node in (EX.long, EX.short):
        for _ in range(2):  # (the second call reads what the first one kept)
            field = select_widgets(node_shape=EX.S, focus_node=node, data_graph=data, shapes_graph=shapes, scoring_graph=scoring, role="editor")[EX.Note]
            assert field.default_widget == SHUI.TextAreaEditor
            values = {v: choice.resolve(v, data) for v in data.objects(node, EX.note)}
            assert all(field.widget_for(v).widget == w for v, w in values.items())


def test_the_trace_agrees_with_the_choice(shapes):
    trace = explain_widgets(property_shape=EX.Note, shapes_graph=shapes, scoring_graph=_graph(SCORES), role="editor")
    assert [(c.widget, c.pinned) for c in trace.candidates][0] == (SHUI.TextAreaEditor, True)
    assert next(c.widget for c in trace.candidates if c.outcome != "rejected") == _select(shapes, SCORES)


def test_the_processor_method_passes_implemented_through(shapes):
    from starlayer.shacl import StarShacl

    processor = StarShacl(shapes, scoring_graph=above_w3c(_graph(SCORES)))
    processor.implemented = [SHUI.TextFieldEditor]
    result = processor.select_widgets(node_shape=EX.S, role="editor")
    assert without_value(result)[EX.Note] == SHUI.TextFieldEditor
    assert result.unimplemented_pinned == (SHUI.TextAreaEditor,)
    assert scored_by(_graph(SCORES), result.unimplemented) == (SHUI.TextFieldWithLangEditor,)
