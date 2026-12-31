"""``build_form`` and ``StarForm.load_data``: the template of a node shape's form, and the data of a node, joined from what StarLayer already answers (shapes, widgets, values, a report)."""

from __future__ import annotations

import json

import pytest
from starlayer.graph import StarGraph
from starlayer.shacl import (
    DEPTH_LIMIT,
    FormField,
    FormGroup,
    StarForm,
    StarShacl,
    WidgetField,
    build_form,
    validate_value,
    select_widgets,
    validate,
)
from starlayer.shacl.engine.terms import NS, literal

EX = NS("http://example.org/")
SH = NS("http://www.w3.org/ns/shacl#")
XSD_STRING = NS("http://www.w3.org/2001/XMLSchema#").string
SHUI = NS("http://www.w3.org/ns/shacl-ui/")
STSH = NS("https://github.com/hidden-graph/starlayer/ns/shacl#")
PFX = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shui: <http://www.w3.org/ns/shacl-ui/> . "
    "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
    "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . @prefix stsh: <https://github.com/hidden-graph/starlayer/ns/shacl#> .\n"
)


def g(turtle: str) -> StarGraph:
    return StarGraph().parse(data=PFX + turtle, format="turtle")


SHAPES = """
ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property ex:Name, ex:Age, ex:AgentName .
ex:Name sh:path ex:name ; sh:name "Name"@en, "Nom"@fr ; sh:order 1 ; sh:minCount 1 ; sh:maxCount 3 ; sh:datatype xsd:string .
ex:Age sh:path ex:age ; sh:name "Age" ; sh:order 2 ; sh:datatype xsd:integer .
ex:AgentShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property ex:Elsewhere .
ex:Elsewhere sh:path ex:elsewhere .
ex:AgentName sh:path ex:name ; sh:name "Agent name" ; sh:order 0 ; sh:maxCount 2 ; sh:minLength 2 .
"""
DATA = 'ex:alice a ex:Person ; ex:name "Alice" ; ex:age 30 ; ex:nick "Al" .'


_LOAD = ("report", "data_graph")


def blank(ttl=SHAPES, data=DATA, shape=None, **options) -> StarForm:
    """The StarForm of ``shape`` (default: ``ex:S`` when the fixture has it, else ``ex:PersonShape``), with no data loaded."""
    shape = shape or (EX.S if "ex:S a" in ttl else EX.PersonShape)
    return build_form(node_shape=shape, shacl_graph=g(ttl), data_graph=g(data), **{k: v for k, v in options.items() if k not in _LOAD})


def model(ttl=SHAPES, data=DATA, node=EX.alice, shape=None, **options) -> StarForm:
    """The StarForm of the shape with the data of ``node`` loaded (``form.data``)."""
    form = blank(ttl, data, shape, **options)
    form.load_data(node, **{k: v for k, v in options.items() if k in _LOAD})
    return form


def paths(m: StarForm) -> list:
    """The paths of the template, in order."""
    return [f.path_term for f in m.fields]


def shown(m: StarForm) -> list:
    """The paths of the fields that are for the loaded node (not hidden)."""
    return [f.path_term for f in m.data.fields if not f.hidden]



def _structure(shape, shapes):
    from starlayer.shacl._adapter import value_structure

    return value_structure(shacl_graph=shapes, property_shape=shape)


def test_property_shapes_of_one_node_shape_with_one_path_merge_into_one_field_that_keeps_every_property_shape():
    m = model()
    name = m.field(EX.name)
    assert paths(m).count(EX.name) == 1
    assert set(name.property_shapes) == {EX.Name, EX.AgentName}
    assert name.property_shapes[0] == EX.AgentName  # sh:order 0 comes before sh:order 1
    assert name.required and name.max_count == 2  # any minCount above 0; the smallest maxCount
    assert name.min_count == 1  # the largest minCount
    assert name.name.value == "Agent name"  # the first contributing shape that has a name
    assert m.node_shape == EX.PersonShape and m.data.focus_node == EX.alice


def test_the_node_shape_given_defines_the_form_and_no_other_shape_is_found_for_the_node():
    m = model()
    assert EX.elsewhere not in paths(m)  # ex:AgentShape targets the node too, but it is not the shape asked for
    other = model(shape=EX.AgentShape)
    assert paths(other) == [EX.elsewhere] and other.node_shape == EX.AgentShape
    assert EX.name not in paths(other)  # a stored predicate this shape does not cover is not a field


def test_a_deactivated_node_shape_has_no_fields_and_says_so():
    shapes = SHAPES + "ex:PersonShape sh:deactivated true ."
    m = model(shapes)
    assert m.fields == () and "deactivated" in m.notes[0]


def test_a_node_shape_that_is_not_in_the_shapes_graph_is_a_value_error():
    with pytest.raises(ValueError, match="not a node of the shapes graph"):
        build_form(node_shape=EX.Nowhere, shacl_graph=g(SHAPES))


GROUPED = """
ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property ex:A, ex:B, ex:C, ex:D, ex:E, ex:F .
ex:A sh:path ex:a ; sh:order 9 .
ex:B sh:path ex:b ; sh:order 1 ; sh:group ex:G2 .
ex:C sh:path ex:c ; sh:order 2 ; sh:group ex:G1 .
ex:D sh:path ex:d ; sh:order 1 ; sh:group ex:G1 .
ex:E sh:path ex:e ; sh:group ex:G3 .
ex:F sh:path ex:f ; sh:order 1 ; sh:group ex:G1 ; sh:name "F" .
ex:G1 a sh:PropertyGroup ; sh:order 5 ; rdfs:label "One" .
ex:G2 a sh:PropertyGroup ; sh:order 1 ; sh:name "Two" .
ex:G3 a sh:PropertyGroup .
"""
GDATA = 'ex:x a ex:T ; ex:a 1 ; ex:b 1 ; ex:c 1 ; ex:d 1 ; ex:e 1 ; ex:f 1 .'


def top(m: StarForm) -> list:
    """The top sequence of the form: a group's term, or a field's path term."""
    return [i.group if isinstance(i, FormGroup) else i.path_term for i in m.items]


def test_groups_and_ungrouped_fields_are_one_sequence_by_order_then_fields_by_order_with_stable_ties():
    m = model(GROUPED, GDATA, EX.x)
    assert top(m) == [EX.G2, EX.G1, EX.a, EX.G3]  # order 1, 5, 9, and a group with no order last
    g1 = next(g for g in m.groups if g.group == EX.G1)
    assert [f.path_term for f in g1.fields] == [EX.d, EX.f, EX.c]  # order 1 tie: the label "d" (the path) before "F", then order 2
    assert g1.label.value == "One"  # rdfs:label when there is no sh:name
    g2, g3 = (next(g for g in m.groups if g.group == t) for t in (EX.G2, EX.G3))
    assert g2.order == 1.0 and g3.order is None


def test_the_default_order_stands_in_for_a_missing_order():
    m = model(GROUPED + "ex:Config shui:defaultOrder 3 .", GDATA, EX.x)
    assert top(m) == [EX.G2, EX.G3, EX.G1, EX.a] and next(g for g in m.groups if g.group == EX.G3).order == 3.0
    assert m.field(EX.a).order == 9.0
    assert m.field(EX.e).order == 3.0


def test_placement_is_no_option_and_the_order_is_the_core_rule_only():
    from starlayer.shacl import StarShacl

    by_text = lambda f: f.path_term.value  # noqa: E731
    with pytest.raises(TypeError, match="placement"):
        model(GROUPED, GDATA, EX.x, placement=by_text)
    with pytest.raises(TypeError, match="placement"):
        StarShacl(placement=by_text)
    with pytest.raises(TypeError, match="placement"):
        StarShacl(StarGraph()).copy(placement=by_text)
    assert not hasattr(StarShacl(StarGraph()), "placement")
    assert top(model(GROUPED, GDATA, EX.x)) == [EX.G2, EX.G1, EX.a, EX.G3]  # the Core order, as in the first test above


NESTED = """
ex:S a sh:NodeShape ; sh:property ex:A, ex:B, ex:C .
ex:A sh:path ex:a ; sh:group ex:Inner ; sh:order 1 .
ex:B sh:path ex:b ; sh:group ex:Outer ; sh:order 2 .
ex:C sh:path ex:c ; sh:order 5 .
ex:Outer a sh:PropertyGroup ; sh:name "Outer" ; sh:order 3 .
ex:Inner a sh:PropertyGroup ; sh:name "Inner" ; sh:order 1 ; shui:parentGroup ex:Outer .
"""


def test_groups_nest_through_parent_group_and_are_ordered_with_the_fields_beside_them():
    m = model(NESTED, "", EX.x)
    assert top(m) == [EX.Outer, EX.c]  # the group has order 3, the field 5
    outer = m.items[0]
    assert [i.group if isinstance(i, FormGroup) else i.path_term for i in outer.items] == [EX.Inner, EX.b]  # the nested group has order 1, the field 2
    assert outer.items[0].fields[0].path_term == EX.a and [f.path_term for f in m.fields] == [EX.a, EX.b, EX.c]
    assert [g.group for g in m.groups] == [EX.Outer, EX.Inner]


def test_a_parent_group_that_is_not_usable_is_ignored_and_noted():
    two = NESTED + " ex:Inner shui:parentGroup ex:Other . ex:Other a sh:PropertyGroup ."
    untyped = NESTED.replace("ex:Outer a sh:PropertyGroup ;", "ex:Outer")
    cycle = NESTED + " ex:Outer shui:parentGroup ex:Inner ."
    for fixture in (two, untyped, cycle):
        m = model(fixture, "", EX.x)
        assert {EX.Inner, EX.Outer} <= set(top(m)) | {g.group for g in m.groups} and m.notes
        assert [g.group for g in m.items if isinstance(g, FormGroup)] and all(isinstance(i, FormGroup) for i in m.items if not isinstance(i, FormField))
    assert EX.Inner in top(model(untyped, "", EX.x))  # a parent that is not a sh:PropertyGroup does not nest it
    assert EX.Inner in top(model(cycle, "", EX.x)) and EX.Outer in top(model(cycle, "", EX.x))  # a cycle nests none of its groups


WIDGETS = """
ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property ex:A, ex:B .
ex:A sh:path ex:a ; shui:editor shui:TextAreaEditor ; shui:viewer shui:HTMLViewer .
ex:B sh:path ex:b ; shui:editor shui:NumberFieldEditor .
"""


