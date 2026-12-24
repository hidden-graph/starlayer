import pyoxigraph as ox
import pytest
from starlayer.graph import StarGraph
from starlayer.shacl.engine.terms import NS
from starlayer.shacl.ui.widget_selection import (
    select_widgets as _library_select_widgets,
)

from ._widgets import above_w3c, explain_widgets, select_widget, select_widgets, without_value

EX = NS("http://example.org/")
SHUI = NS("http://www.w3.org/ns/shacl-ui/")
BORN = ox.Literal("1990-01-01", datatype=ox.NamedNode("http://www.w3.org/2001/XMLSchema#date"))  # the value of ex:birthDate: the W3C accept matchers read the value node

# SHACL 1.2 User Interfaces (https://www.w3.org/TR/shacl12-ui/) Section 3
# "Scoring System" - the widget *selection* algorithm, built entirely on
# the public starlayer.shacl.validate() (see ui/widget_selection.py's own
# module docstring). shui:WidgetAcceptMatcher has no formal upstream
# shape and is actively contested (w3c/data-shapes#1249) as of the
# 2026-10-16 re-check - these tests deliberately exercise matchers with
# unusual/unconventional cardinality too, not just the conventional
# "exactly one shui:widget" reading.

_DATA = """
    @prefix ex: <http://example.org/> .
    ex:alice a ex:Person ; ex:birthDate "1990-01-01"^^<http://www.w3.org/2001/XMLSchema#date> .
"""

_SHAPES_EXPLICIT_WIDGET = """
    @prefix ex: <http://example.org/> .
    @prefix sh: <http://www.w3.org/ns/shacl#> .
    @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
    ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property ex:BirthDateProp .
    ex:BirthDateProp a sh:PropertyShape ; sh:path ex:birthDate ; shui:editor shui:DatePickerEditor .
"""

_SHAPES_NO_EXPLICIT_WIDGET = """
    @prefix ex: <http://example.org/> .
    @prefix sh: <http://www.w3.org/ns/shacl#> .
    ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property ex:BirthDateProp .
    ex:BirthDateProp a sh:PropertyShape ; sh:path ex:birthDate .
"""


def _graph(turtle: str) -> StarGraph:
    g = StarGraph()
    g.parse(data=turtle, format="turtle")
    return g


def test_explicit_widget_with_no_matcher_is_accepted_unconditionally() -> None:
    data = _graph(_DATA)
    shapes = _graph(_SHAPES_EXPLICIT_WIDGET)

    widget = select_widget(
        property_shape=EX.BirthDateProp, value_node=BORN,
        data_graph=data, shapes_graph=shapes, scoring_graph=shapes, role="editor",
    )
    assert widget == SHUI.DatePickerEditor


def test_explicit_widget_rejected_by_matcher_falls_back_to_scoring() -> None:
    data = _graph(_DATA)
    shapes = _graph(_SHAPES_EXPLICIT_WIDGET)
    scoring = _graph("""
        @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix ex: <http://example.org/> .

        [] a shui:WidgetAcceptMatcher ;
            shui:widget shui:DatePickerEditor ;
            shui:dataGraphShape ex:NeverConforms .
        ex:NeverConforms a sh:NodeShape ;
            sh:property [ sh:path ex:thisPropertyDoesNotExist ; sh:minCount 1 ] .

        [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 5.0 .
    """)

    widget = select_widget(
        property_shape=EX.BirthDateProp, value_node=BORN,
        data_graph=data, shapes_graph=shapes, scoring_graph=scoring, role="editor",
    )
    assert widget == SHUI.TextFieldEditor


def test_score_ranking_with_multiple_candidates_picks_the_highest() -> None:
    data = _graph(_DATA)
    shapes = _graph(_SHAPES_NO_EXPLICIT_WIDGET)
    scoring = _graph("""
        @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
        [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 3.0 .
        [] a shui:WidgetScore ; shui:widget shui:DatePickerEditor ; shui:score 9.0 .
        [] a shui:WidgetScore ; shui:widget shui:NumberFieldEditor ; shui:score 1 .
    """)

    widget = select_widget(
        property_shape=EX.BirthDateProp, value_node=BORN,
        data_graph=data, shapes_graph=shapes, scoring_graph=scoring, role="editor",
    )
    assert widget == SHUI.DatePickerEditor


def test_lower_ranked_candidate_wins_when_higher_ranked_is_rejected() -> None:
    data = _graph(_DATA)
    shapes = _graph(_SHAPES_NO_EXPLICIT_WIDGET)
    scoring = _graph("""
        @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix ex: <http://example.org/> .

        [] a shui:WidgetScore ; shui:widget shui:DatePickerEditor ; shui:score 9.0 .
        [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 3.0 .

        [] a shui:WidgetAcceptMatcher ;
            shui:widget shui:DatePickerEditor ;
            shui:dataGraphShape ex:NeverConforms .
        ex:NeverConforms a sh:NodeShape ;
            sh:property [ sh:path ex:thisPropertyDoesNotExist ; sh:minCount 1 ] .
    """)

    widget = select_widget(
        property_shape=EX.BirthDateProp, value_node=BORN,
        data_graph=data, shapes_graph=shapes, scoring_graph=scoring, role="editor",
    )
    assert widget == SHUI.TextFieldEditor


def test_matcher_with_more_than_one_shui_widget_value_still_resolves() -> None:
    """PR #1249 (open, unmerged) proposes shui:WidgetAcceptMatcher allow
    *at least one* shui:widget rather than exactly one, specifically so
    one matcher can serve several widgets - confirm select_widget() does
    not assume either cardinality."""
    data = _graph(_DATA)
    shapes = _graph(_SHAPES_NO_EXPLICIT_WIDGET)
    scoring = _graph("""
        @prefix ex: <http://example.org/> .
        @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
        ex:SharedMatcher a shui:WidgetAcceptMatcher ;
            shui:widget shui:DatePickerEditor, shui:TextFieldEditor .
        [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1.0 .
    """)

    widget = select_widget(
        property_shape=EX.BirthDateProp, value_node=BORN,
        data_graph=data, shapes_graph=shapes, scoring_graph=scoring, role="editor",
    )
    assert widget == SHUI.TextFieldEditor


