"""``candidate_values``, ``validate_value`` and ``explain_widgets`` read the data graph as ``validate()`` does: through the entailment view and with the
``rules`` setting, as a module function (keywords) and as a ``StarShacl`` method (the processor's settings). The call that names neither takes the old path."""

from __future__ import annotations

import inspect

import pytest
from starlayer.graph import StarGraph
from starlayer.graph.entailment import ENTAILMENT
from starlayer.shacl import (
    StarShacl,
    build_form,
    candidate_values,
    validate_value,
    explain_widgets,
    select_widgets,
    target_nodes,
)
from starlayer.shacl.engine.terms import NS

EX = NS("http://example.org/")
SHUI = NS("http://www.w3.org/ns/shacl-ui/")
PFX = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix shui: <http://www.w3.org/ns/shacl-ui/> . "
)
RULES = """
ex:Infer a sh:NodeShape ; sh:targetClass ex:Emp ;
    sh:rule [ a sh:TripleRule ; sh:predicate rdf:type ; sh:object ex:Person ] .
ex:Form a sh:NodeShape ; sh:property ex:FriendP .
ex:FriendP sh:path ex:friend ; sh:class ex:Person .
[] a shui:WidgetScore ; shui:widget shui:RichTextEditor ; shui:score 99 ; shui:dataGraphShape [ sh:class ex:Person ] .
"""
DECLARED = "ex:G sh:entailment sh:RulesEntailment . "
RULES_DATA = "ex:bob a ex:Emp . ex:alice a ex:Person ."
RDFS_SHAPES = "ex:Form a sh:NodeShape ; sh:property ex:PetP . ex:PetP sh:path ex:pet ; sh:class ex:Animal . [] a shui:WidgetScore ; shui:widget shui:RichTextEditor ; shui:score 99 ; shui:dataGraphShape [ sh:class ex:Animal ] ."
RDFS_DATA = "ex:Dog rdfs:subClassOf ex:Animal . ex:barks rdfs:domain ex:Dog . ex:rex ex:barks true . ex:owner a ex:Person ."
SETTINGS = [(True, False, True), (False, False, False), ("auto", False, False), (True, True, True), (False, True, False), ("auto", True, True)]


def g(turtle: str) -> StarGraph:
    return StarGraph().parse(data=PFX + turtle, format="turtle")


def _explains(trace) -> bool:
    return any(c.widget == SHUI.RichTextEditor and c.outcome != "not matched" for c in trace.candidates)


def _function_reads(kind: str, shapes, data, **settings) -> bool:
    prop, other = (EX.FriendP, EX.bob) if kind == "rules" else (EX.PetP, EX.rex)
    shacl_graph = shapes
    got = candidate_values(prop, shacl_graph=shacl_graph, data_graph=data, **settings)
    checked = validate_value(prop, EX.alice if kind == "rules" else EX.owner, other, shacl_graph=shacl_graph, data_graph=data, **settings).conforms
    traced = explain_widgets(
        node_shape=EX.Form, property_shape=prop, shacl_graph=shacl_graph, scoring_graph=shacl_graph, role="editor", value_node=other, data_graph=data,
        widget=SHUI.RichTextEditor, **settings,
    )
    assert (other in got.values) is checked is _explains(traced)  # the three agree
    return checked


def _method_reads(kind: str, p: StarShacl, data) -> bool:
    prop, other = (EX.FriendP, EX.bob) if kind == "rules" else (EX.PetP, EX.rex)
    got = p.candidate_values(prop, data_graph=data)
    checked = p.validate_value(prop, EX.alice if kind == "rules" else EX.owner, other, data_graph=data).conforms
    traced = p.explain_widgets(node_shape=EX.Form, property_shape=prop, role="editor", value_node=other, data_graph=data, widget=SHUI.RichTextEditor)
    assert (other in got.values) is checked is _explains(traced)
    return checked