@pytest.mark.parametrize("role", ["editor", "viewer"])
def test_widgets_equal_select_widgets_for_the_same_shape(role):
    shapes = g(WIDGETS)
    m = build_form(node_shape=EX.S, shacl_graph=shapes, role=role)
    data = g("ex:x a ex:T ; ex:a 1 ; ex:b 2 .")
    m.load_data(EX.x, data_graph=data)
    expected = select_widgets(node_shape=EX.S, shacl_graph=shapes, role=role, focus_node=EX.x, data_graph=data)  # (the W3C scores read values, so dependence is judged with them)
    for field in m.fields:
        wanted = next(w for w in expected.values() if w.property_shapes == field.property_shapes)
        assert (field.default_widget, m.data.field(field.path_term).value_dependence) == (wanted.default_widget, wanted.value_dependence)
    assert m.field(EX.a).default_widget == (SHUI.TextAreaEditor if role == "editor" else SHUI.HTMLViewer)


def test_a_form_field_is_a_widget_field_with_what_a_form_needs_besides():
    field = blank(WIDGETS).field(EX.a)
    assert isinstance(field, FormField) and isinstance(field, WidgetField)
    assert field.path == "ex:a" and field.path_term == EX.a and field.property_shapes == (EX.A,)
    assert field.widget_for("anything") == (SHUI.TextAreaEditor, False)  # the WidgetField helper works on a form field


def test_implemented_is_passed_on_to_the_widgets():
    shapes, data = g(WIDGETS), g("ex:x a ex:T ; ex:a 1 ; ex:b 2 .")
    only = build_form(node_shape=EX.S, shacl_graph=shapes, data_graph=data, implemented=[SHUI.NumberFieldEditor.value])
    only.load_data(EX.x)
    assert only.field(EX.a).default_widget is None and only.field(EX.b).default_widget == SHUI.NumberFieldEditor


NOTE = """
ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property ex:Note, ex:Title .
ex:Note sh:path ex:note . ex:Title sh:path ex:title .
ex:LongText a sh:NodeShape ; sh:minLength 11 .
[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 101 .  # (above the W3C scores, which are always in the catalog)
[] a shui:WidgetScore ; shui:widget shui:TextAreaEditor ; shui:score 109 ; shui:dataGraphShape ex:LongText .
"""


def test_a_widget_that_depends_on_the_value_is_chosen_for_each_value():
    shapes = g(NOTE)
    form = build_form(node_shape=EX.S, shacl_graph=shapes, scoring_graph=shapes)
    assert form.field(EX.note).value_dependence == "unchecked" and form.field(EX.note).values == ()  # the values may matter; none given
    form.load_data(EX.x, data_graph=g('ex:x a ex:T ; ex:note "short", "a much longer note" .'))
    assert form.field(EX.note).default_widget == SHUI.TextFieldEditor  # the widget for a new value: no data to check
    field = form.data.field(EX.note)
    assert field.value_dependence == "differs"
    assert {v.value: w for v, w in field.value_widgets.items()} == {"short": SHUI.TextFieldEditor, "a much longer note": SHUI.TextAreaEditor}
    assert field.multi is True and field.widget_for(next(iter(field.value_widgets))).listed


def test_a_field_whose_widget_no_value_can_change_is_final_without_data():
    shapes = g(NOTE.replace("sh:property ex:Note, ex:Title", "sh:property ex:Title") + "ex:Title shui:editor shui:TextFieldEditor .")
    field = build_form(node_shape=EX.S, shacl_graph=shapes, scoring_graph=shapes).field(EX.title)
    assert field.value_dependence == "none" and field.default_widget == SHUI.TextFieldEditor and field.value_widgets == {}


VALUES = """
ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property ex:Name, ex:Full, ex:Mail .
ex:Name sh:path ex:name ; sh:order 1 .
ex:Full sh:path ex:fullName ; sh:order 2 ; sh:values [ <http://www.w3.org/ns/shacl-node-expr#pathValues> ex:name ] .
ex:Mail sh:path ex:mail ; sh:order 3 ; sh:defaultValue "none@example.org" .
"""
VDATA = 'ex:x a ex:T ; ex:name "Al" .'


def test_stored_inferred_computed_and_default_values_have_their_source_editability_and_reason():
    m = model(VALUES, VDATA, EX.x, inferred_graph=g('ex:x ex:name "Ally" .'))
    seen = {f.path_term: [(v.term.value, v.source, v.editable, v.reason) for v in f.values] for f in m.data.fields}
    assert seen[EX.name] == [("Al", "stored", True, None), ("Ally", "inferred", False, "inferred")]
    assert seen[EX.fullName] == [("Al", "computed", False, "computed"), ("Ally", "computed", False, "computed")]  # computed from the data and the inferred triples together
    assert seen[EX.mail] == [("none@example.org", "default", False, "default")]
    assert m.field(EX.name).editable and m.field(EX.fullName).editable  # the stored values of the field could be edited


def test_a_default_is_not_shown_when_a_value_is_stored_and_sh_values_beats_it():
    m = model(VALUES, VDATA + ' ex:x ex:mail "a@b" .', EX.x)
    assert [(v.term.value, v.source) for v in m.data.field(EX.mail).values] == [("a@b", "stored")]
    both = VALUES.replace('ex:Mail sh:path ex:mail ;', 'ex:Mail sh:path ex:mail ; sh:values [ <http://www.w3.org/ns/shacl-node-expr#pathValues> ex:name ] ;')
    sources = {(v.term.value, v.source) for v in model(both, VDATA, EX.x).data.field(EX.mail).values}
    assert sources == {("Al", "computed")}  # the default applies only when sh:values gave nothing
    none = model(both, "ex:x a ex:T .", EX.x).data.field(EX.mail)
    assert [(v.term.value, v.source) for v in none.values] == [("none@example.org", "default")]


def test_a_viewer_has_no_editable_value():
    m = model(VALUES, VDATA, EX.x, role="viewer", inferred_graph=g('ex:x ex:name "Ally" .'))
    assert not m.field(EX.name).editable
    assert {v.reason for f in m.data.fields for v in f.values} == {"role"}
    assert not any(v.editable for f in m.data.fields for v in f.values)


COMPLEX = """
ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property ex:Seq, ex:Inv, ex:Plain .
ex:Seq sh:path ( ex:knows ex:name ) .
ex:Inv sh:path [ sh:inversePath ex:knows ] .
ex:Plain sh:path ex:name .
"""
CDATA = 'ex:x a ex:T ; ex:knows ex:y ; ex:name "X" . ex:y ex:name "Y" . ex:z ex:knows ex:x .'


def test_a_complex_path_is_read_and_read_only_and_an_inverse_predicate_is_editable():
    m = model(COMPLEX, CDATA, EX.x)
    seq = next(f for f in m.fields if f.property_shapes == (EX.Seq,))
    inv = next(f for f in m.fields if f.property_shapes == (EX.Inv,))
    assert seq.path == "( ex:knows ex:name )" and inv.path == "[ sh:inversePath ex:knows ]"  # the Turtle of the shapes graph
    assert not seq.editable and [(v.term.value, v.editable, v.reason) for v in m.data.field(seq.path_term).values] == [("Y", False, "path")]
    assert inv.editable and [(v.term, v.editable) for v in m.data.field(inv.path_term).values] == [(EX.z, True)]
    assert m.field(EX.name).editable


def test_a_predicate_the_shape_does_not_cover_is_not_a_field_and_a_node_with_no_values_has_every_field_empty():
    m = model()
    assert EX.nick not in paths(m) and m.field(EX.nick) is None  # the shapes decide what the form shows
    empty = model(node=EX.nobody, data=DATA + " ex:nobody ex:p 1 .")
    assert paths(empty) == [EX.name, EX.age]  # the shape asked for is the form, whatever the node is
    assert [f.path_term for f in empty.data.fields if f.values] == []  # the node has none of the values


EMPTY = """
ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property ex:Req, ex:Opt, ex:Have .
ex:Req sh:path ex:req ; sh:minCount 1 . ex:Opt sh:path ex:opt . ex:Have sh:path ex:have .
"""
EDATA = 'ex:x a ex:T ; ex:have 1 .'


def test_the_data_has_an_entry_for_every_field_and_an_empty_field_has_no_values():
    m = model(EMPTY, EDATA, EX.x, role="viewer")
    assert [f.path_term for f in m.data.fields] == paths(m)  # the template's order, whatever the node has
    assert {f.path_term: bool(f.values) for f in m.data.fields} == {EX.req: False, EX.opt: False, EX.have: True}
    assert not any(f.hidden for f in m.data.fields)  # the front end decides what to do with a field that has no value


def test_a_group_with_no_field_is_not_in_the_form():
    m = model(EMPTY + " ex:G a sh:PropertyGroup .", EDATA, EX.x)
    assert EX.G not in [g.group for g in m.groups]
    grouped = model(EMPTY.replace("ex:Opt sh:path ex:opt .", "ex:Opt sh:path ex:opt ; sh:group ex:G ."), EDATA, EX.x)
    assert [f.path_term for g in grouped.groups for f in g.fields] == [EX.opt]


def test_a_bad_role_is_a_value_error():
    with pytest.raises(ValueError, match="role"):
        blank(role="admin")


def test_errors_come_only_from_the_report_passed_in_and_nothing_validates_without_one(monkeypatch):
    shapes, data = g(SHAPES), g('ex:alice a ex:Person ; ex:name "A" ; ex:age "old" ; ex:nick "n" .')
    import starlayer.shacl.engine.api as api

    def boom(*a, **k):
        raise AssertionError("a form must not validate")

    monkeypatch.setattr(api, "validate", boom)
    form = build_form(node_shape=EX.PersonShape, shacl_graph=shapes, data_graph=data)
    plain = form.load_data(EX.alice)
    assert all(f.errors == () for f in plain.fields) and plain.node_errors == ()
    monkeypatch.undo()
    report = validate(data_graph=data, shacl_graph=shapes)
    assert not report.conforms
    m = form.load_data(EX.alice, report=report)
    assert m.field(EX.age).errors and all(r.path == EX.age for r in m.field(EX.age).errors)
    assert m.field(EX.name).errors  # minLength 2
    by_graph = form.load_data(EX.alice, report=report.report_graph)
    assert by_graph.field(EX.age).errors == m.field(EX.age).errors
    assert build_form(node_shape=EX.PersonShape, shacl_graph=shapes, data_graph=g('ex:alice a ex:Person .')).load_data(
        EX.alice, report=validate(data_graph=g('ex:alice a ex:Person .'), shacl_graph=shapes)
    ).node_errors == ()


def test_node_level_results_are_the_node_errors():
    shapes = g(SHAPES + "ex:PersonShape sh:nodeKind sh:Literal .")
    data = g(DATA)
    m = build_form(node_shape=EX.PersonShape, shacl_graph=shapes, data_graph=data).load_data(EX.alice, report=validate(data_graph=data, shacl_graph=shapes))
    assert m.node_errors and all(r.path is None for r in m.node_errors)


