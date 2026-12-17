"""``explain_widgets``: the widgets that matched, in the order selection tries them, and what happened to each, consistent with ``select_widget``."""

import pyoxigraph as ox
import pytest
from starlayer.graph import StarGraph
from starlayer.shacl import WidgetTrace
from starlayer.shacl.engine.terms import NS

EX = NS("http://example.org/")
SHUI = NS("http://www.w3.org/ns/shacl-ui/")
PREFIXES = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
    "@prefix shui: <http://www.w3.org/ns/shacl-ui/> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
)
from ._widgets import explain_widgets, select_widget

SHAPES = PREFIXES + """
ex:S a sh:NodeShape ; sh:property ex:Note, ex:Age, ex:Pinned .
ex:Note sh:path ex:note ; sh:datatype xsd:string .
ex:Age sh:path ex:age ; sh:datatype xsd:integer .
ex:Pinned sh:path ex:pinned ; shui:editor shui:TextAreaEditor ."""
DATA = PREFIXES + """
ex:a ex:note "a note that is a good deal longer than twenty characters" ; ex:age 3 .
ex:b ex:note "short" ; ex:age 4 ."""
SCORING = PREFIXES + """
[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1 .
[] a shui:WidgetScore ; shui:widget shui:NumberFieldEditor ; shui:score 2 ; shui:shapesGraphShape ex:Num .
[] a shui:WidgetScore ; shui:widget shui:TextAreaEditor ; shui:score 5 ; shui:dataGraphShape ex:Long .
ex:Num a sh:NodeShape ; sh:property [ sh:path sh:datatype ; sh:hasValue xsd:integer ] .
ex:Long a sh:NodeShape ; sh:minLength 20 ."""
LONG = ox.Literal("a note that is a good deal longer than twenty characters")
SHORT = ox.Literal("short")


def _graph(ttl):
    g = StarGraph()
    g.parse(data=ttl, format="turtle")
    return g


@pytest.fixture(scope="module")
def graphs():
    return _graph(SHAPES), _graph(SCORING), _graph(DATA)


def _trace(graphs, shape, **kw):
    shapes, scoring, data = graphs
    return explain_widgets(property_shape=shape, shapes_graph=shapes, scoring_graph=scoring, role="editor", **kw)


def _own(trace):
    """The candidates of the test's own catalog: its scores are raised above the W3C's (see ``_widgets.above_w3c``), which are in every trace too."""
    return [c for c in trace.candidates if c.score is None or c.score >= 100]


def _by_widget(trace):
    return {c.widget: c for c in trace.candidates}


def test_only_the_widgets_that_matched_are_listed_and_the_ones_below_the_winner_stay_matched(graphs):
    trace = _trace(graphs, EX.Age)
    assert isinstance(trace, WidgetTrace) and trace.property_shapes == (EX.Age,) and trace.role == "editor" and trace.value_node is None
    # the text area's only condition reads data, so with no value it does not match and is not listed
    assert [(c.widget, c.score, c.outcome) for c in _own(trace)] == [
        (SHUI.NumberFieldEditor, 102, "selected"), (SHUI.TextFieldEditor, 101, "matched"),
    ]
    assert trace.selected == SHUI.NumberFieldEditor
    assert len(trace.candidates) > 2  # the W3C scores are candidates too, below the test's
    # a matched widget below the winner was never tried by its accept matcher or the implemented list: only its score condition ran
    assert [(c.rule_type, c.holds) for c in _own(trace)[1].conditions] == [(SHUI.WidgetScore, True)] and _own(trace)[1].stopped_at is None


def test_a_widget_whose_score_condition_fails_is_not_listed(graphs):
    trace = _trace(graphs, EX.Note)
    assert [(c.widget, c.outcome) for c in _own(trace)] == [(SHUI.TextFieldEditor, "selected")]
    assert [c.widget for c in _trace(graphs, EX.Age).candidates][0] == SHUI.NumberFieldEditor
    selected = _trace(graphs, EX.Age).candidates[0]
    (condition,) = [c for c in selected.conditions if c.rule_type == SHUI.WidgetScore]  # (the W3C accept matcher of the widget is the other)
    assert condition.shape == EX.Num and condition.shape_holds is True and condition.holds is True


def test_a_data_condition_matches_only_a_value_that_conforms(graphs):
    _, _, data = graphs
    long = _trace(graphs, EX.Note, value_node=LONG, data_graph=data)
    assert long.value_node == LONG and long.selected == SHUI.TextAreaEditor
    assert [(c.widget, c.outcome) for c in _own(long)] == [(SHUI.TextAreaEditor, "selected"), (SHUI.TextFieldEditor, "matched")]
    assert long.candidates[0].conditions[0].data_holds is True
    short = _trace(graphs, EX.Note, value_node=SHORT, data_graph=data)
    assert [(c.widget, c.outcome) for c in _own(short)] == [(SHUI.TextFieldEditor, "selected")]


def test_a_widget_the_shape_pins_comes_first_and_no_score_ranks_above_it(graphs):
    trace = _trace(graphs, EX.Pinned)
    assert trace.named == (SHUI.TextAreaEditor,)
    assert [(c.widget, c.pinned, c.outcome) for c in trace.candidates] == [
        (SHUI.TextAreaEditor, True, "selected"), (SHUI.TextFieldEditor, False, "matched"),
    ]
    assert trace.candidates[0].score is None
    shapes, scoring, _ = graphs
    bare = explain_widgets(property_shape=EX.Pinned, shapes_graph=shapes, scoring_graph=_graph(PREFIXES), role="editor")
    assert [(c.widget, c.score, c.pinned, c.outcome) for c in bare.candidates] == [(SHUI.TextAreaEditor, None, True, "selected")]
    assert not hasattr(trace, "default_score")


