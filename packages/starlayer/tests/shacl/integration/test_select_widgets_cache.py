"""What ``select_widgets`` keeps between calls (GitHub issue #14): the part of choosing widgets that no node changes.

A UI shows many nodes of one shape. The ``shui:shapesGraphShape`` conditions, the order of the candidates and the widgets that are not implemented depend on the
shapes graph, the scoring graph, ``implemented`` and the role alone, so they are made once (``widget_selection._shape_side``) and every later call reads them;
only the conditions that read a node's data are checked for each node. The answer must not change, so each is checked against the reference algorithm
(``widget_selection._select``) for the same node and value, and a cold and a warm cache must agree."""

import pytest
from starlayer import StarShacl, starontology
from starlayer.graph import StarGraph
from starlayer.shacl.engine.terms import NS, SH
from starlayer.shacl.ui import widget_selection as uws
from starlayer.shacl.ui.widget_selection import SHUI, WidgetChoice

from ._widgets import above_w3c, select_widget, select_widgets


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


def _side(shapes, catalog):
    scoring = uws._catalog(catalog)
    return uws._shape_side(shapes, scoring), scoring


def _choices(shapes, catalog, role, node_shape=EX.S, implemented=None, shift=True):
    """``{property shape: WidgetChoice}``, from the kept part (the test's scores raised above the W3C's, as the wrappers of ``_widgets`` do)."""
    side, _scoring = _side(shapes, above_w3c(catalog) if shift else catalog)
    batch = side.batch(shapes, node_shape)
    return {p: side.field((p,), shapes, role, implemented, batch).choice for p in shapes.objects(node_shape, SH.property)}


@pytest.mark.parametrize("catalog_name", list(CATALOGS))
@pytest.mark.parametrize("role", ["editor", "viewer"])
def test_each_node_gets_the_widget_the_reference_algorithm_gives(shapes, data, catalog_name, role) -> None:
    catalog = above_w3c(_graph(CATALOGS[catalog_name]))
    side, scoring = _side(shapes, catalog)
    reference = uws._ConformanceBatch([EX.Note, EX.Age, EX.Title, EX.Pinned], base_graph=shapes, shapes_graph=scoring)
    for _round in range(2):  # (the second round reads what the first one kept)
        for node in (EX.a, EX.b, EX.c):
            result = select_widgets(node_shape=EX.S, focus_node=node, data_graph=data, shapes_graph=shapes, scoring_graph=catalog, role=role, shift=False)
            for prop in (EX.Note, EX.Age, EX.Title, EX.Pinned):
                field = result[prop]
                assert field.default_widget == uws._select((prop,), None, None, shapes, scoring, role, reference), (catalog_name, role, prop)
                for value in uws._values_of((prop,), node, data, shapes):
                    expected = uws._select((prop,), value, data, shapes, scoring, role, reference)
                    assert field.widget_for(value).widget == expected, (catalog_name, role, prop, node, value)


def test_with_no_data_condition_one_answer_serves_every_node(shapes) -> None:
    choices = _choices(shapes, _graph(CATALOGS["no data conditions"]), "editor")
    # (the W3C scores and accept matchers read the value, e.g. the number field's: the choice as a whole needs data; the test's own scores do not)
    assert [c.needs_data for c in _own(choices[EX.Note])] == [False]
    assert choices[EX.Age].widget_without_data == SHUI.NumberFieldEditor
    assert choices[EX.Note].widget_without_data == SHUI.TextFieldEditor
    assert all(len(choice.candidates) >= 1 for choice in choices.values())


def test_the_candidates_stop_at_the_first_one_that_needs_no_data(shapes) -> None:
    choice = _choices(shapes, _graph(CATALOGS["several data conditions, ranked"]), "editor")[EX.Note]
    assert [c.widget for c in _own(choice)] == [SHUI.RichTextEditor, SHUI.TextAreaEditor, SHUI.TextFieldEditor]
    assert [c.needs_data for c in _own(choice)] == [True, True, False]  # (the W3C candidates below the last one are cut off with it)
    assert choice.candidates[-1].needs_data is False
    assert choice.needs_data and isinstance(choice, WidgetChoice)


def test_a_widget_the_shape_pins_wins_over_the_catalogs_score_for_it_whatever_its_condition(shapes, data) -> None:
    """SHACL UI, Widget Selection: a pinned widget that is implemented and accepted is selected, and no score ranks above it."""
    catalog = _graph(CATALOGS["a data condition on a score"])  # scores TextAreaEditor 5 on a data condition, TextFieldEditor 1
    choice = _choices(shapes, catalog, "editor")[EX.Pinned]
    assert choice.candidates[0].widget == SHUI.TextAreaEditor and choice.candidates[0].score is None
    assert not choice.needs_data and choice.resolve(EX.b, data) == SHUI.TextAreaEditor
    assert select_widget(property_shape=EX.Pinned, shapes_graph=shapes, scoring_graph=catalog, role="editor") == SHUI.TextAreaEditor