def test_suggestions_are_off_by_default_and_suggested_values_are_separate():
    shapes = """
    ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property ex:Pet, ex:Colour .
    ex:Pet sh:path ex:pet ; sh:class ex:Animal .
    ex:Colour sh:path ex:colour ; shui:suggestedValues ( ex:red ex:green ) ; sh:in ( ex:red ex:green ex:blue ) .
    """
    data = "ex:x a ex:T . ex:rex a ex:Animal ."
    off = model(shapes, data, EX.x)
    assert off.data.field(EX.pet).candidates is None and off.data.field(EX.colour).candidates is None
    assert [c.term for c in off.field(EX.colour).suggested] == [EX.red, EX.green] and off.field(EX.pet).suggested == ()
    on = model(shapes, data, EX.x, suggestions=True)
    assert on.data.field(EX.pet).candidates.values == (EX.rex,)
    assert on.data.field(EX.colour).candidates.values == (EX.blue, EX.green, EX.red) and on.data.field(EX.colour).candidates.closed
    assert blank(shapes, data, suggestions=True).field(EX.colour).candidates.values == (EX.blue, EX.green, EX.red)  # a blank form has what the shapes fix


DISJOINT_SHAPES = "ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:friend ; sh:class ex:Person ; sh:disjoint ex:enemy ] ."
FRIEND_DATA = "ex:alice a ex:Person ; ex:enemy ex:bob . ex:bob a ex:Person . ex:carol a ex:Person . ex:dan a ex:Person ."


def test_suggested_candidates_are_tried_on_the_node_once_it_is_loaded_and_unchecked_before():
    shapes = "ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property ex:Pet . ex:Pet sh:path ex:pet ; sh:in ( ex:a ex:b ) ; sh:not [ sh:hasValue ex:a ] ."
    m = model(shapes, "ex:x a ex:T .", EX.x, suggestions=True)
    assert m.data.field(EX.pet).candidates.values == (EX.b,) and m.data.field(EX.pet).candidates.checked
    template = m.field(EX.pet).candidates  # the template has no node: what the field's own constraints name
    assert template.values == (EX.a, EX.b) and not template.checked
    assert blank(shapes, "ex:x a ex:T .", suggestions=True).field(EX.pet).candidates == template


def test_the_candidates_of_the_disjoint_example_are_valid_for_the_node_only_after_load_data():
    form = blank(DISJOINT_SHAPES, FRIEND_DATA, suggestions=True)
    template = form.field(EX.friend).candidates
    assert not template.checked and set(template.values) == {EX.alice, EX.bob, EX.carol, EX.dan}  # no node: bob, alice's enemy, is still offered
    loaded = form.load_data(EX.alice).field(EX.friend).candidates
    assert set(loaded.values) == {EX.alice, EX.carol, EX.dan} and loaded.checked  # bob is alice's enemy
    unchecked = _adapter_candidates(DISJOINT_SHAPES, FRIEND_DATA, focus=None)
    assert set(unchecked.values) == {EX.alice, EX.bob, EX.carol, EX.dan} and not unchecked.checked
    assert form.field(EX.friend).candidates == template


def _adapter_candidates(shapes, data, **kw):
    from starlayer.shacl import candidate_values

    shacl_graph = g(shapes)
    prop = next(iter(shacl_graph.objects(EX.PersonShape, SH["property"])))
    return candidate_values(prop, shacl_graph=shacl_graph, data_graph=g(data), **{"focus": EX.alice, **kw})


def test_a_candidate_that_replaces_the_value_at_max_count_stays():
    shapes = DISJOINT_SHAPES.replace("sh:class ex:Person ;", "sh:class ex:Person ; sh:maxCount 1 ;")
    m = model(shapes, FRIEND_DATA + " ex:alice ex:friend ex:carol .", EX.alice, suggestions=True)
    assert set(m.data.field(EX.friend).candidates.values) == {EX.alice, EX.carol, EX.dan}


def test_suggestions_off_computes_no_candidates_even_with_a_node():
    m = model(DISJOINT_SHAPES, FRIEND_DATA, EX.alice)
    assert m.data.field(EX.friend).candidates is None and m.field(EX.friend).candidates is None


def test_only_valid_is_an_unknown_option_everywhere():
    shapes = g(DISJOINT_SHAPES)
    with pytest.raises(TypeError):
        StarShacl(shapes, only_valid=True)
    with pytest.raises(TypeError):
        StarShacl(shapes).copy(only_valid=True)
    with pytest.raises(TypeError):
        build_form(node_shape=EX.PersonShape, shacl_graph=shapes, only_valid=True)
    assert "only_valid" not in StarShacl.SETTINGS and "only_valid" not in StarShacl(shapes).to_dict()


def test_candidates_to_dict_and_to_json_carry_checked():
    m = model(DISJOINT_SHAPES, FRIEND_DATA, EX.alice, suggestions=True)
    assert m.data.field(EX.friend).candidates.checked is True and m.field(EX.friend).candidates.checked is False
    assert '"checked": true' in m.data.field(EX.friend).candidates.to_json()
    assert m.field(EX.friend).candidates.to_dict()["checked"] is False


def test_field_check_equals_check_value_and_needs_a_node():
    shapes, data = g(SHAPES), g(DATA)
    form = build_form(node_shape=EX.PersonShape, shacl_graph=shapes, data_graph=data)
    field = form.load_data(EX.alice).field(EX.age)
    for value in (literal(31), literal("old")):
        expected = validate_value(EX.Age, EX.alice, value, shacl_graph=shapes, data_graph=data)
        got = field.validate(value)
        assert got.conforms == expected.conforms and [r.identity() for r in got.results] == [r.identity() for r in expected.results]
    assert not field.validate(literal("old")).conforms
    with pytest.raises(ValueError, match="no focus node"):
        form.field(EX.age).validate(literal(31))


def test_value_form_and_members_of_a_list_field():
    shapes = "ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property ex:Tags . ex:Tags sh:path ex:tags ; sh:minListLength 1 ."
    data = 'ex:x a ex:T ; ex:tags ( "b" "a" ) .'
    m = model(shapes, data, EX.x)
    field = m.field(EX.tags)
    assert field.value_structure == _structure(EX.Tags, g(shapes)) == "list"
    (value,) = m.data.field(EX.tags).values
    assert [t.value for t in value.members] == ["b", "a"]  # the list's own order
    assert model(SHAPES, DATA).data.field(EX.age).values[0].members is None


def test_the_callers_graphs_are_unchanged_and_two_calls_are_equal():
    shapes, data, inferred = g(VALUES), g(VDATA), g('ex:x ex:name "Ally" .')
    before = [set(x.triples((None, None, None))) for x in (shapes, data, inferred)]
    one = build_form(node_shape=EX.S, shacl_graph=shapes, data_graph=data, inferred_graph=inferred, suggestions=True)
    two = build_form(node_shape=EX.S, shacl_graph=shapes, data_graph=data, inferred_graph=inferred, suggestions=True)
    one.load_data(EX.x)
    two.load_data(EX.x)
    assert one.to_dict() == two.to_dict()
    assert before == [set(x.triples((None, None, None))) for x in (shapes, data, inferred)]


def test_an_rdflib_graph_or_term_is_refused():
    rdflib = pytest.importorskip("rdflib")
    with pytest.raises(TypeError, match="from_rdflib"):
        build_form(node_shape=EX.PersonShape, shacl_graph=rdflib.Graph(), data_graph=g(DATA))
    with pytest.raises(TypeError, match="from_rdflib"):
        build_form(node_shape=EX.PersonShape, shacl_graph=g(SHAPES), data_graph=rdflib.Graph())
    with pytest.raises(TypeError, match="from_rdflib"):
        build_form(node_shape=EX.PersonShape, shacl_graph=g(SHAPES), data_graph=g(DATA)).load_data(rdflib.URIRef("http://example.org/alice"))


def test_form_held_by_and_form_only_for_leave_a_field_that_is_not_for_the_node_out_of_the_data():
    shapes = """
    ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property ex:Only, ex:Held, ex:All .
    ex:Only sh:path ex:only ; stsh:formOnlyFor ex:Special . ex:Held sh:path ex:held ; stsh:formHeldBy ex:Holder . ex:All sh:path ex:all .
    """
    base = "ex:x a ex:T ; ex:only 1 ; ex:held 1 ; ex:all 1 ."
    assert set(paths(blank(shapes, base))) == {EX.all, EX.held, EX.only}  # the template has every field: there is no node to be for
    assert set(shown(model(shapes, base, EX.x))) == {EX.all, EX.held}  # held: nothing holds it yet
    assert set(shown(model(shapes, base + " ex:x a ex:Special .", EX.x))) == {EX.all, EX.held, EX.only}
    assert set(shown(model(shapes, base + " ex:h sh:parameter ex:x . ex:h a ex:Other .", EX.x))) == {EX.all}
    assert set(shown(model(shapes, base + " ex:h sh:parameter ex:x . ex:h a ex:Holder .", EX.x))) == {EX.all, EX.held}
    typed = model(shapes, base, EX.x, inferred_graph=g("ex:x a ex:Special ."))
    assert EX.only in shown(typed)
    assert model(shapes, base, EX.x).data.field(EX.only) is None  # a field that is not for the node is left out of the data


def test_secondary_fields_go_to_one_collapsed_group_last():
    shapes = "ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property ex:A, ex:B . ex:A sh:path ex:a ; sh:order 5 ; stsh:secondary true . ex:B sh:path ex:b ; sh:order 9 ."
    m = model(shapes, "ex:x a ex:T ; ex:a 1 ; ex:b 1 .", EX.x)
    last = m.items[-1]
    assert [i.path_term for i in m.items[:-1]] == [EX.b] and isinstance(last, FormGroup) and last.collapsed and last.group is None
    assert last.fields[0].secondary and last.label is None


def test_the_template_has_every_field_and_no_values_and_loading_data_leaves_it_unchanged():
    form = blank(EMPTY, EDATA)
    assert set(paths(form)) == {EX.req, EX.opt, EX.have} and form.data is None
    assert all(f.values == () and f.multi is None for f in form.fields)
    before = form.to_dict()["fields"]
    filled = form.load_data(EX.x)
    assert form.data is filled and filled.focus_node == EX.x and filled.field(EX.have).multi is False
    assert form.to_dict()["fields"] == before  # the template does not change: loading another node changes only the data
    again = form.load_data(EX.x)
    assert form.data is again and again is not filled and filled.focus_node == EX.x  # a data object already held is left as it was


def test_load_data_reads_the_data_graph_of_the_build_or_the_one_it_is_given():
    shapes = g(SHAPES)
    form = build_form(node_shape=EX.PersonShape, shacl_graph=shapes)
    with pytest.raises(ValueError, match="needs a data graph"):
        form.load_data(EX.alice)
    got = form.load_data(EX.alice, data_graph=g(DATA))
    assert [v.term.value for v in got.field(EX.name).values] == ["Alice"]
    bound = build_form(node_shape=EX.PersonShape, shacl_graph=shapes, data_graph=g(DATA))
    other = bound.load_data(EX.bob, data_graph=g('ex:bob ex:name "Bob" .'))
    assert [v.term.value for v in other.field(EX.name).values] == ["Bob"]