def test_a_pinned_widget_an_accept_matcher_rejects_falls_through_to_the_scores(graphs):
    shapes, _, _ = graphs
    scoring = _graph(SCORING + """
        [] a shui:WidgetAcceptMatcher ; shui:widget shui:TextAreaEditor ; shui:shapesGraphShape ex:Num .""")
    trace = explain_widgets(property_shape=EX.Pinned, shapes_graph=shapes, scoring_graph=scoring, role="editor")
    pinned = trace.candidates[0]
    assert pinned.pinned and pinned.outcome == "rejected" and pinned.stopped_at == "accept"
    assert [c.rule_type for c in pinned.conditions] == [SHUI.WidgetAcceptMatcher] and pinned.conditions[0].holds is False
    assert [(c.widget, c.outcome) for c in trace.candidates[1:]] == [(SHUI.TextFieldEditor, "selected")]
    assert trace.selected == SHUI.TextFieldEditor == select_widget(property_shape=EX.Pinned, shapes_graph=shapes, scoring_graph=scoring, role="editor")


def test_an_accept_matcher_with_only_a_data_condition_accepts_without_a_value(graphs):
    shapes, _, data = graphs
    scoring = _graph(PREFIXES + """
        [] a shui:WidgetAcceptMatcher ; shui:widget shui:TextAreaEditor ; shui:dataGraphShape ex:Long .
        ex:Long a sh:NodeShape ; sh:minLength 20 .""")
    pinned = explain_widgets(property_shape=EX.Pinned, shapes_graph=shapes, scoring_graph=scoring, role="editor").candidates[0]
    assert pinned.outcome == "selected" and pinned.conditions[0].rule_type == SHUI.WidgetAcceptMatcher and pinned.conditions[0].holds is True
    short = explain_widgets(property_shape=EX.Pinned, shapes_graph=shapes, scoring_graph=scoring, role="editor", value_node=SHORT, data_graph=data)
    assert short.candidates[0].outcome == "rejected" and short.candidates[0].conditions[0].data_holds is False


def test_a_widget_the_application_does_not_implement_is_not_implemented(graphs):
    trace = _trace(graphs, EX.Pinned, implemented=[SHUI.TextFieldEditor])
    assert [(c.widget, c.pinned, c.outcome, c.stopped_at) for c in trace.candidates] == [
        (SHUI.TextAreaEditor, True, "unimplemented", "implemented"), (SHUI.TextFieldEditor, False, "selected", None),
    ]
    assert trace.selected == SHUI.TextFieldEditor


def test_widget_shows_only_that_widget_and_a_widget_that_did_not_match_says_why(graphs):
    trace = _trace(graphs, EX.Age, widget=SHUI.TextFieldEditor)
    assert [(c.widget, c.outcome) for c in trace.candidates] == [(SHUI.TextFieldEditor, "matched")]
    assert _trace(graphs, EX.Age, widget=SHUI.TextFieldEditor.value).candidates == trace.candidates
    (missed,) = _trace(graphs, EX.Note, widget=SHUI.NumberFieldEditor).candidates
    assert missed.outcome == "not matched" and missed.stopped_at == "matcher" and missed.conditions[0].shape_holds is False
    assert _trace(graphs, EX.Note, widget=SHUI.SubClassEditor).candidates == (), "a widget the catalog does not score (the W3C scores none for it) is not a candidate"


@pytest.mark.parametrize("shape", [EX.Note, EX.Age, EX.Pinned])
@pytest.mark.parametrize("value", [None, LONG, SHORT])
@pytest.mark.parametrize("implemented", [None, [SHUI.TextFieldEditor], [SHUI.NumberFieldEditor, SHUI.TextAreaEditor]])
def test_the_selected_candidate_is_what_select_widget_picks(graphs, shape, value, implemented):
    shapes, scoring, data = graphs
    given = {"value_node": value, "data_graph": data} if value is not None else {}
    chosen = select_widget(property_shape=shape, shapes_graph=shapes, scoring_graph=scoring, role="editor", implemented=implemented, **given)
    trace = _trace(graphs, shape, implemented=implemented, **given)
    assert trace.selected == chosen
    assert [c.outcome for c in trace.candidates].count("selected") == (0 if chosen is None else 1)


def test_the_viewer_role_and_errors(graphs):
    shapes, scoring, _ = graphs
    assert explain_widgets(property_shape=EX.Age, shapes_graph=shapes, scoring_graph=scoring, role="viewer").role == "viewer"
    with pytest.raises(ValueError, match="role"):
        explain_widgets(property_shape=EX.Age, shapes_graph=shapes, scoring_graph=scoring, role="reader")
    with pytest.raises(ValueError, match="not a subject"):
        explain_widgets(node_shape=EX.Missing, path=EX.age, shapes_graph=shapes, scoring_graph=scoring, role="editor")
    with pytest.raises(ValueError, match="data_graph"):
        explain_widgets(property_shape=EX.Note, shapes_graph=shapes, scoring_graph=scoring, role="editor", value_node=SHORT)