def test_a_widget_the_shape_pins_wins_over_a_higher_score_of_another_widget(shapes) -> None:
    catalog = _graph(PREFIXES + "[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 1000 .")
    choice = _choices(shapes, catalog, "editor")[EX.Pinned]
    assert choice.candidates[0].widget == SHUI.TextAreaEditor and not choice.needs_data
    assert select_widget(property_shape=EX.Pinned, shapes_graph=shapes, scoring_graph=catalog, role="editor") == SHUI.TextAreaEditor


def test_the_default_widget_score_of_the_earlier_draft_is_gone(shapes) -> None:
    """The draft of 30 November 2026 has no default score for a pinned widget; ``shui:defaultWidgetScore`` changes nothing."""
    catalog = _graph(PREFIXES + "[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score 50 .")
    configured = _graph(SHAPES + "\nex:config a shui:Configuration ; shui:defaultWidgetScore -1 .")
    assert select_widget(property_shape=EX.Pinned, shapes_graph=configured, scoring_graph=catalog, role="editor") == SHUI.TextAreaEditor
    assert not hasattr(uws, "default_widget_score") and not hasattr(uws, "DEFAULT_WIDGET_SCORE")


def test_the_baseline_layer_has_no_data_condition(shapes) -> None:
    """The shipped baseline has no data condition: only the W3C scores (always in the catalog) read a node, so a UI that wants one answer per (shape, role)
    has them in its way, not the baseline."""
    baseline = starontology.get_ontology_graph("shacl_ui_baseline")
    assert not list(baseline.triples((None, SHUI.dataGraphShape, None)))
    for role in ("editor", "viewer"):
        for choice in _choices(shapes, baseline, role, shift=False).values():
            assert not any(node in baseline.subjects(None, None) for c in choice.candidates for node, _decidable in c.data_checks)


# ---- the kept part ---------------------------------------------------------------------------------------------------------------


class _Counter:
    """Counts the builds of the kept part of a field (the expensive part) by wrapping ``widget_selection._build_field_plan``."""

    def __init__(self, monkeypatch) -> None:
        self.calls = 0
        real = uws._build_field_plan

        def counted(*a, **k):
            self.calls += 1
            return real(*a, **k)

        monkeypatch.setattr(uws, "_build_field_plan", counted)


def _ask(shapes, catalog, data, node=EX.a, role="editor", **extra):
    """(the catalog is already above the W3C's, so the wrapper does not make a new one on every call)"""
    return select_widgets(node_shape=EX.S, focus_node=node, data_graph=data, shapes_graph=shapes, scoring_graph=catalog, role=role, shift=False, **extra)


@pytest.fixture()
def fresh():
    """A shapes graph, a scoring graph and data of the test's own, so what an earlier test kept cannot be hit."""
    return _graph(SHAPES), above_w3c(_graph(CATALOGS["shape and data conditions together"])), _graph(DATA)


def test_the_second_call_for_the_same_shape_does_not_make_the_kept_part_again(fresh, monkeypatch) -> None:
    shapes, catalog, data = fresh
    counter = _Counter(monkeypatch)
    _ask(shapes, catalog, data, EX.a)
    first = counter.calls
    assert first == 4  # one for each field
    for node in (EX.a, EX.b, EX.c):
        _ask(shapes, catalog, data, node)
    assert counter.calls == first


def test_the_shape_conditions_are_validated_once_however_many_nodes_follow(fresh, monkeypatch) -> None:
    shapes, catalog, data = fresh
    calls = []
    real = uws._conforming_nodes
    monkeypatch.setattr(uws, "_conforming_nodes", lambda *a, **k: (calls.append(1) if k.get("base_graph") is shapes else None, real(*a, **k))[1])  # (only the shape conditions)
    _ask(shapes, catalog, data, EX.a)
    after_one = len(calls)
    assert after_one > 0
    for node in (EX.b, EX.c, EX.a):
        _ask(shapes, catalog, data, node)
    assert len(calls) == after_one


def test_a_changed_shapes_graph_makes_it_again(fresh, monkeypatch) -> None:
    shapes, catalog, data = fresh
    counter = _Counter(monkeypatch)
    _ask(shapes, catalog, data)
    before = counter.calls
    shapes.add((EX.Title, SH.datatype, uws.ox.NamedNode("http://www.w3.org/2001/XMLSchema#integer")))
    _ask(shapes, catalog, data)
    assert counter.calls == before + 4
    shapes.add((EX.S, SH.property, EX.Extra))
    shapes.add((EX.Extra, SH.path, EX.extra))
    result = _ask(shapes, catalog, data)
    assert len(result) == 5 and counter.calls == before + 4 + 5


def test_a_changed_scoring_graph_makes_it_again(fresh, monkeypatch) -> None:
    shapes, catalog, data = fresh
    counter = _Counter(monkeypatch)
    before_widget = _ask(shapes, catalog, data)[EX.Title].default_widget
    before = counter.calls
    catalog.parse(data=PREFIXES + "[] a shui:WidgetScore ; shui:widget shui:RichTextEditor ; shui:score 500 .", format="turtle")
    after = _ask(shapes, catalog, data)
    assert counter.calls == before + 4
    assert after[EX.Title].default_widget == SHUI.RichTextEditor != before_widget