def test_a_field_is_found_by_its_term_its_text_or_its_key():
    form = blank(COMPLEX)
    seq = form.field("( ex:knows ex:name )")
    assert seq is not None and seq.property_shapes == (EX.Seq,)
    assert form.field("ex:knows/ex:name") is seq  # the same path in SPARQL
    assert form.field("( <http://example.org/knows> <http://example.org/name> )") is seq  # the canonical key
    assert form.field(EX.name).property_shapes == (EX.Plain,) and form.field("ex:name") is form.field(EX.name)
    assert form.field(EX.nowhere) is None and form.field("ex:nowhere") is None


def test_the_method_matches_the_function_and_uses_the_bound_graphs():
    shapes, data = g(SHAPES), g(DATA)
    expected = build_form(node_shape=EX.PersonShape, shacl_graph=shapes, data_graph=data)
    method = StarShacl(source=shapes).build_form(EX.PersonShape, data_graph=data)
    assert [expected.load_data(EX.alice).to_dict(), expected.to_dict()] == [method.load_data(EX.alice).to_dict(), method.to_dict()]
    viewer = build_form(node_shape=EX.PersonShape, shacl_graph=shapes, data_graph=data, role="viewer")
    viewer_method = StarShacl(source=shapes).build_form(EX.PersonShape, data_graph=data, role="viewer")
    assert viewer.load_data(EX.alice).to_dict() == viewer_method.load_data(EX.alice).to_dict()


NO_TARGET = """
ex:S a sh:NodeShape ; sh:property ex:Note, ex:Full, ex:Mail .
ex:Note sh:path ex:note . ex:Full sh:path ex:full ; sh:values [ <http://www.w3.org/ns/shacl-node-expr#pathValues> ex:note ] .
ex:Mail sh:path ex:mail ; sh:defaultValue "a default mail text that is long" .
ex:Long a sh:NodeShape ; sh:minLength 11 .
[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 101 .  # (above the W3C scores, which are always in the catalog)
[] a shui:WidgetScore ; shui:widget shui:TextAreaEditor ; shui:score 109 ; shui:dataGraphShape ex:Long .
"""


def test_computed_and_default_values_do_not_need_the_node_shape_to_target_the_node():
    m = model(NO_TARGET, 'ex:x ex:note "short" .', EX.x, scoring_graph=g(NO_TARGET))
    assert [(v.term.value, v.source) for v in m.data.field(EX.full).values] == [("short", "computed")]
    assert [(v.term.value, v.source) for v in m.data.field(EX.mail).values] == [("a default mail text that is long", "default")]
    assert m.data.field(EX.mail).widget_for(m.data.field(EX.mail).values[0].term) == (SHUI.TextAreaEditor, True)  # the default value has its widget


def test_an_inferred_value_gets_the_widget_its_value_calls_for():
    m = model(
        NO_TARGET, 'ex:x ex:note "short" .', EX.x, scoring_graph=g(NO_TARGET), inferred_graph=g('ex:x ex:note "an inferred note that is long" .'),
    )
    note = m.data.field(EX.note)
    assert [(v.term.value, v.source) for v in note.values] == [("short", "stored"), ("an inferred note that is long", "inferred")]
    assert note.value_dependence == "differs"
    assert {v.value: w for v, w in note.value_widgets.items()}["an inferred note that is long"] == SHUI.TextAreaEditor


def test_with_inferred_triples_everything_is_read_from_the_data_and_the_inferred_triples_together():
    inferred = g('ex:x ex:note "an inferred note that is long" . ex:x ex:extra "e" .')
    m = model(NO_TARGET, 'ex:x ex:note "short" .', EX.x, scoring_graph=g(NO_TARGET), inferred_graph=inferred)
    full = m.data.field(EX.full)
    assert {v.term.value for v in full.values} == {"short", "an inferred note that is long"}  # sh:values reads the inferred triples too
    assert {v.value for v in full.value_widgets} == {v.term.value for v in full.values}  # the widgets and the values are of the same values
    assert [(v.term.value, v.source) for v in m.data.field(EX.note).values] == [("short", "stored"), ("an inferred note that is long", "inferred")]
    assert m.field(EX.extra) is None and m.data.field(EX.extra) is None  # a predicate only the inferred triples have, and no shape covers, is not a field


NAMES = """
ex:S a sh:NodeShape ; sh:property ex:A, ex:B, ex:C .
ex:A sh:path ex:a ; sh:name "Name"@en, "Nom"@fr, "Namn"@sv-FI ; sh:description "About"@en, "A propos"@fr ; sh:group ex:G .
ex:B sh:path ex:b ; sh:name "Only English"@en .
ex:C sh:path ex:c .
ex:G a sh:PropertyGroup ; sh:name "Group"@en, "Groupe"@fr ; sh:description "The group"@en, "Le groupe"@fr .
"""


def test_english_is_the_default_language_and_a_list_puts_the_application_first():
    default = blank(NAMES, "")
    a = default.field(EX.a)
    assert (a.name.value, a.description.value) == ("Name", "About") and default.languages == ("en", "")
    group = next(g for g in default.groups)
    assert (group.label.value, group.description.value) == ("Group", "The group")
    fr = blank(NAMES, "", languages=["fr"])
    assert fr.languages == ("fr", "en", "")  # English is always there after the application's languages
    assert (fr.field(EX.a).name.value, fr.field(EX.a).description.value) == ("Nom", "A propos")
    assert next(g for g in fr.groups).label.value == "Groupe"


def test_a_language_matches_by_basic_filtering_in_any_case_and_a_string_is_a_list_of_one():
    sv = blank(NAMES, "", languages="SV").field(EX.a).name  # sv matches sv-FI, whatever the case of either
    assert sv.value == "Namn" and sv.language.lower() == "sv-fi"
    assert blank(NAMES, "", languages=["de", "fr"]).field(EX.a).name.value == "Nom"  # the first language of the list that any literal has


def test_with_no_literal_in_the_list_the_smallest_language_tag_is_used_and_the_same_everywhere():
    only = "ex:S a sh:NodeShape ; sh:property ex:A, ex:B . ex:A sh:path ex:a ; sh:name 'Zed'@zu, 'Nom'@fr . ex:B sh:path ex:b ; sh:name 'Beta'@zu, 'Bonjour'@fr ."
    m = blank(only, "", languages=["de"])
    assert (m.field(EX.a).name.value, m.field(EX.b).name.value) == ("Nom", "Bonjour")  # fr is the smallest of fr and zu in each, so one language shows
    assert blank(only, "").field(EX.a).name.language == "fr"


def test_a_field_with_no_name_is_labelled_from_its_path():
    m = blank(NAMES, "")
    assert (m.field(EX.b).name.value, m.field(EX.c).name.value, m.field(EX.c).description) == ("Only English", "c", None)
    paths = """
    ex:S a sh:NodeShape ; sh:property ex:P, ex:Q, ex:R, ex:T .
    ex:P sh:path ex:firstName . ex:Q sh:path ( ex:address ex:city ) . ex:R sh:path [ sh:inversePath ex:knows ] . ex:T sh:path ex:mail .
    ex:mail sh:name "Mailbox"@en .
    """
    m = blank(paths, "ex:mail sh:name 'From the data'@en .")
    assert m.field(EX.firstName).name.value == "first name"  # the local name, split into words
    assert next(f for f in m.fields if f.property_shapes == (EX.Q,)).name.value == "address / city"
    assert next(f for f in m.fields if f.property_shapes == (EX.R,)).name.value == "knows (inverse)"
    assert m.field(EX.mail).name.value == "From the data"  # the label of the predicate in the data graph, before the shapes graph
    assert blank(paths, "").field(EX.mail).name.value == "Mailbox"


def test_the_property_that_comes_first_wins_before_any_language_is_looked_for():
    two = """
    ex:S a sh:NodeShape ; sh:property ex:NameA, ex:NameB .
    ex:NameB sh:path ex:name ; sh:order 1 ; sh:name "Namn"@sv .
    ex:NameA sh:path ex:name ; sh:order 2 ; sh:name "Nom"@fr, "Name"@en .
    """
    assert blank(two, "", languages=["fr"]).field(EX.name).name.value == "Namn"  # the first shape with sh:name, then the language among its values
    assert blank(two, "").field(EX.name).name.value == "Namn"
    both = two.replace("ex:NameB sh:path ex:name ; sh:order 1 ;", "ex:NameB sh:path ex:name ; sh:order 1 ; rdfs:label 'Only a label' ;")
    assert blank(both, "", languages=["fr"]).field(EX.name).name.value == "Namn"  # sh:name before rdfs:label, whichever shape has it


CONFIG = """
ex:S a sh:NodeShape ; sh:property ex:A . ex:A sh:path ex:a ; sh:name "Nom"@fr ; rdfs:label "Libelle"@fr, "Label"@en .
ex:Config a shui:Configuration ; shui:labelPreference ( rdfs:label sh:name ) ; shui:languagePreference ( "fr" "de" ) .
"""


def test_the_configuration_gives_the_label_properties_and_the_languages_and_the_call_replaces_the_languages():
    m = blank(CONFIG, "")
    assert m.languages == ("fr", "de", "en", "") and m.field(EX.a).name.value == "Libelle"  # rdfs:label comes first in shui:labelPreference
    assert blank(CONFIG, "", languages=["en"]).field(EX.a).name.value == "Label"


def test_a_label_preference_member_that_is_not_an_iri_is_ignored_and_noted():
    odd = CONFIG.replace("shui:labelPreference ( rdfs:label sh:name )", "shui:labelPreference ( [ sh:inversePath ex:x ] rdfs:label )")
    m = blank(odd, "")
    assert m.field(EX.a).name.value == "Libelle" and any("not an IRI" in n for n in m.notes)


def test_languages_must_be_tags():
    for bad in (1, [1], ["en", None]):
        with pytest.raises(ValueError, match="languages"):
            blank(NAMES, "", languages=bad)


