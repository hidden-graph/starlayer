"""``select_widgets(implemented=)``: a widget the application does not implement is never selected, and the application is
told in ``_own(result.unimplemented)`` / ``result.unimplemented_pinned`` (SHACL UI, Scoring System: "An implementation MUST NOT select or offer a widget that it does not implement. When a widget that the
implementation does not implement matches, or when no widget matches, the implementation MUST report this to the application.")"""

import pyoxigraph as ox
import pytest
from starlayer.graph import StarGraph
from starlayer.shacl.engine.terms import NS
from starlayer.shacl.ui import widget_selection as _library
from starlayer.shacl.ui.widget_selection import (
    EVERY_WIDGET,
    SHUI,
)

from ._widgets import above_w3c, select_widget, select_widgets, without_value

EX = NS("http://example.org/")
PREFIXES = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
    "@prefix shui: <http://www.w3.org/ns/shacl-ui/> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
)
SHAPES = PREFIXES + "ex:S a sh:NodeShape ; sh:property ex:Note . ex:Note sh:path ex:note ; sh:datatype xsd:string ."
DATA = PREFIXES + 'ex:a ex:note "a note that is a good deal longer than twenty characters" . ex:b ex:note "short" .'
SCORES = PREFIXES + """
    [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1 .
    [] a shui:WidgetScore ; shui:widget shui:TextAreaEditor ; shui:score 5 .
    [] a shui:WidgetScore ; shui:widget shui:RichTextEditor ; shui:score 9 ."""
SCORES_DATA_DEPENDENT = PREFIXES + """
    [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1 .
    [] a shui:WidgetScore ; shui:widget shui:SubClassEditor ; shui:score 5 ; shui:dataGraphShape ex:Long .
    ex:Long a sh:NodeShape ; sh:property [ sh:path ex:note ; sh:minLength 20 ] ."""

SUB_CLASS = SHUI.SubClassEditor  # the W3C scores no value for it, so only these tests' data conditions decide whether it matches
TEXT_FIELD = SHUI.TextFieldEditor
TEXT_AREA = SHUI.TextAreaEditor
RICH_TEXT = SHUI.RichTextEditor


def _own(unimplemented):
    """The unimplemented widgets these tests' catalogs score: the W3C scores are always in the catalog, so the list holds the W3C widgets that match too."""
    return tuple(w for w in unimplemented if w in (TEXT_FIELD, TEXT_AREA, RICH_TEXT))


def _g(ttl):
    g = StarGraph()
    g.parse(data=ttl, format="turtle")
    return g


@pytest.fixture
def graphs():
    return {"shapes_graph": _g(SHAPES), "scoring_graph": _g(SCORES)}


def test_without_implemented_nothing_changes_and_nothing_is_listed(graphs):
    assert select_widget(property_shape=EX.Note, role="editor", **graphs) == RICH_TEXT
    result = select_widgets(property_shape=EX.Note, role="editor", **graphs)
    assert _own(result.unimplemented) == () and result.unimplemented_pinned == ()


def test_an_unimplemented_widget_is_not_selected_and_the_next_ranked_one_is(graphs):
    got = select_widget(property_shape=EX.Note, role="editor", implemented=[TEXT_FIELD, TEXT_AREA], **graphs)
    assert got == TEXT_AREA


def test_every_matching_unimplemented_widget_is_listed_in_iri_order(graphs):
    result = select_widgets(property_shape=EX.Note, role="editor", implemented=[TEXT_FIELD], **graphs)
    assert result[EX.Note].default_widget == TEXT_FIELD
    assert _own(result.unimplemented) == (RICH_TEXT, TEXT_AREA)  # sorted by IRI, not by score


def test_a_matching_unimplemented_widget_ranked_below_the_winner_is_listed_too(graphs):
    result = select_widgets(property_shape=EX.Note, role="editor", implemented=[RICH_TEXT], **graphs)
    assert result[EX.Note].default_widget == RICH_TEXT
    assert _own(result.unimplemented) == (TEXT_AREA, TEXT_FIELD)


def test_nothing_implemented_selects_nothing_and_lists_what_matched(graphs):
    for nothing in ([], None):
        result = select_widgets(property_shape=EX.Note, role="editor", implemented=nothing, **graphs)
        assert result[EX.Note].default_widget is None
        assert _own(result.unimplemented) == (RICH_TEXT, TEXT_AREA, TEXT_FIELD)