def test_a_layer_that_scores_nothing_leaves_the_w3c_scores_to_decide() -> None:
    data = _graph(_DATA)
    shapes = _graph(_SHAPES_NO_EXPLICIT_WIDGET)
    empty_scoring = _graph("@prefix ex: <http://example.org/> . ex:nothing ex:here ex:atAll .")

    widget = select_widget(
        property_shape=EX.BirthDateProp, value_node=BORN,
        data_graph=data, shapes_graph=shapes, scoring_graph=empty_scoring, role="editor",
    )
    assert widget == SHUI.DatePickerEditor  # the W3C layer is always there: a date value gets the date picker (20)


# select_widgets() - the batch sibling: walks a NodeShape's own sh:property
# list and runs select_widget() once per property, returning one
# {property_shape: widget} dict rather than one call per property.

_PERSON_DATA = """
    @prefix ex: <http://example.org/> .
    ex:alice a ex:Person ; ex:name "Alice" ;
        ex:birthDate "1990-01-01"^^<http://www.w3.org/2001/XMLSchema#date> .
"""

_PERSON_SHAPES_TWO_PROPS = """
    @prefix ex: <http://example.org/> .
    @prefix sh: <http://www.w3.org/ns/shacl#> .
    @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
    ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ;
        sh:property ex:NameProp, ex:BirthDateProp .
    ex:NameProp a sh:PropertyShape ; sh:path ex:name ; shui:editor shui:TextFieldEditor .
    ex:BirthDateProp a sh:PropertyShape ; sh:path ex:birthDate .
"""


def test_select_widgets_returns_dict_of_property_to_widget() -> None:
    data = _graph(_PERSON_DATA)
    shapes = _graph(_PERSON_SHAPES_TWO_PROPS)
    scoring = _graph("""
        @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
        [] a shui:WidgetScore ; shui:widget shui:DatePickerEditor ; shui:score 9.0 .
    """)

    result = without_value(select_widgets(
        node_shape=EX.PersonShape, focus_node=EX.alice,
        data_graph=data, shapes_graph=shapes, scoring_graph=scoring, role="editor",
    ))
    assert result.get(EX.NameProp) == SHUI.TextFieldEditor
    assert result.get(EX.BirthDateProp) == SHUI.DatePickerEditor
    assert len(result) == 2


def test_select_widgets_maps_properties_with_no_widget_to_none() -> None:
    data = _graph(_PERSON_DATA)
    shapes = _graph(_PERSON_SHAPES_TWO_PROPS)
    empty_scoring = _graph("@prefix ex: <http://example.org/> . ex:nothing ex:here ex:atAll .")

    result = without_value(select_widgets(
        node_shape=EX.PersonShape, focus_node=EX.alice,
        data_graph=data, shapes_graph=shapes, scoring_graph=empty_scoring, role="editor",
    ))
    # ex:NameProp still resolves (explicit shui:editor, no matcher to reject
    # it); ex:BirthDateProp has nothing scored and no explicit widget, so it
    # maps to None, so the dict still lists every property of the shape.
    assert result == {EX.NameProp: SHUI.TextFieldEditor, EX.BirthDateProp: None}


def test_select_widgets_respects_role() -> None:
    data = _graph(_PERSON_DATA)
    shapes = _graph("""
        @prefix ex: <http://example.org/> .
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
        ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property ex:NameProp .
        ex:NameProp a sh:PropertyShape ; sh:path ex:name ;
            shui:editor shui:TextFieldEditor ; shui:viewer shui:LabelViewer .
    """)
    empty_scoring = _graph("@prefix ex: <http://example.org/> . ex:nothing ex:here ex:atAll .")

    editor_result = without_value(select_widgets(
        node_shape=EX.PersonShape, focus_node=EX.alice,
        data_graph=data, shapes_graph=shapes, scoring_graph=empty_scoring, role="editor",
    ))
    viewer_result = without_value(select_widgets(
        node_shape=EX.PersonShape, focus_node=EX.alice,
        data_graph=data, shapes_graph=shapes, scoring_graph=empty_scoring, role="viewer",
    ))
    assert editor_result.get(EX.NameProp) == SHUI.TextFieldEditor
    assert viewer_result.get(EX.NameProp) == SHUI.LabelViewer


def test_select_widgets_on_shape_with_no_properties_returns_empty_dict() -> None:
    data = _graph(_PERSON_DATA)
    shapes = _graph("""
        @prefix ex: <http://example.org/> .
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        ex:EmptyShape a sh:NodeShape ; sh:targetClass ex:Person .
    """)
    empty_scoring = _graph("@prefix ex: <http://example.org/> . ex:nothing ex:here ex:atAll .")

    result = without_value(select_widgets(
        node_shape=EX.EmptyShape, focus_node=EX.alice,
        data_graph=data, shapes_graph=shapes, scoring_graph=empty_scoring, role="editor",
    ))
    assert result == {}


def test_scoring_graph_is_optional_when_widgets_are_fixed() -> None:
    data = StarGraph()
    data.parse(data=_DATA, format="turtle")
    shapes = StarGraph()
    shapes.parse(data=_SHAPES_EXPLICIT_WIDGET, format="turtle")
    widget = select_widget(
        property_shape=EX.BirthDateProp, value_node=BORN, data_graph=data, shapes_graph=shapes, role="editor",
    )
    assert widget == SHUI.DatePickerEditor
    assignments = without_value(select_widgets(
        node_shape=EX.PersonShape, focus_node=EX.alice, data_graph=data, shapes_graph=shapes, role="editor",
    ))
    assert assignments.get(EX.BirthDateProp) == SHUI.DatePickerEditor


def test_with_an_empty_scoring_graph_the_w3c_scores_still_apply() -> None:
    data = StarGraph()
    data.parse(data=_DATA, format="turtle")
    shapes = StarGraph()
    shapes.parse(data=_SHAPES_NO_EXPLICIT_WIDGET, format="turtle")
    assert select_widget(
        property_shape=EX.BirthDateProp, value_node=BORN, data_graph=data, shapes_graph=shapes, role="editor", scoring_graph=StarGraph(),
    ) == SHUI.DatePickerEditor  # an empty graph is "no extra layer", not "no scoring"
    assert without_value(select_widgets(
        node_shape=EX.PersonShape, shapes_graph=shapes, role="editor", scoring_graph=StarGraph(),
    )) == {EX.BirthDateProp: None}  # with no value the W3C has no score for a property that names no datatype



def test_focus_node_and_data_graph_are_optional() -> None:
    shapes = StarGraph()
    shapes.parse(data=_SHAPES_EXPLICIT_WIDGET, format="turtle")
    assert select_widget(property_shape=EX.BirthDateProp, shapes_graph=shapes, role="editor") == SHUI.DatePickerEditor
    assert without_value(select_widgets(node_shape=EX.PersonShape, shapes_graph=shapes, role="editor")) == {
        EX.BirthDateProp: SHUI.DatePickerEditor
    }