def test_the_form_has_the_label_and_alerts_of_its_node_shape_and_a_field_those_of_its_shapes():
    alerts = """
    ex:S a sh:NodeShape ; rdfs:label "Person"@en, "Personne"@fr ; shui:alert "Check the data"@en, "Verifier"@fr ; sh:property ex:A, ex:A2 .
    ex:A sh:path ex:a ; shui:alert "Be careful"@en, "Attention"@fr ; shui:alertSeverity sh:Warning ; sh:order 1 .
    ex:A2 sh:path ex:a ; shui:alert "Second"@en ; sh:order 2 .
    """
    m = blank(alerts, "", languages=["fr"])
    assert m.label.value == "Personne" and [(a.text.value, a.severity, a.shape) for a in m.alerts] == [("Verifier", SH.Info, EX.S)]
    assert [(a.text.value, a.severity) for a in m.field(EX.a).alerts] == [("Attention", SH.Warning), ("Second", SH.Info)]  # one alert for each shape, in field order
    assert blank(alerts, "").label.value == "Person" and blank(NAMES, "").label.value == "s"  # the local name of an unlabelled node shape


def test_a_result_goes_to_the_value_the_field_the_node_or_the_form():
    shapes = g(SHAPES)
    data = g('ex:alice a ex:Person ; ex:name "A" ; ex:age "old" ; ex:nick "n" . ex:other ex:age "x" .')
    form = build_form(node_shape=EX.PersonShape, shacl_graph=shapes, data_graph=data).load_data(EX.alice, report=validate(data_graph=data, shacl_graph=shapes))
    age = form.field(EX.age)
    assert age.errors and all(r.path == EX.age for r in age.errors)
    assert [v.term.value for v in age.values] == ["old"] and any(v.errors for v in age.values)  # the result about the value "old" is on the value
    assert all(r.focus == EX.alice for r in form.node_errors) and not any(r.path == EX.age for r in form.node_errors)
    assert form.form_errors == ()
    other_shapes = g(SHAPES + " ex:PersonShape sh:targetNode ex:other .")
    other = build_form(node_shape=EX.PersonShape, shacl_graph=other_shapes, data_graph=data).load_data(EX.alice, report=validate(data_graph=data, shacl_graph=other_shapes))
    assert other.form_errors and all(r.focus == EX.other for r in other.form_errors)  # a result about a node the form does not show is not lost


FRIENDS = """
ex:S a sh:NodeShape ; sh:property ex:Friend, ex:Colour, ex:Note .
ex:Friend sh:path ex:friend ; sh:node ex:PersonShape .
ex:Colour sh:path ex:colour ; sh:in ( ex:red ex:green ex:blue ) .
ex:Note sh:path ex:note .
ex:PersonShape a sh:NodeShape ; sh:property ex:Family, ex:Given .
ex:Family sh:path ex:familyName ; shui:propertyRole shui:LabelRole .
ex:Given sh:path ex:givenName .
ex:blue rdfs:label "Bleu"@fr .
"""
FDATA = """
ex:x ex:friend ex:bob, ex:amy, [ ex:givenName "unnamed" ] ; ex:colour ex:red ; ex:note "a note", "une note"@fr .
ex:bob ex:familyName "Smith" ; ex:givenName "Bob" ; rdfs:label "Robert"@en .
ex:amy ex:givenName "Amy" ; rdfs:label "Amelia"@en, "Amelie"@fr .
ex:red rdfs:label "Red"@en, "Rouge"@fr .
"""


def test_a_value_is_labelled_from_the_label_role_then_the_label_properties_then_its_local_name():
    m = model(FRIENDS, FDATA, EX.x, suggestions=True, languages=["fr"])
    labels = {v.term: v.label.value for v in m.data.field(EX.friend).values if v.term in (EX.bob, EX.amy)}
    assert labels == {EX.bob: "Smith", EX.amy: "Amelie"}  # bob: the label role of the node shape of the field; amy has none, so rdfs:label in French
    assert '[ ex:givenName "unnamed" ]' in [v.label.value for v in m.data.field(EX.friend).values]  # a blank node is labelled by its contents
    assert [(v.term.value, v.label.value) for v in m.data.field(EX.note).values] == [("a note", "a note"), ("une note", "une note")]  # a literal is its own text
    assert m.data.field(EX.colour).values[0].label.value == "Rouge"


def test_a_candidate_is_labelled_too_from_the_data_then_the_shapes_graph_then_its_local_name():
    m = model(FRIENDS, FDATA, EX.x, suggestions=True, languages=["fr"])
    assert {t: l.value for t, l in m.data.field(EX.colour).candidate_labels.items()} == {EX.red: "Rouge", EX.green: "green", EX.blue: "Bleu"}
    assert blank(FRIENDS, FDATA, suggestions=True).field(EX.colour).candidate_labels[EX.red].value == "Red"  # a blank form labels its candidates too
    assert model(FRIENDS, FDATA, EX.x).data.field(EX.colour).candidate_labels == {}  # none without suggestions


def test_the_label_role_of_the_shapes_that_target_a_value_counts():
    targeted = FRIENDS.replace("ex:Friend sh:path ex:friend ; sh:node ex:PersonShape .", "ex:Friend sh:path ex:friend .") + " ex:PersonShape sh:targetClass ex:Person ."
    m = model(targeted, FDATA + " ex:bob a ex:Person .", EX.x)
    assert {v.term: v.label.value for v in m.data.field(EX.friend).values if v.term in (EX.bob, EX.amy)} == {EX.bob: "Smith", EX.amy: "Amelia"}


def test_the_focus_node_has_a_label_from_the_label_role_of_the_node_shape_else_like_any_value():
    shapes = FRIENDS + " ex:S sh:property ex:Own . ex:Own sh:path ex:ownName ; shui:propertyRole shui:LabelRole ."
    m = model(shapes, FDATA + ' ex:x ex:ownName "Ex One" .', EX.x)
    assert m.data.focus_node == EX.x and m.data.label.value == "Ex One"
    assert model(FRIENDS, FDATA, EX.bob).data.label.value == "Robert"  # rdfs:label in the data
    assert model(FRIENDS, FDATA, EX.nobody).data.label.value == "nobody"  # the local name
    assert blank(FRIENDS, FDATA).data is None  # a form with no data loaded has no node


def test_an_iri_given_as_text_is_a_node_but_an_rdflib_term_is_not_taken_for_text():
    form = build_form(node_shape=str(EX.PersonShape.value), shacl_graph=g(SHAPES), data_graph=g(DATA))
    assert form.node_shape == EX.PersonShape
    assert form.load_data(str(EX.alice.value)).focus_node == EX.alice


def test_to_json_is_the_template_with_the_data_in_it_and_the_data_alone_has_only_what_is_particular_to_the_node():
    import json

    form = model()
    whole = json.loads(form.to_json())
    assert whole["shape"] == "ex:PersonShape" and whole["role"] == "editor" and whole["languages"] == ["en", ""]
    assert [f["path"] for f in whole["fields"]] == ["ex:name", "ex:age"]
    assert {"name", "description", "order", "group", "min_count", "max_count", "alerts", "suggested", "default_widget", "property_shapes"} <= set(whole["fields"][0])
    assert whole["data"]["focus_node"] == "ex:alice" and whole["data"] == json.loads(form.data.to_json())
    name = whole["data"]["fields"][0]
    assert name["path"] == "ex:name" and [v["value"] for v in name["values"]] == ["Alice"] and name["values"][0]["editable"] is True
    assert "name" not in name and "order" not in name  # labels, order and counts stay in the template
    assert json.loads(blank().to_json())["data"] is None


def test_refresh_builds_the_template_again_and_reads_the_data_of_the_same_node_again():
    shapes = g(SHAPES)
    form = build_form(node_shape=EX.PersonShape, shacl_graph=shapes, data_graph=g(DATA))
    held = form.load_data(EX.alice)
    shapes.add((EX.Age, SH.name, literal("Years")))
    form.refresh()
    assert form.data is not held and form.data.focus_node == EX.alice  # a new data object; the one held is unchanged
    assert [v.term.value for v in held.field(EX.name).values] == ["Alice"]


HIDING = """
ex:S a sh:NodeShape ; sh:property ex:FullName, ex:Name, ex:CreatedBy, ex:CreatedOn, ex:EmployeeId, ex:SalaryBand, ex:PayslipEmail, ex:Phone .
ex:AuditGroup a sh:PropertyGroup ; rdfs:label "Audit" ; shui:hidden true .
ex:PayrollGroup a sh:PropertyGroup ; rdfs:label "Payroll" ; shui:readOnly true .
ex:FullName sh:path ex:fullName ; shui:propertyRole shui:LabelRole ; shui:hidden true .
ex:Name sh:path ex:name ; sh:name "Name" .
ex:CreatedBy sh:path ex:createdBy ; sh:name "Created by" ; sh:group ex:AuditGroup .
ex:CreatedOn sh:path ex:createdOn ; sh:name "Created on" ; sh:group ex:AuditGroup ; shui:hidden false .
ex:EmployeeId sh:path ex:employeeId ; sh:name "Employee ID" ; shui:readOnly true .
ex:SalaryBand sh:path ex:salaryBand ; sh:name "Salary band" ; sh:group ex:PayrollGroup .
ex:PayslipEmail sh:path ex:payslipEmail ; sh:name "Payslip email" ; sh:group ex:PayrollGroup ; shui:readOnly false .
ex:Phone sh:path ex:phone ; sh:name "Phone" .
"""
HDATA = 'ex:ada ex:name "Ada" ; ex:employeeId "E1" ; ex:salaryBand "B3" ; ex:phone "1" ; ex:createdBy "x" ; ex:createdOn "2020" ; ex:fullName "Ada Lovelace" .'


def test_a_hidden_property_shape_or_group_is_left_out_of_the_template_unless_a_shape_in_the_group_says_not_hidden():
    form = model(HIDING, HDATA, EX.ada, shape=EX.S)
    assert EX.fullName not in paths(form) and EX.createdBy not in paths(form)  # hidden itself, and in a hidden group
    assert EX.createdOn in paths(form) and form.field(EX.createdOn).group is None  # shown, ungrouped: the hidden group is not in the form
    assert EX.AuditGroup not in [g.group for g in form.groups]
    assert form.data.label.value == "Ada Lovelace"  # a hidden field still labels the focus node


def test_a_field_is_hidden_only_when_every_property_shape_of_its_path_is():
    both = HIDING + " ex:Other sh:path ex:fullName ; sh:name 'Full name' . ex:S sh:property ex:Other ."
    assert EX.fullName in paths(model(both, HDATA, EX.ada, shape=EX.S))  # one shape of the path is not hidden


def test_read_only_is_set_by_the_shape_or_the_group_and_a_shape_that_says_false_is_not_locked():
    form = model(HIDING, HDATA, EX.ada, shape=EX.S)
    assert {f.path_term: f.read_only for f in form.fields} == {
        EX.createdOn: None, EX.employeeId: True, EX.name: None, EX.payslipEmail: False, EX.salaryBand: True, EX.phone: None,
    }  # None: nothing says; False: the shape opts out of its group
    data = {f.path_term: f for f in form.data.fields}
    assert [(f.read_only, [v.editable for v in f.values], [v.reason for v in f.values]) for f in (data[EX.employeeId], data[EX.salaryBand])] == [
        (True, [False], ["read_only"]),
        (True, [False], ["read_only"]),
    ]
    assert data[EX.phone].read_only is False and data[EX.phone].values[0].editable
    assert not form.field(EX.employeeId).editable and form.field(EX.phone).editable


