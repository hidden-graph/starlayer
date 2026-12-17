"""The three scoring layers: the W3C widgets (shacl_ui_widgets) are always in the catalog; shacl_ui_baseline is the default layer on top and only
changes the scores of W3C widgets; a caller's scoring_graph is a layer added to them, and an empty one adds nothing (it does not turn scoring off)."""

import pyoxigraph as ox
from starlayer import starontology
from starlayer.graph import StarGraph
from starlayer.shacl.engine.terms import NS
from starlayer.shacl.ui.widget_selection import SHUI, _catalog, explain_widgets, select_widgets

EX = NS("http://example.org/")
PREFIXES = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
    "@prefix shui: <http://www.w3.org/ns/shacl-ui/> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
)
SHAPES = PREFIXES + """
ex:S a sh:NodeShape ; sh:property ex:Age, ex:Flag, ex:Plain .
ex:Age sh:path ex:age ; sh:datatype xsd:integer .
ex:Flag sh:path ex:flag ; sh:datatype xsd:boolean .
ex:Plain sh:path ex:plain ."""


def _graph(ttl: str) -> StarGraph:
    g = StarGraph()
    g.parse(data=ttl, format="turtle")
    return g


def _editors(scoring_graph=None) -> dict:
    out = select_widgets(node_shape=EX.S, shapes_graph=_graph(SHAPES), scoring_graph=scoring_graph, role="editor")
    return {f.path: f.default_widget for f in out.values()}


def _widgets_of(graph) -> set:
    classes = {SHUI.SingleEditor, SHUI.SingleViewer, SHUI.MultiViewer}
    return {s for s, _p, o in graph.triples((None, ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"), None)) if o in classes}


def test_the_baseline_names_no_widget_the_w3c_layer_does_not_define() -> None:
    w3c = _widgets_of(starontology.get_ontology_graph("shacl_ui_widgets"))
    named = set(starontology.get_ontology_graph("shacl_ui_baseline").objects(None, SHUI.widget))
    assert w3c and named and named <= w3c, sorted(str(w) for w in named - w3c)


def test_the_baseline_defines_no_widget_of_its_own() -> None:
    assert not _widgets_of(starontology.get_ontology_graph("shacl_ui_baseline"))


def test_with_no_scoring_graph_the_catalog_is_the_w3c_layer_plus_the_baseline() -> None:
    catalog = _catalog(None)
    for name in ("shacl_ui_widgets", "shacl_ui_baseline"):
        assert all(t in catalog for t in starontology.get_ontology_graph(name).triples())
    assert _editors() == {"ex:age": SHUI.NumberFieldEditor, "ex:flag": SHUI.BooleanEditor, "ex:plain": SHUI.TextFieldEditor}


def test_an_empty_scoring_graph_adds_no_layer_but_the_w3c_scores_still_apply() -> None:
    catalog = _catalog(StarGraph())
    assert all(t in catalog for t in starontology.get_ontology_graph("shacl_ui_widgets").triples())
    assert not any(t in catalog for t in starontology.get_ontology_graph("shacl_ui_baseline").triples() if t[1] == SHUI.score)
    assert _editors(StarGraph()) == {"ex:age": SHUI.NumberFieldEditor, "ex:flag": SHUI.BooleanEditor, "ex:plain": None}  # no fallback layer: the W3C has no rule for ex:plain


def test_a_given_layer_is_added_to_the_w3c_scores_without_the_baseline() -> None:
    layer = _graph(PREFIXES + "[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1 .")
    assert _editors(layer) == {"ex:age": SHUI.NumberFieldEditor, "ex:flag": SHUI.BooleanEditor, "ex:plain": SHUI.TextFieldEditor}


def test_a_layer_that_scores_above_the_w3c_wins() -> None:
    layer = _graph(PREFIXES + "[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 40 .")
    assert set(_editors(layer).values()) == {SHUI.TextFieldEditor}


def test_a_pinned_widget_still_wins_over_the_scores() -> None:
    shapes = _graph(SHAPES + "ex:Age shui:editor shui:TextFieldEditor .")
    out = select_widgets(node_shape=EX.S, shapes_graph=shapes, scoring_graph=StarGraph(), role="editor")
    assert out["<http://example.org/age>"].default_widget == SHUI.TextFieldEditor


def test_the_scores_in_the_shapes_graph_are_a_layer_too() -> None:
    shapes = _graph(SHAPES + "[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 40 .")
    out = select_widgets(node_shape=EX.S, shapes_graph=shapes, scoring_graph=shapes, role="editor")
    assert {f.default_widget for f in out.values()} == {SHUI.TextFieldEditor}
    trace = explain_widgets(node_shape=EX.S, property_shape=EX.Age, shapes_graph=shapes, scoring_graph=shapes, role="editor")
    assert trace.selected == SHUI.TextFieldEditor


def test_the_composed_catalog_does_not_change_the_registered_graphs() -> None:
    before = len(_catalog(None))
    _catalog(_graph(PREFIXES + "[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 40 ."))
    assert len(_catalog(None)) == before


HIGH = PREFIXES + "[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 40 ."
HIGHER = PREFIXES + "[] a shui:WidgetScore ; shui:widget shui:NumberFieldEditor ; shui:score 50 ."


def test_a_list_and_a_tuple_of_graphs_are_merged_in_order() -> None:
    a, b = _graph(HIGH), _graph(HIGHER)
    expected = {k: SHUI.NumberFieldEditor for k in ("ex:age", "ex:flag", "ex:plain")}  # 50 beats 40 in either position
    assert _editors([a, b]) == _editors((a, b)) == _editors([b, a]) == expected


def test_a_later_layer_with_a_higher_score_wins() -> None:
    low = _graph(PREFIXES + "[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 40 .")
    high = _graph(PREFIXES + "[] a shui:WidgetScore ; shui:widget shui:BooleanEditor ; shui:score 45 .")
    assert set(_editors([low, high]).values()) == {SHUI.BooleanEditor}
    assert set(_editors((high, low)).values()) == {SHUI.BooleanEditor}  # the score decides, not the position, when the layers do not collide
    mid = _graph(PREFIXES + "[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 90 .")
    assert set(_editors([high, mid]).values()) == {SHUI.TextFieldEditor}


def test_the_baseline_and_an_application_layer_are_passed_as_a_group() -> None:
    baseline = starontology.get_ontology_graph("shacl_ui_baseline")
    assert _editors([baseline])["ex:plain"] == SHUI.TextFieldEditor
    assert _editors([baseline, _graph(HIGH)]) == {k: SHUI.TextFieldEditor for k in ("ex:age", "ex:flag", "ex:plain")}


def test_an_empty_group_adds_no_layer() -> None:
    assert _editors([]) == _editors(StarGraph()) == _editors(())
    assert len(_catalog([])) == len(_catalog(StarGraph()))


def test_a_graph_changed_between_calls_is_not_served_stale() -> None:
    layer = _graph(PREFIXES)
    assert _editors([layer])["ex:plain"] is None
    layer.parse(data=HIGH, format="turtle")
    assert _editors([layer])["ex:plain"] == SHUI.TextFieldEditor