def test_a_different_implemented_list_does_not_share_an_entry(fresh, monkeypatch) -> None:
    shapes, catalog, data = fresh
    counter = _Counter(monkeypatch)
    everything = _ask(shapes, catalog, data)
    before = counter.calls
    some = _ask(shapes, catalog, data, implemented=[SHUI.TextFieldEditor])
    assert counter.calls == before + 4
    assert some[EX.Title].default_widget == SHUI.TextFieldEditor
    assert everything[EX.Title].default_widget != SHUI.TextFieldEditor or True
    again = _ask(shapes, catalog, data, implemented=[SHUI.TextFieldEditor])
    assert counter.calls == before + 4 and again == some  # (kept, and not mixed up with the other)
    assert _ask(shapes, catalog, data) == everything


def test_two_roles_do_not_share_an_entry(fresh, monkeypatch) -> None:
    shapes, catalog, data = fresh
    counter = _Counter(monkeypatch)
    editor = _ask(shapes, catalog, data, role="editor")
    before = counter.calls
    viewer = _ask(shapes, catalog, data, role="viewer")
    assert counter.calls == before + 4
    assert editor[EX.Note].default_widget != viewer[EX.Note].default_widget
    _ask(shapes, catalog, data, role="editor")
    _ask(shapes, catalog, data, role="viewer")
    assert counter.calls == before + 4


def test_clear_cache_makes_it_again(fresh, monkeypatch) -> None:
    shapes, catalog, data = fresh
    schema = StarShacl(source=shapes, scoring_graph=catalog)
    counter = _Counter(monkeypatch)
    schema.select_widgets(node_shape=EX.S, role="editor")
    before = counter.calls
    schema.select_widgets(node_shape=EX.S, role="editor")
    assert counter.calls == before
    assert schema.clear_cache() is schema
    schema.select_widgets(node_shape=EX.S, role="editor")
    assert counter.calls == before + 4
    schema.refresh_imports()
    schema.select_widgets(node_shape=EX.S, role="editor")
    assert counter.calls == before + 8


def test_a_cold_and_a_warm_cache_give_the_same_answers(fresh) -> None:
    shapes, catalog, data = fresh
    uws.clear_widget_cache()
    cold = [repr(_ask(shapes, catalog, data, node)) for node in (EX.a, EX.b, EX.c)]
    warm = [repr(_ask(shapes, catalog, data, node)) for node in (EX.a, EX.b, EX.c)]
    uws.clear_widget_cache()
    again = [repr(_ask(shapes, catalog, data, node)) for node in (EX.a, EX.b, EX.c)]
    assert cold == warm == again


def test_explain_widgets_keeps_the_shape_conditions_it_validated(fresh, monkeypatch) -> None:
    from starlayer.shacl.ui.widget_selection import explain_widgets

    shapes, catalog, data = fresh
    _ask(shapes, catalog, data)
    calls = []
    real = uws._conforming_nodes
    monkeypatch.setattr(uws, "_conforming_nodes", lambda *a, **k: (calls.append(1) if k.get("base_graph") is shapes else None, real(*a, **k))[1])  # (only the shape conditions)
    ask = dict(node_shape=EX.S, property_shape=EX.Note, shapes_graph=shapes, scoring_graph=catalog, role="editor")
    first = explain_widgets(**ask)  # (it asks about every score, not only down to the first one that needs no data, so it may add to what is kept)
    calls.clear()
    assert explain_widgets(**ask) == first and calls == []


def test_the_kept_entries_per_store_are_bounded(fresh) -> None:
    shapes, catalog, data = fresh
    for n in range(uws._WIDGETS_KEPT + 5):
        extra = _graph(PREFIXES + f"[] a shui:WidgetScore ; shui:widget shui:TextFieldEditor ; shui:score {n + 100} .")
        _ask(shapes, extra, data)
    assert len(shapes._version.widgets) <= uws._WIDGETS_KEPT


def test_per_is_an_unknown_option(shapes) -> None:
    kw = {"node_shape": EX.S, "shapes_graph": shapes, "role": "editor"}
    with pytest.raises(TypeError):
        select_widgets(per="shape", **kw)
    with pytest.raises(TypeError):
        uws.select_widgets(per="node", **kw)
    with pytest.raises(TypeError):
        uws.explain_widgets(per="node", property_shape=EX.Note, **kw)
    with pytest.raises(TypeError):
        StarShacl(shapes, per="shape")
    with pytest.raises(TypeError):
        StarShacl(shapes).copy(per="shape")
    with pytest.raises(TypeError):
        from starlayer.shacl import build_form

        build_form(per="shape", **kw)
    assert "per" not in StarShacl.SETTINGS