def test_a_group_inherits_hidden_and_read_only_from_the_group_above():
    nested = HIDING + " ex:Deep a sh:PropertyGroup ; shui:parentGroup ex:PayrollGroup . ex:Phone sh:group ex:Deep ."
    assert model(nested, HDATA, EX.ada, shape=EX.S).field(EX.phone).read_only is True
    hidden = HIDING + " ex:Deep a sh:PropertyGroup ; shui:parentGroup ex:AuditGroup . ex:Name sh:group ex:Deep ."
    assert EX.name not in paths(model(hidden, HDATA, EX.ada, shape=EX.S))


def test_a_viewer_is_not_marked_read_only():
    form = model(HIDING, HDATA, EX.ada, shape=EX.S, role="viewer")
    assert all(f.read_only is None for f in form.fields) and not any(f.read_only for f in form.data.fields)
    assert {v.reason for f in form.data.fields for v in f.values} == {"role"}


EXPRESSIONS = """
ex:S a sh:NodeShape ; sh:property ex:Term, ex:Band .
ex:Term sh:path ex:terminationDate ; sh:name "Termination date" ; shui:hidden [ <http://www.w3.org/ns/shacl-node-expr#pathValues> ex:active ] .
ex:Band sh:path ex:salaryBand ; sh:name "Salary band" ; shui:readOnly [ <http://www.w3.org/ns/shacl-node-expr#pathValues> ex:approved ] .
"""
EXDATA = """
ex:ada ex:active true ; ex:approved true ; ex:salaryBand "B3" ; ex:terminationDate "x" .
ex:alan ex:active false ; ex:approved false ; ex:salaryBand "B2" ; ex:terminationDate "2025-06-30" .
"""


def test_a_node_expression_settles_hidden_and_read_only_when_the_data_is_loaded():
    form = blank(EXPRESSIONS, EXDATA, shape=EX.S)
    template = {f.path_term: (f.read_only, f.data_conditions) for f in form.fields}
    assert template == {EX.terminationDate: (None, True), EX.salaryBand: (None, True)}  # both stay in the template, and say that the data decides
    ada = form.load_data(EX.ada)
    assert ada.field(EX.terminationDate) is None  # hidden for Ada: left out of her data
    assert ada.field(EX.salaryBand).read_only and not ada.field(EX.salaryBand).values[0].editable
    alan = form.load_data(EX.alan)
    assert [v.term.value for v in alan.field(EX.terminationDate).values] == ["2025-06-30"]
    assert alan.field(EX.salaryBand).read_only is False and alan.field(EX.salaryBand).values[0].editable
    assert ada.field(EX.terminationDate) is None and form.data is alan  # the data held earlier is unchanged


READ_ONLY_GRAPHS = "ex:S a sh:NodeShape ; sh:property ex:Mail . ex:Mail sh:path ex:mail ; sh:name 'Mail' . ex:Config a shui:Configuration ; shui:readOnlyGraph ( ex:hr ) ."


def _dataset():
    from starlayer.graph import StarDataset

    ds = StarDataset()
    ds.graph("http://example.org/own").parse(data=PFX + 'ex:ada ex:mail "own@x" .', format="turtle")
    ds.graph("http://example.org/hr").parse(data=PFX + 'ex:ada ex:mail "hr@x", "own@x" .', format="turtle")
    return ds


def test_a_value_that_only_a_read_only_graph_holds_is_locked_and_the_graphs_come_from_the_configuration_or_the_call():
    shapes = g(READ_ONLY_GRAPHS)
    form = build_form(node_shape=EX.S, shacl_graph=shapes, data_graph=_dataset())
    assert json.loads(form.to_json())["read_only_graphs"] == ["ex:hr"]
    values = {v.term.value: (v.editable, v.reason) for v in form.load_data(EX.ada).field(EX.mail).values}
    assert values == {"hr@x": (False, "graph"), "own@x": (True, None)}  # own@x is in a graph that can be edited too
    own = build_form(node_shape=EX.S, shacl_graph=shapes, data_graph=_dataset(), read_only_graphs=[EX.own])
    assert json.loads(own.to_json())["read_only_graphs"] == ["ex:own"]  # the call replaces the configuration
    assert {v.term.value: v.editable for v in own.load_data(EX.ada).field(EX.mail).values} == {"hr@x": True, "own@x": True}


CONFIGURED = """
ex:S a sh:NodeShape ; sh:property ex:A . ex:A sh:path ex:a ; sh:name "A" .
ex:Config a shui:Configuration ; shui:languagePreference ( "en" "de" "" ) ; shui:labelPreference ( <http://www.w3.org/2004/02/skos/core#prefLabel> rdfs:label ) ;
    shui:defaultOrder 0 ; shui:defaultNamespace "http://example.org/new/" ; shui:timeZone "Europe/Vienna" ; shui:readOnlyGraph ( ex:inferred ) .
"""


def _settings(form):
    return {
        "languages": form.languages,
        "label_preference": form.label_preference,
        "default_order": form.default_order,
        "default_namespace": form.default_namespace,
        "time_zone": form.time_zone,
        "read_only_graphs": form.read_only_graphs,
    }


def test_the_form_reports_the_configuration_of_the_shapes_graph_and_a_call_replaces_each_setting():
    import json

    form = blank(CONFIGURED, "")
    assert _settings(form) == {
        "languages": ("en", "de", ""),
        "label_preference": (NS("http://www.w3.org/2004/02/skos/core#").prefLabel, NS("http://www.w3.org/2000/01/rdf-schema#").label),
        "default_order": 0.0,
        "default_namespace": "http://example.org/new/",
        "time_zone": "Europe/Vienna",
        "read_only_graphs": (EX.inferred,),
    }
    record = json.loads(form.to_json())
    assert record["label_preference"] == ["skos:prefLabel", "rdfs:label"] or record["label_preference"][1] == "rdfs:label"
    assert (record["default_order"], record["default_namespace"], record["time_zone"], record["read_only_graphs"]) == (0, "http://example.org/new/", "Europe/Vienna", ["ex:inferred"])
    over = blank(
        CONFIGURED, "", languages="fr", label_preference=str(NS("http://www.w3.org/2000/01/rdf-schema#").label.value), default_order=5, default_namespace="http://example.org/other/",
        time_zone="UTC", read_only_graphs=[],
    )
    assert _settings(over) == {
        "languages": ("fr", "en", ""),
        "label_preference": (NS("http://www.w3.org/2000/01/rdf-schema#").label,),
        "default_order": 5.0,
        "default_namespace": "http://example.org/other/",
        "time_zone": "UTC",
        "read_only_graphs": (),
    }


def test_a_setting_that_nothing_gives_is_none_and_the_json_says_null():
    import json

    plain = blank(SHAPES, "")
    assert (plain.label_preference, plain.default_order, plain.default_namespace, plain.time_zone, plain.read_only_graphs) == (None, None, None, None, ())
    record = json.loads(plain.to_json())
    assert (record["label_preference"], record["default_order"], record["default_namespace"], record["time_zone"]) == (None, None, None, None)


@pytest.mark.parametrize(
    "bad",
    [{"time_zone": "Mars/Base"}, {"default_namespace": "not an iri"}, {"default_order": "first"}, {"default_order": True}, {"label_preference": [1]}],
)
def test_a_bad_setting_in_a_call_is_a_value_error(bad):
    with pytest.raises(ValueError, match=next(iter(bad))):
        blank(SHAPES, "", **bad)


def test_a_bad_setting_in_the_shapes_graph_is_ignored_and_noted():
    form = blank(CONFIGURED.replace('"Europe/Vienna"', '"Nowhere/City"').replace('"http://example.org/new/"', '"nope"'), "")
    assert form.time_zone is None and form.default_namespace is None
    assert any("timeZone" in n and "ignored" in n for n in form.notes) and any("defaultNamespace" in n for n in form.notes)


def test_a_label_role_property_shape_with_sh_values_gives_a_computed_label():
    shapes = """
    ex:S a sh:NodeShape ; sh:property ex:A, ex:Full .
    ex:A sh:path ex:a ; sh:name "A" .
    ex:Full sh:path ex:fullName ; shui:propertyRole shui:LabelRole ; shui:hidden true ; sh:values [ <http://www.w3.org/ns/shacl-node-expr#pathValues> ex:given ] .
    """
    form = model(shapes, 'ex:ada ex:a "x" ; ex:given "Ada L" .', EX.ada, shape=EX.S)
    assert form.data.label.value == "Ada L"  # no ex:fullName in the data: the label is computed by the sh:values of the role's property shape
    stored = model(shapes, 'ex:ada ex:a "x" ; ex:given "Ada L" ; ex:fullName "Ada Lovelace" .', EX.ada, shape=EX.S)
    assert stored.data.label.value == "Ada Lovelace"  # a stored value comes first


def test_a_result_about_a_complex_path_reaches_its_field_and_value_though_the_report_holds_its_own_copy_of_the_path():
    shapes = g(
        "ex:S a sh:NodeShape ; sh:targetNode ex:x ; sh:property ex:Seq, ex:Inv . "
        "ex:Seq sh:path ( ex:knows ex:name ) ; sh:name 'Friend name' ; sh:minLength 5 . "
        "ex:Inv sh:path [ sh:inversePath ex:knows ] ; sh:name 'Known by' ; sh:nodeKind sh:Literal ."
    )
    data = g('ex:x ex:knows ex:y . ex:y ex:name "Y" . ex:z ex:knows ex:x .')
    report = validate(data_graph=data, shacl_graph=shapes)
    assert report.results and all(r.path is not None for r in report.results)
    form = build_form(node_shape=EX.S, shacl_graph=shapes, data_graph=data)
    for given in (report, report.report_graph):
        loaded = form.load_data(EX.x, report=given)
        by_path = {f.path: f for f in loaded.fields}
        seq, inv = by_path["( ex:knows ex:name )"], by_path["[ sh:inversePath ex:knows ]"]
        assert len(seq.errors) == 1 and [len(v.errors) for v in seq.values] == [1]  # found by the path's text, not by the blank node
        assert len(inv.errors) == 1 and [len(v.errors) for v in inv.values] == [1]
        assert loaded.node_errors == ()  # none was left over as an error of the node