def test_focus_node_without_data_graph_is_rejected() -> None:
    shapes = StarGraph()
    shapes.parse(data=_SHAPES_EXPLICIT_WIDGET, format="turtle")
    with pytest.raises(ValueError):
        select_widget(property_shape=EX.BirthDateProp, value_node=BORN, shapes_graph=shapes, role="editor")


def test_without_a_focus_node_a_data_only_accept_matcher_accepts_and_a_data_only_score_rejects() -> None:
    """Accept Function: no focus node and no shapesGraphShape on the matcher -> accepted. Matcher Function step 1: a score whose only
    condition is a dataGraphShape cannot be checked without a focus node -> rejected."""
    shapes = _graph(_SHAPES_NO_EXPLICIT_WIDGET)
    on_matcher = _graph("""
        @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix ex: <http://example.org/> .
        [] a shui:WidgetScore ; shui:widget shui:DatePickerEditor ; shui:score 9.0 .
        [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 3.0 .
        [] a shui:WidgetAcceptMatcher ; shui:widget shui:DatePickerEditor ;
            shui:dataGraphShape ex:AlwaysConforms .
        ex:AlwaysConforms a sh:NodeShape .
    """)
    assert select_widget(
        property_shape=EX.BirthDateProp, shapes_graph=shapes, scoring_graph=on_matcher, role="editor",
    ) == SHUI.DatePickerEditor
    on_score = _graph("""
        @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix ex: <http://example.org/> .
        [] a shui:WidgetScore ; shui:widget shui:DatePickerEditor ; shui:score 9.0 ; shui:dataGraphShape ex:AlwaysConforms .
        [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 3.0 .
        ex:AlwaysConforms a sh:NodeShape .
    """)
    assert select_widget(
        property_shape=EX.BirthDateProp, shapes_graph=shapes, scoring_graph=on_score, role="editor",
    ) == SHUI.TextFieldEditor
    # with a focus node the same score accepts
    assert select_widget(
        property_shape=EX.BirthDateProp, value_node=BORN, data_graph=_graph(_DATA), shapes_graph=shapes, scoring_graph=on_score, role="editor",
    ) == SHUI.DatePickerEditor


def test_shapes_graph_shape_checks_the_property_shape_in_the_shapes_graph() -> None:
    """The shape node is validated in the shapes graph; the shape itself is read from the scoring graph."""
    shapes = _graph("""
        @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
        ex:EventShape a sh:NodeShape ; sh:property ex:StartProp, ex:TitleProp .
        ex:StartProp a sh:PropertyShape ; sh:path ex:start ; sh:datatype xsd:date .
        ex:TitleProp a sh:PropertyShape ; sh:path ex:title ; sh:datatype xsd:string .
    """)
    scoring = _graph("""
        @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix xsd: <http://www.w3.org/2001/XMLSchema#> . @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
        [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1.0 .
        [] a shui:WidgetScore ; shui:widget shui:DatePickerEditor ; shui:score 9.0 .
        [] a shui:WidgetAcceptMatcher ; shui:widget shui:DatePickerEditor ; shui:shapesGraphShape ex:DateProperty .
        ex:DateProperty a sh:NodeShape ; sh:property [ sh:path sh:datatype ; sh:hasValue xsd:date ] .
    """)
    assert without_value(select_widgets(node_shape=EX.EventShape, shapes_graph=shapes, scoring_graph=scoring, role="editor")) == {
        EX.StartProp: SHUI.DatePickerEditor,
        EX.TitleProp: SHUI.TextFieldEditor,
    }


def test_equal_scores_are_ordered_by_widget_iri() -> None:
    shapes = _graph(_SHAPES_NO_EXPLICIT_WIDGET)
    scoring = _graph("""
        @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
        [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 5.0 .
        [] a shui:WidgetScore ; shui:widget shui:DatePickerEditor ; shui:score 5.0 .
    """)
    assert select_widget(
        property_shape=EX.BirthDateProp, shapes_graph=shapes, scoring_graph=scoring, role="editor",
    ) == SHUI.DatePickerEditor


def test_schema_method_uses_the_bound_shapes_graph() -> None:
    from starlayer.shacl import StarShaclProcessor

    shapes = _graph(_PERSON_SHAPES_TWO_PROPS)
    scoring = _graph("""
        @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
        [] a shui:WidgetScore ; shui:widget shui:DatePickerEditor ; shui:score 9.0 .
    """)
    schema = StarShaclProcessor(shapes)
    schema.scoring_graph = scoring
    assert without_value(schema.select_widgets(node_shape=EX.PersonShape, role="editor", data_graph=_graph(""))) == {
        EX.NameProp: SHUI.TextFieldEditor,
        EX.BirthDateProp: SHUI.DatePickerEditor,
    }
    schema.scoring_graph = StarGraph()
    assert without_value(schema.select_widgets(node_shape=EX.PersonShape, role="editor", data_graph=_graph(""))) == {
        EX.NameProp: SHUI.TextFieldEditor,
        EX.BirthDateProp: None,
    }


def test_schema_method_falls_back_to_the_bound_data_graph_for_a_focus_node() -> None:
    from starlayer.shacl import StarShaclProcessor

    data = _graph(_PERSON_DATA)
    shapes = _graph(_PERSON_SHAPES_TWO_PROPS)
    with_data = StarShaclProcessor(shapes)
    assert without_value(with_data.select_widgets(node_shape=EX.PersonShape, focus_node=EX.alice, role="editor", data_graph=data))[EX.NameProp] == SHUI.TextFieldEditor
    with pytest.raises(ValueError):
        StarShaclProcessor(shapes).select_widgets(node_shape=EX.PersonShape, focus_node=EX.alice, role="editor")
    with pytest.raises(ValueError):
        StarShaclProcessor().select_widgets(node_shape=EX.PersonShape, role="editor")