def test_no_matching_widget_has_none_and_an_empty_list_when_every_widget_is_implemented():
    result = select_widgets(property_shape=EX.Note, role="editor", shapes_graph=_g(SHAPES), scoring_graph=_g(PREFIXES))
    assert result[EX.Note].default_widget == TEXT_FIELD  # not None: an empty layer leaves the W3C scores, which give a string property the text field
    assert _own(result.unimplemented) == ()


def test_a_widget_the_shape_pins_is_listed_apart_and_is_not_exempt():
    shapes = _g(SHAPES + " ex:Note shui:editor shui:TextAreaEditor .")
    result = select_widgets(property_shape=EX.Note, role="editor", shapes_graph=shapes, scoring_graph=_g(SCORES), implemented=[TEXT_FIELD])
    assert result[EX.Note].default_widget == TEXT_FIELD
    assert result.unimplemented_pinned == (TEXT_AREA,)
    assert TEXT_AREA in _own(result.unimplemented)  # it is also a score of the catalog, and matches there


def test_the_accept_matcher_is_not_run_for_the_list():
    scores = SCORES + """
        shui:RichTextEditor a shui:Widget .
        [] a shui:WidgetAcceptMatcher ; shui:widget shui:RichTextEditor ; shui:shapesGraphShape ex:Never .
        ex:Never a sh:NodeShape ; sh:property [ sh:path sh:path ; sh:hasValue ex:neverThere ] ."""
    result = select_widgets(property_shape=EX.Note, role="editor", shapes_graph=_g(SHAPES), scoring_graph=_g(scores), implemented=[TEXT_FIELD])
    assert RICH_TEXT in _own(result.unimplemented)  # refused by its accept matcher, still matched by its score
    assert result[EX.Note].default_widget == TEXT_FIELD


def test_iris_may_be_given_as_strings(graphs):
    got = select_widget(property_shape=EX.Note, role="editor", implemented=[TEXT_FIELD.value], **graphs)
    assert got == TEXT_FIELD


def test_a_node_shape_lists_per_property(graphs):
    result = select_widgets(node_shape=EX.S, role="editor", implemented=[TEXT_AREA], **graphs)
    assert without_value(result) == {EX.Note: TEXT_AREA}
    assert _own(result.unimplemented) == (RICH_TEXT, TEXT_FIELD)


SCORES_ON_VALUE = PREFIXES + """
    [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1 .
    [] a shui:WidgetScore ; shui:widget shui:SubClassEditor ; shui:score 5 ; shui:dataGraphShape ex:LongText .
    ex:LongText a sh:NodeShape ; sh:minLength 20 ."""


def test_a_data_condition_counts_only_when_some_value_meets_it():
    data = _g(DATA)
    common = dict(role="editor", shapes_graph=_g(SHAPES), scoring_graph=_g(SCORES_ON_VALUE), implemented=[TEXT_FIELD])
    # ex:a has a long note, ex:b a short one: the text area matches only for ex:a
    assert SUB_CLASS in select_widgets(property_shape=EX.Note, focus_node=EX.a, data_graph=data, **common).unimplemented
    assert SUB_CLASS not in select_widgets(property_shape=EX.Note, focus_node=EX.b, data_graph=data, **common).unimplemented
    # without a value the data condition cannot be decided: the widget may match, so it is listed
    assert SUB_CLASS in select_widgets(property_shape=EX.Note, **common).unimplemented


def test_the_kept_part_lists_the_widgets_that_may_match_and_each_node_is_decided():
    data = _g(DATA)
    common = dict(node_shape=EX.S, role="editor", shapes_graph=_g(SHAPES), scoring_graph=_g(SCORES_DATA_DEPENDENT), implemented=[TEXT_FIELD])
    assert SUB_CLASS in select_widgets(**common).unimplemented
    for _ in range(2):  # (the second round reads what the first one kept)
        for node in (EX.b, EX.a):
            result = select_widgets(focus_node=node, data_graph=data, **common)
            assert result[EX.Note].widget_for(next(iter(data.objects(node, EX.note)))).widget == TEXT_FIELD  # the long note would get the sub class editor, which is not implemented
    on_value = {**common, "scoring_graph": _g(SCORES_ON_VALUE)}  # (a condition that reads the value itself)
    for _ in range(2):
        assert SUB_CLASS in select_widgets(focus_node=EX.a, data_graph=data, **on_value).unimplemented
        assert SUB_CLASS not in select_widgets(focus_node=EX.b, data_graph=data, **on_value).unimplemented