def test_a_result_with_a_path_no_field_has_is_an_error_of_the_node():
    shapes = g(SHAPES + " ex:PersonShape sh:property [ sh:path ex:hidden ; shui:hidden true ; sh:minCount 1 ] .")
    data = g(DATA)
    form = build_form(node_shape=EX.PersonShape, shacl_graph=shapes, data_graph=data)
    loaded = form.load_data(EX.alice, report=validate(data_graph=data, shacl_graph=shapes))
    assert [r.path for r in loaded.node_errors] == [EX.hidden]  # the field is hidden, so nothing shows it: the result stays with the node


CHOICES = """
ex:S a sh:NodeShape ; sh:property ex:Type, ex:Title, ex:Employer, ex:Kids .
ex:Type sh:path ex:employmentType ; sh:name "Employment type" ; sh:in ( ex:FullTime ex:PartTime ex:Contractor ex:Bad ) ; sh:class ex:Kind .
ex:Title sh:path ex:jobTitle ; sh:name "Job title" ; sh:datatype xsd:string ; sh:minLength 3 ; shui:suggestedValues ( "Engineer" "Manager" "Hi" 5 ) .
ex:Employer sh:path ex:worksFor ; sh:name "Employer" ; sh:class ex:Organization ; shui:suggestedValues ( ex:Acme ex:Rogue ) .
ex:Kids sh:path ex:kids ; sh:minCount 2 ; shui:suggestedValues ( 1 2 ) .
ex:FullTime rdfs:label "Full time" . ex:PartTime rdfs:label "Part time" . ex:Contractor rdfs:label "Contractor" . ex:Acme rdfs:label "Acme Corp" .
"""
CHOICE_DATA = "ex:FullTime a ex:Kind . ex:PartTime a ex:Kind . ex:Contractor a ex:Kind . ex:Acme a ex:Organization . ex:Rogue a ex:Person ."


def test_choices_are_the_members_of_sh_in_and_suggested_the_suggested_values_each_with_its_label_and_only_what_the_field_accepts():
    form = blank(CHOICES, CHOICE_DATA, shape=EX.S)
    kind = form.field(EX.employmentType)
    assert [(c.term, c.label.value) for c in kind.choices] == [(EX.FullTime, "Full time"), (EX.PartTime, "Part time"), (EX.Contractor, "Contractor")]  # ex:Bad is no ex:Kind
    assert kind.suggested == ()
    assert form.field(EX.jobTitle).choices is None
    assert [(c.term.value, c.label.value) for c in form.field(EX.jobTitle).suggested] == [("Engineer", "Engineer"), ("Manager", "Manager")]  # "Hi" is too short, 5 is no string
    assert [(c.term, c.label.value) for c in form.field(EX.worksFor).suggested] == [(EX.Acme, "Acme Corp")]  # ex:Rogue is a person
    assert [c.term.value for c in form.field(EX.kids).suggested] == ["1", "2"]  # a count of two is not held against one value


def test_without_a_data_graph_nothing_can_be_checked_so_every_member_is_offered():
    form = build_form(node_shape=EX.S, shacl_graph=g(CHOICES))
    assert [c.term for c in form.field(EX.employmentType).choices][-1] == EX.Bad
    assert [c.term for c in form.field(EX.worksFor).suggested] == [EX.Acme, EX.Rogue]


def test_choices_and_suggested_are_in_the_json_with_their_labels():
    import json

    fields = {f["path"]: f for f in json.loads(blank(CHOICES, CHOICE_DATA, shape=EX.S).to_json())["fields"]}
    assert fields["ex:employmentType"]["choices"][0] == {"value": "ex:FullTime", "label": "Full time"} and fields["ex:employmentType"]["suggested"] == []
    assert fields["ex:jobTitle"]["choices"] is None and fields["ex:jobTitle"]["suggested"][0] == {"value": "Engineer", "label": "Engineer"}
    assert fields["ex:worksFor"]["suggested"] == [{"value": "ex:Acme", "label": "Acme Corp"}]


NESTING = """
ex:PersonShape a sh:NodeShape ; rdfs:label "Person" ; sh:property ex:PName, ex:PAddress, ex:PManager, ex:PWorksFor .
ex:PName sh:path ex:name ; sh:name "Name" ; sh:order 1 .
ex:PAddress sh:path ex:address ; sh:name "Address" ; sh:order 2 ; sh:node ex:AddressShape ; shui:editor shui:DetailsEditor .
ex:PManager sh:path ex:manager ; sh:name "Manager" ; sh:order 3 ; sh:node ex:PersonShape ; shui:editor shui:DetailsEditor .
ex:PWorksFor sh:path ex:worksFor ; sh:name "Works for" ; sh:order 4 ; sh:node ex:OrgShape ; shui:editor shui:DetailsEditor .
ex:AddressShape a sh:NodeShape ; rdfs:label "Address" ; sh:property [ sh:path ex:street ; sh:name "Street" ; sh:order 1 ] , [ sh:path ex:city ; sh:name "City" ; sh:order 2 ] .
ex:OrgShape a sh:NodeShape ; sh:property ex:OName, ex:OCeo .
ex:OName sh:path ex:legalName ; sh:name "Legal name" . ex:OCeo sh:path ex:ceo ; sh:name "CEO" ; sh:node ex:PersonShape ; shui:editor shui:DetailsEditor .
"""
NDATA = """
ex:ada ex:name "Ada Lovelace" ; ex:address [ ex:street "12 Example Street" ; ex:city "London" ] ; ex:manager ex:grace ; ex:worksFor ex:acme .
ex:grace ex:name "Grace Hopper" ; ex:manager ex:ada .
ex:acme ex:legalName "Acme" ; ex:ceo ex:linus .
ex:linus ex:name "Linus Torvalds" .
"""


def _nested(**options) -> StarForm:
    return blank(NESTING, NDATA, shape=EX.PersonShape, **options)


def test_a_field_with_a_details_widget_names_its_nested_shape_and_the_form_lists_each_nested_template_once():
    form = _nested()
    assert {f.path_term: f.nested_form for f in form.fields} == {EX.name: None, EX.address: EX.AddressShape, EX.manager: EX.PersonShape, EX.worksFor: EX.OrgShape}
    assert list(form.nested_forms) == [EX.AddressShape, EX.OrgShape]  # the form's own shape needs no entry; a nested template can name more shapes in the same map
    assert [f.path_term for f in form.nested_forms[EX.AddressShape].fields] == [EX.street, EX.city] and form.nested_forms[EX.AddressShape].label.value == "Address"
    import json

    record = json.loads(form.to_json())
    assert {f["path"]: f.get("nested_form") for f in record["fields"]}["ex:address"] == "ex:AddressShape"
    assert set(record["nested_forms"]) == {"ex:AddressShape", "ex:OrgShape"} and "nested_form" not in record["fields"][0]


def test_the_data_of_a_value_holds_the_data_of_its_nested_form_and_a_node_already_in_the_form_is_a_pointer():
    form = _nested()
    data = form.load_data(EX.ada)
    address = data.field(EX.address).values[0]
    assert address.label.value == "(Address)"  # a blank node shown nested is labelled by its shape
    assert [(f.path_term, [v.term.value for v in f.values]) for f in address.form_data.fields] == [(EX.street, ["12 Example Street"]), (EX.city, ["London"])]
    grace = data.field(EX.manager).values[0].form_data
    assert grace.focus_node == EX.grace and grace.shape == EX.PersonShape
    assert grace.field(EX.manager).values[0].form_data == EX.ada  # Grace's manager is Ada, who is the focus node of the form above: just the node
    assert data.field(EX.name).values[0].form_data is None  # a value that is not shown nested has none


def test_load_data_stops_at_max_depth_and_says_so():
    form = _nested()
    data = form.load_data(EX.ada, max_depth=2)
    acme = data.field(EX.worksFor).values[0].form_data  # depth 2
    assert acme.focus_node == EX.acme
    assert acme.field(EX.ceo).values[0].form_data == DEPTH_LIMIT  # Linus would be depth 3
    deep = form.load_data(EX.ada)  # the default is 3
    assert deep.field(EX.worksFor).values[0].form_data.field(EX.ceo).values[0].form_data.focus_node == EX.linus
    assert [v.form_data for v in form.load_data(EX.ada, max_depth=1).field(EX.address).values] == [DEPTH_LIMIT]
    for bad in (0, -1, 1.5, True, "3"):
        with pytest.raises(ValueError, match="max_depth"):
            form.load_data(EX.ada, max_depth=bad)


def test_the_json_of_a_nested_value_has_form_data_as_an_object_a_node_or_depth_limit():
    import json

    data = json.loads(_nested().load_data(EX.ada, max_depth=2).to_json())
    fields = {f["path"]: f for f in data["fields"]}
    assert fields["ex:address"]["values"][0]["form_data"]["shape"] == "ex:AddressShape"
    inside = lambda form_data: {f["path"]: f for f in form_data["fields"]}  # noqa: E731
    grace = inside(fields["ex:manager"]["values"][0]["form_data"])
    assert grace["ex:manager"]["values"][0]["form_data"] == "ex:ada"
    acme = inside(fields["ex:worksFor"]["values"][0]["form_data"])
    assert acme["ex:ceo"]["values"][0]["form_data"] == "depth_limit"
    assert "form_data" not in fields["ex:name"]["values"][0]


def test_inside_a_read_only_field_the_whole_nested_form_is_read_only_whatever_its_own_shapes_say():
    shapes = NESTING.replace("ex:PAddress sh:path ex:address ;", "ex:PAddress sh:path ex:address ; shui:readOnly true ;") + " ex:Open a sh:PropertyShape ."
    shapes = shapes.replace("sh:property [ sh:path ex:street ; sh:name \"Street\" ; sh:order 1 ]", "sh:property [ sh:path ex:street ; sh:name \"Street\" ; shui:readOnly false ; sh:order 1 ]")
    data = blank(shapes, NDATA, shape=EX.PersonShape).load_data(EX.ada).field(EX.address).values[0].form_data
    assert all(f.read_only and not any(v.editable for v in f.values) for f in data.fields)  # a nested field cannot opt back in
    assert {v.reason for f in data.fields for v in f.values} == {"read_only"}


def test_a_blank_node_that_is_not_shown_nested_is_labelled_by_its_contents_and_a_multi_widget_is_named():
    shapes = "ex:S a sh:NodeShape ; sh:property ex:A, ex:T . ex:A sh:path ex:address ; sh:nodeKind sh:BlankNode . ex:T sh:path ex:tags ; shui:viewer shui:ValueTableViewer ."
    form = model(shapes, 'ex:x ex:address [ ex:city "London" ; ex:street "1 Way" ] ; ex:tags "a", "b" .', EX.x, shape=EX.S, role="viewer")
    assert form.data.field(EX.address).values[0].label.value == '[ ex:city "London" ; ex:street "1 Way" ]'
    assert form.field(EX.tags).multi_widget == SHUI.ValueTableViewer and form.field(EX.tags).default_widget == SHUI.ValueTableViewer
    assert form.field(EX.address).multi_widget is None