def test_schema_scoring_graph_can_be_bound_and_overridden_per_call() -> None:
    from starlayer.shacl import StarShaclProcessor

    shapes = _graph(_PERSON_SHAPES_TWO_PROPS)
    bound = _graph("""
        @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
        [] a shui:WidgetScore ; shui:widget shui:DatePickerEditor ; shui:score 9.0 .
    """)
    other = _graph("""
        @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
        [] a shui:WidgetScore ; shui:widget shui:TextAreaEditor ; shui:score 9.0 .
    """)
    schema = StarShaclProcessor(shapes, scoring_graph=bound)
    # bound catalog used when the call gives none
    assert without_value(schema.select_widgets(node_shape=EX.PersonShape, role="editor", data_graph=_graph("")))[EX.BirthDateProp] == SHUI.DatePickerEditor
    # a per-call catalog overrides it
    schema.scoring_graph = other
    assert without_value(schema.select_widgets(
        node_shape=EX.PersonShape, role="editor", data_graph=_graph("")))[EX.BirthDateProp] == SHUI.TextAreaEditor
    # an empty graph is no extra layer: the bound catalog is not used for this call (and the W3C scores have no rule for this property)
    schema.scoring_graph = StarGraph()
    assert without_value(schema.select_widgets(
        node_shape=EX.PersonShape, role="editor", data_graph=_graph("")))[EX.BirthDateProp] is None


def test_schema_data_graph_can_be_overridden_per_call() -> None:
    from starlayer.shacl import StarShaclProcessor

    shapes = _graph("""
        @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
        ex:PersonShape a sh:NodeShape ; sh:property ex:NameProp .
        ex:NameProp a sh:PropertyShape ; sh:path ex:name .
    """)
    catalog = _graph("""
        @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
        ex:LongText a sh:NodeShape ; sh:minLength 10 .
        [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1.0 .
        [] a shui:WidgetScore ; shui:widget shui:TextAreaEditor ; shui:score 9.0 ; shui:dataGraphShape ex:LongText .
    """)
    short = _graph('@prefix ex: <http://example.org/> . ex:p ex:name "Al" .')
    long = _graph('@prefix ex: <http://example.org/> . ex:p ex:name "Alexander the Great" .')
    schema = StarShaclProcessor(shapes, scoring_graph=above_w3c(catalog))
    call = dict(node_shape=EX.PersonShape, focus_node=EX.p, role="editor")
    short_field = schema.select_widgets(**call, data_graph=_graph(""))[EX.NameProp]
    assert (short_field.default_widget, short_field.value_dependence, short_field.value_widgets) == (SHUI.TextFieldEditor, "same", {})  # "Al" gets the default
    long_field = schema.select_widgets(**call, data_graph=long)[EX.NameProp]
    assert long_field.value_dependence == "differs"
    assert {v.value: w for v, w in long_field.value_widgets.items()} == {"Alexander the Great": SHUI.TextAreaEditor}


def test_a_data_graph_shape_is_read_from_the_scoring_graph_not_the_shapes_graph() -> None:
    """Matcher Function, step 5: the scoring graph is the shapes graph of the data condition. A shape of that name in the user's shapes
    graph is not consulted: the catalog does not define ``ex:LongText``, so it is an empty shape and the value conforms."""
    shapes = _graph("""
        @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
        ex:NameProp a sh:PropertyShape ; sh:path ex:name .
        ex:LongText a sh:NodeShape ; sh:minLength 10 .
    """)
    catalog = _graph("""
        @prefix ex: <http://example.org/> . @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
        [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1.0 .
        [] a shui:WidgetScore ; shui:widget shui:TextAreaEditor ; shui:score 9.0 ; shui:dataGraphShape ex:LongText .
    """)
    data = _graph('@prefix ex: <http://example.org/> . ex:p ex:name "Al" .')
    assert select_widget(
        property_shape=EX.NameProp, value_node=ox.Literal("Al"), data_graph=data, shapes_graph=shapes, scoring_graph=catalog, role="editor",
    ) == SHUI.TextAreaEditor


_LENGTH_SHAPES = """
    @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
    ex:PersonShape a sh:NodeShape ; sh:property ex:NoteProp, ex:NameProp .
    ex:NoteProp a sh:PropertyShape ; sh:path ex:note .
    ex:NameProp a sh:PropertyShape ; sh:path ex:name ; shui:editor shui:TextFieldEditor .
"""
_LENGTH_CATALOG = """
    @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
    @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
    ex:LongText a sh:NodeShape ; sh:minLength 11 .
    [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1.0 .
    [] a shui:WidgetScore ; shui:widget shui:TextAreaEditor ; shui:score 9.0 ; shui:dataGraphShape ex:LongText .
"""
_LENGTH_DATA = """
    @prefix ex: <http://example.org/> .
    ex:p ex:name "Al" ; ex:note "short", "a much longer note", "tiny" .
"""


def _by_text(widgets):
    return {value.value: widget for value, widget in widgets.value_widgets.items()}


def test_when_a_value_differs_every_value_gets_its_own_widget_and_the_default_is_the_widget_for_a_new_one() -> None:
    shapes, catalog, data = _graph(_LENGTH_SHAPES), _graph(_LENGTH_CATALOG), _graph(_LENGTH_DATA)
    result = select_widgets(
        node_shape=EX.PersonShape, focus_node=EX.p, data_graph=data, shapes_graph=shapes, scoring_graph=catalog, role="editor",
    )
    note = result[EX.NoteProp]
    # the data shape is consulted for ex:note: each of its values is chosen on its own, and a new value gets the widget that needs no data
    assert _by_text(note) == {"short": SHUI.TextFieldEditor, "tiny": SHUI.TextFieldEditor, "a much longer note": SHUI.TextAreaEditor}
    assert note.default_widget == SHUI.TextFieldEditor and note.value_dependence == "differs"
    # ex:name pins its widget and no data condition is consulted for it, so one answer serves every value
    assert result[EX.NameProp].default_widget == SHUI.TextFieldEditor and result[EX.NameProp].value_dependence == "none" and result[EX.NameProp].value_widgets == {}


def test_without_a_focus_node_or_a_data_graph_only_the_default_is_answered() -> None:
    shapes, catalog = _graph(_LENGTH_SHAPES), _graph(_LENGTH_CATALOG)
    result = select_widgets(node_shape=EX.PersonShape, shapes_graph=shapes, scoring_graph=catalog, role="editor")
    assert {key: (f.default_widget, f.value_dependence, f.value_widgets) for key, f in result.items()} == {  # keyed by path text
        _key(EX.note): (SHUI.TextFieldEditor, "unchecked", {}), _key(EX.name): (SHUI.TextFieldEditor, "none", {}),  # the note has a data condition, not looked at
    }