@pytest.mark.parametrize(("rules", "declared", "runs"), SETTINGS)
def test_the_functions_apply_the_rules_setting(rules, declared, runs):
    shapes = g(RULES + (DECLARED if declared else ""))
    assert _function_reads("rules", shapes, g(RULES_DATA), rules=rules) is runs


@pytest.mark.parametrize(("rules", "declared", "runs"), SETTINGS)
def test_the_methods_apply_the_processors_rules_setting(rules, declared, runs):
    assert _method_reads("rules", StarShacl(g(RULES + (DECLARED if declared else "")), scoring_graph=g(RULES), rules=rules), g(RULES_DATA)) is runs


def test_the_functions_apply_an_entailment_regime():
    shapes, data = g(RDFS_SHAPES), g(RDFS_DATA)
    assert _function_reads("rdfs", shapes, data) is False
    assert _function_reads("rdfs", shapes, data, entailment=ENTAILMENT.RDFS) is True
    assert _function_reads("rdfs", g(RDFS_SHAPES + "ex:G sh:entailment <http://www.w3.org/ns/entailment/RDFS> ."), data) is True  # the shapes graph's own regime


def test_the_methods_apply_the_processors_entailment():
    shapes, data = g(RDFS_SHAPES), g(RDFS_DATA)
    assert _method_reads("rdfs", StarShacl(shapes, scoring_graph=shapes), data) is False
    assert _method_reads("rdfs", StarShacl(shapes, scoring_graph=shapes, entailment=ENTAILMENT.RDFS), data) is True


def test_a_checked_candidate_is_tried_on_the_entailed_node_and_nothing_is_written_to_the_data_graph():
    shapes, data = g(RDFS_SHAPES), g(RDFS_DATA)
    before = set(data.triples((None, None, None)))
    got = candidate_values(EX.PetP, shacl_graph=shapes, data_graph=data, focus=EX.owner, entailment=ENTAILMENT.RDFS)
    assert got.checked and EX.rex in got.values
    validate_value(EX.PetP, EX.owner, EX.rex, shacl_graph=shapes, data_graph=data, entailment=ENTAILMENT.RDFS)
    assert set(data.triples((None, None, None))) == before


def test_a_form_search_and_check_read_what_build_form_inferred():
    shapes, data = g(RDFS_SHAPES), g(RDFS_DATA)
    form = build_form(node_shape=EX.Form, shacl_graph=shapes, data_graph=data, entailment=ENTAILMENT.RDFS, suggestions=True)
    form.load_data(EX.owner)
    assert [v.term for v in form.search(EX.pet).values] == [EX.rex]  # rex is an Animal only by entailment
    assert form.data.field(EX.pet).validate(EX.rex).conforms
    plain = build_form(node_shape=EX.Form, shacl_graph=shapes, data_graph=data, suggestions=True)
    plain.load_data(EX.owner)
    assert plain.search(EX.pet).values == () and not plain.data.field(EX.pet).validate(EX.rex).conforms


def test_a_form_search_reads_what_the_rules_inferred():
    shapes, data = g(RULES + DECLARED), g(RULES_DATA)
    form = build_form(node_shape=EX.Form, shacl_graph=shapes, data_graph=data)
    form.load_data(EX.alice)
    assert {v.term for v in form.search(EX.friend).values} == {EX.alice, EX.bob}
    off = build_form(node_shape=EX.Form, shacl_graph=shapes, data_graph=data, rules=False)
    off.load_data(EX.alice)
    assert {v.term for v in off.search(EX.friend).values} == {EX.alice}


def test_the_siblings_and_the_three_functions_have_the_same_settings():
    settings = {"entailment", "rules", "imports_loader", "follow_imports"}
    for function in (candidate_values, validate_value, explain_widgets, select_widgets, target_nodes):
        assert settings <= set(inspect.signature(function).parameters), function.__name__
    for method in ("candidate_values", "validate_value", "explain_widgets", "select_widgets", "target_nodes"):
        assert not settings & set(inspect.signature(getattr(StarShacl, method)).parameters), method  # a method takes none: the processor's