ROLES = """
ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property ex:PN, ex:PB, ex:PP, ex:PM, ex:PE .
ex:PN sh:path ex:name ; sh:name "Name" ; sh:order 1 ; shui:propertyRole shui:LabelRole .
ex:PB sh:path ex:bio ; sh:name "Short biography" ; sh:order 2 ; shui:propertyRole shui:DescriptionRole .
ex:PP sh:path ex:photo ; sh:name "Photo" ; sh:order 3 ; shui:propertyRole shui:DepictionRole .
ex:PM sh:path [ sh:inversePath ex:manages ] ; sh:name "Manager" ; sh:order 4 ; sh:class ex:Person .
ex:PE sh:path ex:worksFor ; sh:name "Employer" ; sh:order 5 ; sh:class ex:Organization .
ex:OrganizationShape a sh:NodeShape ; rdfs:label "Organization" ; sh:targetClass ex:Organization ; sh:property ex:OL, ex:OS, ex:OLogo .
ex:OL sh:path ex:legalName ; sh:name "Legal name" ; shui:propertyRole shui:LabelRole .
ex:OS sh:path ex:summary ; sh:name "Summary" ; shui:propertyRole shui:DescriptionRole .
ex:OLogo sh:path ex:logo ; sh:name "Logo" ; shui:propertyRole shui:IconRole .
"""
RDATA = """
ex:ada a ex:Person ; ex:name "Ada Lovelace" ; ex:worksFor ex:acme .
ex:acme a ex:Organization ; rdfs:label "ACME" ; ex:legalName "Acme Corporation Ltd" ; ex:summary "Maker of precision instruments." ; ex:logo <https://example.com/img/acme.png> .
"""


def test_the_template_records_which_field_plays_each_role_and_a_form_with_none_has_an_empty_map():
    import json

    form = blank(ROLES, RDATA, shape=EX.PersonShape)
    assert {role.value.rsplit("/")[-1]: f.path for role, f in form.roles.items()} == {"LabelRole": "ex:name", "DescriptionRole": "ex:bio", "DepictionRole": "ex:photo"}
    assert json.loads(form.to_json())["roles"] == {"shui:LabelRole": "ex:name", "shui:DescriptionRole": "ex:bio", "shui:DepictionRole": "ex:photo"}
    assert form.roles[SHUI.LabelRole] is form.field(EX.name)  # the field itself, not a copy
    assert blank(SHAPES, DATA).roles == {} and json.loads(blank(SHAPES, DATA).to_json())["roles"] == {}


def test_a_role_played_by_two_fields_belongs_to_the_first_in_field_order_and_a_qualified_annotation_or_a_role_of_your_own_counts():
    shapes = """
    ex:S a sh:NodeShape ; sh:property ex:A, ex:B, ex:C .
    ex:A sh:path ex:a ; sh:order 2 ; shui:propertyRole shui:LabelRole .
    ex:B sh:path ex:b ; sh:order 1 ; shui:propertyRole [ shui:propertyRole shui:LabelRole ; sh:order 0 ] .
    ex:C sh:path ex:c ; sh:order 3 ; shui:propertyRole ex:MyRole .
    """
    form = blank(shapes, "", shape=EX.S)
    assert {role: f.path for role, f in form.roles.items()} == {SHUI.LabelRole: "ex:b", EX.MyRole: "ex:c"}  # ex:b comes first in the form, and a qualified annotation is a role too


def test_a_hidden_field_is_not_a_field_of_the_form_so_it_plays_no_role_in_the_map_but_still_labels_the_node():
    shapes = ROLES.replace("ex:PN sh:path ex:name ;", "ex:PN sh:path ex:name ; shui:hidden true ;")
    form = model(shapes, RDATA, EX.ada, shape=EX.PersonShape)
    assert SHUI.LabelRole not in form.roles
    assert form.data.label.value == "Ada Lovelace"


def test_a_nested_template_has_roles_of_its_own_and_the_guides_two_forms_are_labelled_by_their_roles():
    import json

    shapes = ROLES.replace("ex:PE sh:path ex:worksFor ;", "ex:PE sh:path ex:worksFor ; sh:node ex:OrganizationShape ; shui:editor shui:DetailsEditor ;")
    form = model(shapes, RDATA, EX.ada, shape=EX.PersonShape)
    record = json.loads(form.to_json())
    assert record["nested_forms"]["ex:OrganizationShape"]["roles"] == {"shui:LabelRole": "ex:legalName", "shui:IconRole": "ex:logo", "shui:DescriptionRole": "ex:summary"}
    assert form.data.label.value == "Ada Lovelace"
    assert form.data.field(EX.worksFor).values[0].label.value == "Acme Corporation Ltd"  # the employer is labelled from its own shape's label role
    acme = model(shapes, RDATA, EX.acme, shape=EX.OrganizationShape)
    assert acme.data.label.value == "Acme Corporation Ltd" and acme.data.field(EX.logo).values[0].label.value == "acme.png"


def widened(shapes, data, node, *, outbound=True, inbound=False):
    """The form of PersonShape after the other shapes of ``node`` were added to a copy of the shapes graph, and the form it was made from."""
    shacl_graph, data_graph = g(shapes), g(data)
    plain = build_form(node_shape=EX.PersonShape, shacl_graph=shacl_graph, data_graph=data_graph)
    extra = shacl_graph.copy()
    for flag, wanted in ((False, outbound), (True, inbound)):
        if wanted:
            for triple in plain.other_shape(node, inbound=flag).triples((None, None, None)):
                extra.add(triple)
    return plain, build_form(node_shape=EX.PersonShape, shacl_graph=extra, data_graph=data_graph)


def test_other_shape_gives_a_field_for_each_predicate_no_field_covers_after_the_template_ones():
    plain, form = widened(SHAPES, DATA, EX.alice)
    assert [f.path for f in plain.fields] == ["ex:name", "ex:age"], "the form it was made from does not change"
    assert [f.path for f in form.fields[:2]] == ["ex:name", "ex:age"]
    others = form.fields[2:]
    assert {f.path_term for f in others} == {EX.nick, NS("http://www.w3.org/1999/02/22-rdf-syntax-ns#").type}
    data = form.load_data(EX.alice)
    nick = data.field(EX.nick)
    assert [v.term.value for v in nick.values] == ["Al"] and form.field(EX.nick).default_widget == SHUI.TextFieldEditor and form.field(EX.nick).name is not None


def test_the_fields_of_other_shape_are_editable_and_survive_refresh():
    _, form = widened(SHAPES, DATA, EX.alice)
    data = form.load_data(EX.alice)
    data.field(EX.nick).add_value("Ally")
    result = form.changes()
    assert [t[2].value for t in result.inserted] == ["Ally"] and result.ok
    form.refresh()
    assert form.data.field(EX.nick) is not None


def test_other_shape_with_nothing_left_over_is_empty():
    form = build_form(node_shape=EX.PersonShape, shacl_graph=g(SHAPES), data_graph=g('ex:bob ex:name "Bob" ; ex:age 4 .'))
    assert len(form.other_shape(EX.bob)) == 0 and len(form.other_shape(EX.bob, inbound=True)) == 0


def test_other_shape_leaves_out_the_predicate_of_a_hidden_field():
    shapes = SHAPES.replace("ex:Age sh:path ex:age ;", "ex:Age sh:path ex:age ; shui:hidden true ;")
    _, form = widened(shapes, DATA, EX.alice)
    assert form.load_data(EX.alice).field(EX.age) is None and EX.age not in {f.path_term for f in form.fields}


def test_other_shape_changes_neither_the_shapes_graph_nor_the_form():
    shacl_graph = g(SHAPES)
    before = len(shacl_graph)
    form = build_form(node_shape=EX.PersonShape, shacl_graph=shacl_graph, data_graph=g(DATA))
    shape = form.other_shape(EX.alice, data_graph=g(DATA))
    assert len(shacl_graph) == before and [f.path for f in form.fields] == ["ex:name", "ex:age"] and len(shape) > 0
    assert all(s == EX.PersonShape or isinstance(s, type(next(iter(shape.triples((None, None, None))))[0])) for s, _p, _o in shape.triples((None, None, None)))


INBOUND_DATA = """
ex:alice ex:name "Alice" ; ex:nick "Al" .
ex:bob ex:name "Bob" ; ex:worksFor ex:alice .
ex:invoice1 ex:billedTo ex:alice .
ex:invoice2 ex:billedTo ex:alice .
"""


def test_inbound_other_shape_gives_a_read_only_field_for_each_predicate_that_points_at_the_node():
    plain, form = widened(SHAPES, DATA + INBOUND_DATA, EX.alice, outbound=False, inbound=True)
    inbound = form.fields[len(plain.fields):]
    assert all(f.read_only for f in inbound)
    data = form.load_data(EX.alice)
    by_path = {f.path: sorted(v.term.value for v in f.values) for f in data.fields[len(plain.fields):]}
    assert by_path == {"[ sh:inversePath ex:billedTo ]": [EX.invoice1.value, EX.invoice2.value], "[ sh:inversePath ex:worksFor ]": [EX.bob.value]}


def test_inbound_other_shape_leaves_out_a_predicate_the_form_already_covers_with_an_inverse_path():
    shapes = SHAPES + "\nex:PersonShape sh:property [ sh:path [ sh:inversePath ex:worksFor ] ] ."
    plain, form = widened(shapes, DATA + INBOUND_DATA, EX.alice, outbound=False, inbound=True)
    assert [f.path for f in form.fields if f.path not in {p.path for p in plain.fields}] == ["[ sh:inversePath ex:billedTo ]"]


def test_inbound_fields_survive_refresh_and_change_nothing_on_save():
    _, form = widened(SHAPES, DATA + INBOUND_DATA, EX.alice, inbound=True)
    form.load_data(EX.alice)
    form.refresh()
    assert {f.path for f in form.data.fields if f.path.startswith("[")} == {"[ sh:inversePath ex:billedTo ]", "[ sh:inversePath ex:worksFor ]"}
    assert form.changes().inserted == () and form.changes().deleted == ()


def test_load_data_tries_the_whole_candidate_list_on_the_node_with_no_page_rule():
    # benchmark 2026-12-30: 2,000 candidates cost about 0.1 s in load_data (against 4 s for the old whole-list search), so no page rule applies there
    data = "ex:alice a ex:Person ; ex:enemy ex:p0 .\n" + "".join(f"ex:p{i} a ex:Person .\n" for i in range(300))
    candidates = model(DISJOINT_SHAPES, data, EX.alice, suggestions=True).data.field(EX.friend).candidates
    assert candidates.checked and len(candidates.values) == 300 and EX.p0 not in candidates.values  # alice and p1..p299