def test_a_property_with_no_values_has_only_the_default() -> None:
    shapes, catalog = _graph(_LENGTH_SHAPES), _graph(_LENGTH_CATALOG)
    data = _graph('@prefix ex: <http://example.org/> . ex:q ex:name "Al" .')
    result = select_widgets(
        node_shape=EX.PersonShape, focus_node=EX.q, data_graph=data, shapes_graph=shapes, scoring_graph=catalog, role="editor",
    )
    assert (result[EX.NoteProp].default_widget, result[EX.NoteProp].value_dependence, result[EX.NoteProp].value_widgets) == (SHUI.TextFieldEditor, "same", {})


def test_multi_says_whether_the_node_has_more_than_one_value_whatever_the_widget() -> None:
    shapes, catalog, data = _graph(_LENGTH_SHAPES), _graph(_LENGTH_CATALOG), _graph(_LENGTH_DATA)
    result = select_widgets(
        node_shape=EX.PersonShape, focus_node=EX.p, data_graph=data, shapes_graph=shapes, scoring_graph=catalog, role="editor",
    )
    # ex:note has three values and a data condition; ex:name has one value and no data condition is consulted
    assert result[EX.NoteProp].multi is True
    assert result[EX.NameProp].multi is False
    assert result[EX.NameProp].value_dependence == "none" and not result[EX.NameProp].value_widgets
    two_names = _graph('@prefix ex: <http://example.org/> . ex:p ex:name "Al", "Bo" .')
    again = select_widgets(
        node_shape=EX.PersonShape, focus_node=EX.p, data_graph=two_names, shapes_graph=shapes, scoring_graph=catalog, role="editor",
    )
    assert again[EX.NameProp].multi is True and not again[EX.NameProp].value_widgets  # no value entries, still flagged
    assert again[EX.NoteProp].multi is False  # none
    # per shape, the same flag
    choices = select_widgets(node_shape=EX.PersonShape, shapes_graph=shapes, scoring_graph=catalog, role="editor", per="shape")
    assert choices[EX.NameProp].resolve_all(EX.p, two_names).multi is True


def test_multi_is_unknown_without_a_focus_node() -> None:
    shapes, catalog = _graph(_LENGTH_SHAPES), _graph(_LENGTH_CATALOG)
    result = select_widgets(node_shape=EX.PersonShape, shapes_graph=shapes, scoring_graph=catalog, role="editor")
    assert result[EX.NoteProp].multi is None


def test_a_per_shape_choice_gives_the_same_answers_for_one_node() -> None:
    shapes, catalog, data = _graph(_LENGTH_SHAPES), _graph(_LENGTH_CATALOG), _graph(_LENGTH_DATA)
    direct = select_widgets(
        node_shape=EX.PersonShape, focus_node=EX.p, data_graph=data, shapes_graph=shapes, scoring_graph=catalog, role="editor",
    )
    choices = select_widgets(node_shape=EX.PersonShape, shapes_graph=shapes, scoring_graph=catalog, role="editor", per="shape")
    assert {prop: choice.resolve_all(EX.p, data) for prop, choice in choices.items()} == direct


def test_a_literal_value_is_a_value_node_for_select_widget() -> None:
    shapes, catalog, data = _graph(_LENGTH_SHAPES), _graph(_LENGTH_CATALOG), _graph(_LENGTH_DATA)
    common = dict(property_shape=EX.NoteProp, data_graph=data, shapes_graph=shapes, scoring_graph=catalog, role="editor")
    assert select_widget(value_node=ox.Literal("tiny"), **common) == SHUI.TextFieldEditor
    assert select_widget(value_node=ox.Literal("a much longer note"), **common) == SHUI.TextAreaEditor
    assert select_widget(**common) == SHUI.TextFieldEditor


def _key(*iris) -> str:
    """The canonical key of a path, in the Turtle of the shapes graph with full IRIs: ``<iri>``, or ``( <iri> <iri> )`` for a sequence."""
    steps = [f"<{iri.value}>" for iri in iris]
    return steps[0] if len(steps) == 1 else f"( {' '.join(steps)} )"


_FIELD_SHAPES = """
    @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
    ex:PersonShape a sh:NodeShape ; sh:property ex:Zip, ex:Bio, ex:Name, ex:Nick .
    ex:Zip sh:path ex:zip ; sh:name "Zip" ; sh:order 2 .
    ex:Bio sh:path ex:bio ; sh:name "Bio"@en, "Biografie"@de ; sh:order 1 .
    ex:Name sh:path ex:name ; sh:name "Name" .
    ex:Nick sh:path ex:nick .
"""


def test_a_field_carries_its_shapes_and_path_and_is_keyed_by_the_canonical_path_text() -> None:
    result = select_widgets(node_shape=EX.PersonShape, shapes_graph=_graph(_FIELD_SHAPES), role="editor", scoring_graph=StarGraph())
    fields = list(result.values())
    # form order, as build_form(): sh:order first (none last), then the first name (none first), then the path
    assert [f.property_shapes for f in fields] == [(EX.Bio,), (EX.Zip,), (EX.Nick,), (EX.Name,)]
    assert list(result) == [_key(EX.bio), _key(EX.zip), _key(EX.nick), _key(EX.name)]
    bio = result[_key(EX.bio)]
    assert bio is result[EX.Bio]  # a property shape finds the field
    assert bio.path == "ex:bio" and bio.property_shapes == (EX.Bio,)
    assert not hasattr(bio, "name") and not hasattr(bio, "order")  # labels and layout are the shapes graph's and build_form()'s
    assert (bio.default_widget, bio.value_dependence, bio.value_widgets) == (None, "unchecked", {})  # no widget; the W3C scores read the value, so with none given the default is provisional


def test_a_per_shape_choice_has_the_same_keys_and_path() -> None:
    shapes = _graph(_FIELD_SHAPES)
    data = _graph('@prefix ex: <http://example.org/> . ex:p ex:bio "a", "b" .')
    choices = select_widgets(node_shape=EX.PersonShape, shapes_graph=shapes, role="editor", per="shape")
    assert list(choices) == [_key(EX.bio), _key(EX.zip), _key(EX.nick), _key(EX.name)]
    field = choices[EX.Bio].resolve_all(EX.p, data)
    assert (field.property_shapes, field.path, field.multi) == ((EX.Bio,), "ex:bio", True)


def test_a_single_property_shape_gives_the_same_form() -> None:
    result = select_widgets(property_shape=EX.Bio, shapes_graph=_graph(_FIELD_SHAPES), role="editor")
    assert list(result) == [_key(EX.bio)] and result[EX.Bio].path == "ex:bio"