def test_a_value_gets_no_widget_when_nothing_implemented_matches():
    field = select_widgets(node_shape=EX.S, role="editor", property_shape=EX.Note, shapes_graph=_g(SHAPES), scoring_graph=_g(SCORES_DATA_DEPENDENT),
                           implemented=[], focus_node=EX.a, data_graph=_g(DATA))[EX.Note]
    assert field.default_widget is None and all(widget is None for widget in field.value_widgets.values())


def test_a_processor_binds_implemented_and_a_call_overrides_it() -> None:
    from starlayer.shacl import StarShacl

    bound = StarShacl(_g(SHAPES), scoring_graph=above_w3c(_g(SCORES)), implemented=[TEXT_FIELD, TEXT_AREA])
    unbound = StarShacl(_g(SHAPES), scoring_graph=above_w3c(_g(SCORES)))
    ask = {"node_shape": EX.S, "role": "editor"}
    prop = {"node_shape": EX.S, "property_shape": EX.Note, "role": "editor"}

    def one(processor, **kw):
        return processor.select_widgets(**prop, **kw)[EX.Note].default_widget

    # given at construction: used by every widget call without being passed again
    assert one(bound) == TEXT_AREA
    assert without_value(bound.select_widgets(**ask)) == {EX.Note: TEXT_AREA}
    assert bound.explain_widgets(**prop).selected == TEXT_AREA
    assert _own(bound.select_widgets(**prop).unimplemented) == (RICH_TEXT,)
    # not given anywhere: the application implements every widget
    assert one(unbound) == RICH_TEXT
    # a call's value replaces the constructor's; EVERY_WIDGET says every widget, None and an empty list say none
    assert one(bound.copy(implemented=EVERY_WIDGET)) == RICH_TEXT
    assert one(bound.copy(implemented=[TEXT_FIELD])) == TEXT_FIELD
    assert one(bound.copy(implemented=[])) is None
    assert one(bound.copy(implemented=None)) is None
    with pytest.raises(TypeError, match="implemented"):
        one(bound, implemented=[TEXT_FIELD])  # a call takes none
    assert one(bound) == TEXT_AREA  # the processor is unchanged
    assert one(StarShacl(_g(SHAPES), scoring_graph=above_w3c(_g(SCORES)), implemented=None)) is None


def test_none_and_an_empty_list_both_mean_nothing_is_implemented() -> None:
    shapes, scores = _g(SHAPES), _g(SCORES)
    common = dict(property_shape=EX.Note, shapes_graph=shapes, scoring_graph=scores, role="editor")
    assert select_widget(**common) == RICH_TEXT  # not given: every widget
    assert select_widget(implemented=None, **common) is None
    assert select_widget(implemented=[], **common) is None


def test_a_field_needs_a_node_shape_and_the_value_rules(graphs):
    with pytest.raises(ValueError, match="give a node_shape"):
        select_widgets(role="editor", **graphs)
    with pytest.raises(ValueError, match="give a node_shape"):
        _library.select_widgets(property_shape=EX.Note, role="editor", **graphs)  # a property shape is a field of a node shape, not of itself
    with pytest.raises(ValueError, match="path or property_shape"):
        select_widgets(node_shape=EX.S, value_node=EX.a, data_graph=_g(DATA), role="editor", **graphs)
    with pytest.raises(ValueError, match="not both"):
        select_widgets(property_shape=EX.Note, focus_node=EX.a, value_node=EX.a, data_graph=_g(DATA), role="editor", **graphs)
    with pytest.raises(ValueError, match="data_graph"):
        select_widgets(property_shape=EX.Note, value_node=EX.a, role="editor", **graphs)


def test_a_value_that_is_not_in_the_data_is_answered_and_has_an_entry_when_its_widget_differs():
    row = select_widgets(
        property_shape=EX.Note, value_node=ox.Literal("a note that is a good deal longer than twenty characters"), data_graph=_g(DATA),
        role="editor", shapes_graph=_g(SHAPES), scoring_graph=_g(SCORES_DATA_DEPENDENT.replace("SubClassEditor", "TextAreaEditor")),
    )[EX.Note]
    assert row.multi is None
    assert row.default_widget == TEXT_FIELD
    assert row.value_dependence == "differs"
    assert row.value_widgets == {ox.Literal("a note that is a good deal longer than twenty characters"): TEXT_AREA}
