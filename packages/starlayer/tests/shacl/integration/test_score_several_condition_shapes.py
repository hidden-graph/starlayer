"""A score or matcher that names several shui:shapesGraphShape (or shui:dataGraphShape) values needs ALL of them to hold.

The Working Group's own iriEditorScore20, iriEditorScore10 and autoCompleteEditorScore10 name two shapes each; the engine used to read one, so
IRIEditor became the no-value editor of every property that has no sh:class."""

import pyoxigraph as ox
from starlayer.graph import StarGraph
from starlayer.shacl.engine.terms import NS
from starlayer.shacl.ui.widget_selection import SHUI

from ._widgets import explain_widgets, select_widget, select_widgets

EX = NS("http://example.org/")
PREFIXES = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
    "@prefix shui: <http://www.w3.org/ns/shacl-ui/> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
)
SHAPES = PREFIXES + """
ex:S a sh:NodeShape ; sh:property ex:Plain, ex:Iri, ex:Both .
ex:Plain sh:path ex:plain ; sh:datatype xsd:string .
ex:Iri sh:path ex:iri ; sh:nodeKind sh:IRI .
ex:Both sh:path ex:both ; sh:nodeKind sh:IRI ; sh:class ex:C ."""
SCORES = PREFIXES + """
[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 50 .
[] a shui:WidgetScore ; shui:widget shui:IRIEditor ; shui:score 100 ; shui:shapesGraphShape ex:IsIri, ex:NoClass .
ex:IsIri a sh:NodeShape ; sh:property [ sh:path sh:nodeKind ; sh:hasValue sh:IRI ] .
ex:NoClass a sh:NodeShape ; sh:property [ sh:path sh:class ; sh:maxCount 0 ] ."""
DATA = PREFIXES + 'ex:n ex:plain "a" ; ex:iri ex:x .'


def _g(ttl: str) -> StarGraph:
    g = StarGraph()
    g.parse(data=ttl, format="turtle")
    return g


def _pick(prop, **kw):
    return select_widget(property_shape=prop, shapes_graph=_g(SHAPES), scoring_graph=_g(SCORES), role="editor", **kw)


def test_every_shapes_graph_shape_of_a_score_must_hold() -> None:
    assert _pick(EX.Iri) == SHUI.IRIEditor  # both shapes hold
    assert _pick(EX.Plain) == SHUI.TextFieldEditor  # NoClass holds, IsIri does not: one holding shape is not enough
    assert _pick(EX.Both) == SHUI.TextFieldEditor  # IsIri holds, NoClass does not


def test_explain_widgets_agrees_with_selection() -> None:
    trace = explain_widgets(node_shape=EX.S, property_shape=EX.Plain, shapes_graph=_g(SHAPES), scoring_graph=_g(SCORES), role="editor")
    assert trace.selected == SHUI.TextFieldEditor
    assert SHUI.IRIEditor not in [c.widget for c in trace.candidates]
    trace = explain_widgets(node_shape=EX.S, property_shape=EX.Iri, shapes_graph=_g(SHAPES), scoring_graph=_g(SCORES), role="editor")
    assert trace.selected == SHUI.IRIEditor


DATA_SCORES = PREFIXES + """
[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 50 .
[] a shui:WidgetScore ; shui:widget shui:NumberFieldEditor ; shui:score 100 ; shui:dataGraphShape ex:IsInt, ex:Small .
ex:IsInt a sh:NodeShape ; sh:datatype xsd:integer .
ex:Small a sh:NodeShape ; sh:maxInclusive 10 ."""
NUMBERS = PREFIXES + "ex:n ex:a 5 ; ex:b 50 ; ex:c 5.5 ."


def test_every_data_graph_shape_of_a_score_must_hold() -> None:
    shapes = _g(PREFIXES + "ex:S a sh:NodeShape ; sh:property [ sh:path ex:a ], [ sh:path ex:b ], [ sh:path ex:c ] .")
    data = _g(NUMBERS)
    out = select_widgets(node_shape=EX.S, focus_node=EX.n, data_graph=data, shapes_graph=shapes, scoring_graph=_g(DATA_SCORES), role="editor")
    picked = {f.path: f.widget_for(v).widget for f, v in zip(out.values(), (ox.Literal("5", datatype=ox.NamedNode('http://www.w3.org/2001/XMLSchema#integer')), ox.Literal("50", datatype=ox.NamedNode('http://www.w3.org/2001/XMLSchema#integer')), ox.Literal("5.5", datatype=ox.NamedNode('http://www.w3.org/2001/XMLSchema#decimal'))))}
    assert picked["ex:a"] == SHUI.NumberFieldEditor  # integer and at most 10
    assert picked["ex:b"] == SHUI.TextFieldEditor  # integer but over 10
    assert picked["ex:c"] == SHUI.TextFieldEditor  # at most 10 but not an integer