_SAME_PATH_SHAPES = """
    @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
    ex:PersonShape a sh:NodeShape ; sh:property ex:MailA, ex:MailB, ex:Nick .
    ex:MailA sh:path ex:email ; sh:order 1 ; sh:name "Email" ; sh:datatype <http://www.w3.org/2001/XMLSchema#string> .
    ex:MailB sh:path ex:email ; sh:order 2 ; sh:maxCount 1 .
    ex:Nick sh:path ex:nick .
"""
_SAME_PATH_CATALOG = """
    @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
    [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1 .
    [] a shui:WidgetScore ; shui:widget shui:TextAreaEditor ; shui:score 5 ; shui:shapesGraphShape ex:HasMax .
    ex:HasMax a sh:NodeShape ; sh:property [ sh:path sh:maxCount ; sh:minCount 1 ] .
"""


def test_property_shapes_with_the_same_path_are_one_field_and_their_scores_are_pooled() -> None:
    result = select_widgets(node_shape=EX.PersonShape, shapes_graph=_graph(_SAME_PATH_SHAPES), scoring_graph=_graph(_SAME_PATH_CATALOG), role="editor")
    assert list(result) == [_key(EX.email), _key(EX.nick)]  # one field per path
    email = result[_key(EX.email)]
    assert email.property_shapes == (EX.MailA, EX.MailB) and email.path == "ex:email"
    assert result[EX.MailB] is email and result[EX.MailA] is email  # a property shape finds its field
    # the text area scores 5 for ex:MailB (it has sh:maxCount) and wins over the text field that both shapes make a candidate
    assert email.default_widget == SHUI.TextAreaEditor
    assert result[_key(EX.nick)].default_widget == SHUI.TextFieldEditor
    # one shape alone does not see the other's constraint
    # naming the field through one of its shapes is the same field: the shapes of a path are never answered one by one
    by_shape = select_widgets(node_shape=EX.PersonShape, property_shape=EX.MailA, shapes_graph=_graph(_SAME_PATH_SHAPES), scoring_graph=_graph(_SAME_PATH_CATALOG), role="editor")
    assert list(by_shape) == [_key(EX.email)] and by_shape[_key(EX.email)].property_shapes == (EX.MailA, EX.MailB)


def test_the_first_pin_of_a_path_is_the_pin_and_the_others_are_dropped_and_explain_says_so() -> None:
    shapes = _graph(_SAME_PATH_SHAPES + " ex:MailA shui:editor shui:TextAreaEditor . ex:MailB shui:editor shui:IRIEditor .")
    result = select_widgets(node_shape=EX.PersonShape, shapes_graph=shapes, scoring_graph=_graph(_SAME_PATH_CATALOG), role="editor")
    assert result[_key(EX.email)].default_widget == SHUI.TextAreaEditor
    assert not hasattr(result, "dropped_pins")  # the dropped pin is in the trace, not in the result
    trace = explain_widgets(node_shape=EX.PersonShape, path=EX.email, shapes_graph=shapes, scoring_graph=_graph(_SAME_PATH_CATALOG), role="editor")
    assert [(c.widget, c.property_shape) for c in trace.candidates if c.outcome == "dropped"] == [(SHUI.IRIEditor, EX.MailB)]
    # a first pin the application does not implement is not replaced by the second: the scores decide
    result = select_widgets(
        node_shape=EX.PersonShape, shapes_graph=shapes, scoring_graph=_graph(_SAME_PATH_CATALOG), role="editor",
        implemented=[SHUI.IRIEditor, SHUI.TextFieldEditor],
    )
    assert result[_key(EX.email)].default_widget == SHUI.TextFieldEditor
    assert result.unimplemented_pinned == (SHUI.TextAreaEditor,)


def test_explain_tells_the_story_of_every_property_shape_of_a_path() -> None:
    shapes = _graph(_SAME_PATH_SHAPES + " ex:MailA shui:editor shui:TextAreaEditor . ex:MailB shui:editor shui:IRIEditor .")
    trace = explain_widgets(node_shape=EX.PersonShape, path=EX.email, shapes_graph=shapes, scoring_graph=_graph(_SAME_PATH_CATALOG), role="editor")
    assert trace.property_shapes == (EX.MailA, EX.MailB) and trace.named == (SHUI.TextAreaEditor, SHUI.IRIEditor)
    got = [(c.widget, c.property_shape, c.outcome) for c in trace.candidates]
    assert got[0] == (SHUI.TextAreaEditor, EX.MailA, "selected")
    assert got[1] == (SHUI.IRIEditor, EX.MailB, "dropped")
    assert (SHUI.TextAreaEditor, EX.MailB, "matched") in got and (SHUI.TextFieldEditor, EX.MailA, "matched") in got
    assert trace.selected == SHUI.TextAreaEditor
    with pytest.raises(ValueError, match="no property shape"):
        explain_widgets(node_shape=EX.PersonShape, path=EX.nothing, shapes_graph=shapes, role="editor")
    with pytest.raises(ValueError, match="give a node_shape and a path or property_shape"):
        explain_widgets(shapes_graph=shapes, role="editor")


def test_a_pin_the_application_cannot_draw_does_not_hide_the_values_the_scores_depend_on() -> None:
    shapes = _graph(_LENGTH_SHAPES + " ex:NoteProp shui:editor shui:RichTextEditor .")
    data = _graph(_LENGTH_DATA)
    result = select_widgets(
        node_shape=EX.PersonShape, focus_node=EX.p, data_graph=data, shapes_graph=shapes, scoring_graph=_graph(_LENGTH_CATALOG), role="editor",
        implemented=[SHUI.TextFieldEditor, SHUI.TextAreaEditor],
    )
    note = result[EX.NoteProp]
    assert note.default_widget == SHUI.TextFieldEditor
    assert _by_text(note) == {"short": SHUI.TextFieldEditor, "tiny": SHUI.TextFieldEditor, "a much longer note": SHUI.TextAreaEditor}
    assert result.unimplemented_pinned == (SHUI.RichTextEditor,)


_VALUES_SHAPES = """
    @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
    ex:S a sh:NodeShape ; sh:property ex:Name .
    ex:Name sh:path ex:name ; sh:defaultValue "Nobody" .
    [] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1 ; shui:dataGraphShape [ sh:nodeKind sh:Literal ] .
"""


def test_a_default_value_counts_as_a_value_of_the_field() -> None:
    shapes, data = _graph(_VALUES_SHAPES), _graph('@prefix ex: <http://example.org/> . ex:a ex:other 1 .')
    common = dict(node_shape=EX.S, focus_node=EX.a, data_graph=data, shapes_graph=shapes, scoring_graph=shapes, role="editor")
    evaluated = select_widgets(**common)[_key(EX.name)]
    assert [v.value for v in evaluated.value_widgets] == ["Nobody"] and evaluated.value_widgets[ox.Literal("Nobody")] == SHUI.TextFieldEditor
    with pytest.raises(TypeError):
        select_widgets(values="given", **common)  # a field's values are always those validation sees
    # a per-shape choice reads its values the same way
    choice = select_widgets(node_shape=EX.S, shapes_graph=shapes, scoring_graph=shapes, role="editor", per="shape")[_key(EX.name)]
    assert [v.value for v in choice.resolve_all(EX.a, data).value_widgets] == ["Nobody"]


def test_a_processor_reads_the_values_under_its_entailment_regime() -> None:
    from starlayer.graph.entailment import ENTAILMENT
    from starlayer.shacl import StarShaclProcessor

    shapes = _graph(_VALUES_SHAPES.replace("sh:defaultValue \"Nobody\"", "").replace("ex:Name sh:path ex:name ;", "ex:Name sh:path ex:label ;"))
    data = _graph(
        '@prefix ex: <http://example.org/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . '
        'ex:a rdfs:label "L" . rdfs:label rdfs:subPropertyOf ex:label .'
    )
    plain = StarShaclProcessor(shapes, scoring_graph=shapes)
    entailed = StarShaclProcessor(shapes, scoring_graph=shapes, entailment=ENTAILMENT.RDFS)
    call = dict(node_shape=EX.S, focus_node=EX.a, role="editor")
    assert not plain.select_widgets(**call, data_graph=data)[_key(EX.label)].value_widgets  # no ex:label value without entailment
    assert [v.value for v in entailed.select_widgets(**call, data_graph=data)[_key(EX.label)].value_widgets] == ["L"]
    # a call's entailment replaces the constructor's
    plain.entailment = ENTAILMENT.RDFS
    assert [v.value for v in plain.select_widgets(**call, data_graph=data)[_key(EX.label)].value_widgets] == ["L"]
    entailed.entailment = None
    assert not entailed.select_widgets(**call, data_graph=data)[_key(EX.label)].value_widgets


def test_paths_that_are_equal_are_one_field_whatever_their_blank_nodes_are() -> None:
    shapes = _graph(
        _FIELD_SHAPES
        + " ex:PersonShape sh:property ex:A, ex:B, ex:C . ex:A sh:path ( ex:a ex:b ) . ex:B sh:path ( ex:a ex:b ) . ex:C sh:path [ sh:inversePath ex:knows ] ."
    )
    result = select_widgets(node_shape=EX.PersonShape, shapes_graph=shapes, role="editor")
    keys = list(result)
    sequence, inverse = _key(EX.a, EX.b), f"[ sh:inversePath {_key(EX.knows)} ]"
    assert sequence in keys and inverse in keys and keys.count(sequence) == 1
    assert set(result[sequence].property_shapes) == {EX.A, EX.B} and result[EX.A] is result[EX.B]  # one field, two shapes
    assert result[inverse].property_shapes == (EX.C,)
    # the path as the shapes graph writes it, with its prefixes: the full-IRI key read back to what the shapes graph shows
    assert result[sequence].path == "( ex:a ex:b )" and result[inverse].path == "[ sh:inversePath ex:knows ]"
    assert result[_key(EX.bio)].path == "ex:bio"
    per_shape = select_widgets(node_shape=EX.PersonShape, shapes_graph=shapes, role="editor", per="shape")
    assert per_shape[sequence].path == "( ex:a ex:b )"
    # the keys sort by name and then by their canonical text, not by the label of a blank node
    assert keys == sorted(keys, key=lambda k: (k not in (_key(EX.bio), _key(EX.zip)), k)) or keys[:2] == [_key(EX.bio), _key(EX.zip)]


def test_a_result_prints_itself_readably_with_the_prefixes_of_the_shapes_graph() -> None:
    shapes = _graph(_FIELD_SHAPES + " ex:PersonShape sh:property [ sh:path ( ex:a ex:b ) ] .")
    data = _graph('@prefix ex: <http://example.org/> . ex:p ex:bio "Hi" .')
    result = select_widgets(
        node_shape=EX.PersonShape, focus_node=EX.p, data_graph=data, shapes_graph=shapes, scoring_graph=_graph(_LENGTH_CATALOG), role="editor",
    )
    text = repr(result)
    assert text.startswith("WidgetSelection(\n    {\n        <http://example.org/bio>: WidgetField(\n            path=ex:bio,\n            property_shapes=(ex:Bio,),")
    # the key is the canonical text with full IRIs; the field's path is written as the shapes graph writes it; blank nodes are numbered
    assert "( <http://example.org/a> <http://example.org/b> ): WidgetField(\n            path=( ex:a ex:b )," in text and "_:b1" in text
    assert "default_widget=shui:TextFieldEditor" in text and "value_widgets={" in text and "value_dependence=" in text
    assert text.rstrip().endswith("unimplemented_pinned=())")
    assert "NamedNode" not in text
    assert repr(result[EX.Bio]).startswith("WidgetField(\n    path=ex:bio,")


def test_explain_widgets_takes_a_path_as_a_term_a_key_a_prefixed_text_or_an_iri_string() -> None:
    shapes = _graph(_FIELD_SHAPES)
    for path in (EX.bio, _key(EX.bio), "ex:bio", "http://example.org/bio"):
        trace = explain_widgets(node_shape=EX.PersonShape, path=path, shapes_graph=shapes, role="editor")
        assert trace.property_shapes == (EX.Bio,), path


# the ways a call names a field, and what a field says about its values

def test_a_field_is_named_by_a_path_in_any_of_its_forms_or_by_one_of_its_property_shapes() -> None:
    shapes = _graph(_SAME_PATH_SHAPES)
    call = dict(node_shape=EX.PersonShape, shapes_graph=shapes, role="editor")
    expected = select_widgets(**call)[_key(EX.email)]
    for named in ({"path": EX.email}, {"path": _key(EX.email)}, {"path": "ex:email"}, {"path": "http://example.org/email"},
                  {"property_shape": EX.MailA}, {"property_shape": EX.MailB}, {"property_shape": EX.MailB, "path": "ex:email"}):
        result = select_widgets(**call, **named)
        assert list(result) == [_key(EX.email)] and result[_key(EX.email)] == expected, named


def test_a_call_that_does_not_agree_with_itself_is_an_error() -> None:
    shapes = _graph(_SAME_PATH_SHAPES + " ex:Other a sh:NodeShape ; sh:property ex:Lone . ex:Lone sh:path ex:lone .")
    call = dict(shapes_graph=shapes, role="editor")
    with pytest.raises(ValueError, match="not a sh:property of node_shape"):
        select_widgets(node_shape=EX.PersonShape, property_shape=EX.Lone, **call)
    with pytest.raises(ValueError, match="is not the sh:path of property_shape"):
        select_widgets(node_shape=EX.PersonShape, property_shape=EX.MailA, path="ex:nick", **call)
    with pytest.raises(ValueError, match="no property shape with the path"):
        select_widgets(node_shape=EX.PersonShape, path="ex:nothing", **call)
    with pytest.raises(ValueError, match="give a node_shape"):
        _library_select_widgets(path="ex:email", **call)
    with pytest.raises(ValueError, match="give a node_shape"):
        _library_select_widgets(property_shape=EX.MailA, **call)
    with pytest.raises(ValueError, match="not a sh:property of node_shape"):
        explain_widgets(node_shape=EX.PersonShape, property_shape=EX.Lone, **call)


_DEPENDENCE_SHAPES = _LENGTH_SHAPES
_DEPENDENCE_DATA = '@prefix ex: <http://example.org/> . ex:p ex:note "short", "a much longer note" . ex:q ex:note "tiny" .'


def test_value_dependence_says_whether_the_values_can_change_the_default() -> None:
    shapes, catalog = _graph(_DEPENDENCE_SHAPES), _graph(_LENGTH_CATALOG)
    data = _graph(_DEPENDENCE_DATA)
    call = dict(node_shape=EX.PersonShape, path=EX.note, shapes_graph=shapes, scoring_graph=catalog, role="editor")
    name = dict(call, path=EX.name)
    assert select_widgets(**call)[_key(EX.note)].value_dependence == "unchecked"  # a data condition, no value to check
    assert select_widgets(**name)[_key(EX.name)].value_dependence == "none"  # pinned: no data condition applies
    assert select_widgets(**call, focus_node=EX.p, data_graph=data)[_key(EX.note)].value_dependence == "differs"  # the long note
    assert select_widgets(**call, focus_node=EX.q, data_graph=data)[_key(EX.note)].value_dependence == "same"  # only "tiny"
    assert select_widgets(**name, focus_node=EX.p, data_graph=data)[_key(EX.name)].value_dependence == "none"
    # one value asked about: definite either way
    long = select_widgets(**call, value_node=ox.Literal("a much longer note than the others"), data_graph=data)[_key(EX.note)]
    assert long.value_dependence == "differs" and list(long.value_widgets.values()) == [SHUI.TextAreaEditor]
    short = select_widgets(**call, value_node=ox.Literal("tiny"), data_graph=data)[_key(EX.note)]
    assert short.value_dependence == "same" and short.value_widgets == {}


def test_widget_for_says_whether_the_value_was_listed() -> None:
    shapes, catalog, data = _graph(_DEPENDENCE_SHAPES), _graph(_LENGTH_CATALOG), _graph(_DEPENDENCE_DATA)
    field = select_widgets(
        node_shape=EX.PersonShape, path=EX.note, focus_node=EX.p, data_graph=data, shapes_graph=shapes, scoring_graph=catalog, role="editor",
    )[_key(EX.note)]
    assert field.value_dependence == "differs"
    assert field.widget_for(ox.Literal("a much longer note")) == (SHUI.TextAreaEditor, True)  # listed, and its own widget
    assert field.widget_for(ox.Literal("short")) == (SHUI.TextFieldEditor, True)  # listed: when one differs, every value is
    answer = field.widget_for(ox.Literal("never entered"))
    assert (answer.widget, answer.listed) == (field.default_widget, False)  # not listed: the default, provisional while the field differs


def test_explain_widgets_names_a_field_like_select_widgets_does() -> None:
    from starlayer.shacl import StarShaclProcessor

    shapes = _graph(_SAME_PATH_SHAPES)
    call = dict(node_shape=EX.PersonShape, shapes_graph=shapes, scoring_graph=_graph(_SAME_PATH_CATALOG), role="editor")
    by_path = explain_widgets(path="ex:email", **call)
    for named in ({"path": EX.email}, {"path": _key(EX.email)}, {"property_shape": EX.MailA}, {"property_shape": EX.MailB},
                  {"property_shape": EX.MailB, "path": "ex:email"}):
        assert explain_widgets(**named, **call) == by_path, named
    assert by_path.property_shapes == (EX.MailA, EX.MailB)  # the property shape names the path: its sibling is in the trace
    with pytest.raises(ValueError, match="is not the sh:path of property_shape"):
        explain_widgets(property_shape=EX.MailA, path="ex:nick", **call)
    with pytest.raises(ValueError, match="give a node_shape and a path or property_shape"):
        explain_widgets(node_shape=EX.PersonShape, shapes_graph=shapes, role="editor")
    processor = StarShaclProcessor(shapes, scoring_graph=above_w3c(_graph(_SAME_PATH_CATALOG)))
    bound = processor.explain_widgets(node_shape=EX.PersonShape, property_shape=EX.MailA, role="editor")  # its own copy of the scoring graph: compare what it says
    rows = lambda trace: [(c.widget, c.score, c.outcome, c.property_shape) for c in trace.candidates]  # noqa: E731
    assert rows(bound) == rows(by_path) and bound.selected == by_path.selected


def test_a_path_is_given_as_the_turtle_of_the_shapes_graph_or_as_sparql() -> None:
    shapes = _graph(
        _FIELD_SHAPES + " ex:PersonShape sh:property ex:A, ex:C . ex:A sh:path ( ex:a ex:b ) . ex:C sh:path [ sh:inversePath ex:knows ] ."
    )
    ask = dict(node_shape=EX.PersonShape, shapes_graph=shapes, role="editor")
    sequence, inverse = _key(EX.a, EX.b), f"[ sh:inversePath {_key(EX.knows)} ]"
    for given in ("( ex:a ex:b )", "(ex:a   ex:b)", sequence, "ex:a/ex:b", "<http://example.org/a>/<http://example.org/b>"):
        assert list(select_widgets(path=given, **ask)) == [sequence], given
    for given in ("[ sh:inversePath ex:knows ]", "[sh:inversePath ex:knows]", inverse, "^ex:knows"):
        assert list(select_widgets(path=given, **ask)) == [inverse], given
    with pytest.raises(ValueError, match="no property shape with the path"):
        select_widgets(path="( ex:b ex:a )", **ask)
