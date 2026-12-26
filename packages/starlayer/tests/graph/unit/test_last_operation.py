"""``starlayer.RECORD_LAST_OPERATION``: a debugging switch. Off by default; when on, each basic method (and ``infer``) of a graph or a configuration records
``obj.last_operation`` on the CALLING object only."""

from __future__ import annotations

import json

import pyoxigraph as ox
import pytest
import starlayer
from starlayer.graph import ENTAILMENT, StarDataset, StarEntailment, StarGraph
from starlayer.shacl import StarShacl
from starlayer.sparql import StarQuery, StarRuleSet

EX = "http://example.org/"
PFX = f"@prefix ex: <{EX}> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
DATA = PFX + "ex:Dog rdfs:subClassOf ex:Animal . ex:rex a ex:Dog ."
SHAPES = PFX + "ex:S a sh:NodeShape ; sh:targetClass ex:Animal ; sh:property [ sh:path ex:flag ; sh:values ex:yes ] ."
SRL = f"PREFIX ex: <{EX}> RULE {{ ?x ex:seen ex:yes }} WHERE {{ ?x a ex:Animal }}"


@pytest.fixture
def recording():
    starlayer.RECORD_LAST_OPERATION = True
    try:
        yield
    finally:
        starlayer.RECORD_LAST_OPERATION = False


def _graph(make=StarGraph, **kw):
    g = make(**kw)
    g.parse(data=DATA, format="turtle")
    return g


def _shapes():
    s = StarGraph()
    s.parse(data=SHAPES, format="turtle")
    return s


def test_it_is_off_by_default_and_nothing_is_recorded():
    assert starlayer.RECORD_LAST_OPERATION is False
    g = _graph()
    sq = StarQuery("ASK { ?s ?p ?o }")
    g.query(sq)
    sq.query(g)
    g.query("ASK { ?s ?p ?o }")
    assert g.last_operation is None and sq.last_operation is None


def test_a_graph_call_records_on_the_graph_only(recording):
    g = _graph(entailment=ENTAILMENT.RDFS)
    sq = StarQuery("ASK { ?s ?p ?o }")
    g.query(sq)
    assert g.last_operation.method == "query" and sq.last_operation is None
    shown = g.last_operation.to_dict()
    assert shown["method"] == "StarQuery.query" and shown["settings"]["source"] == sq.source  # the processor object's method and settings
    assert shown["target"]["type"] == "StarGraph" and shown["target"]["entailment"]["regimes"] == [ENTAILMENT.RDFS.value]  # the graph and what it holds
    assert set(shown) == {"method", "settings", "target"}


def test_a_processor_call_records_on_the_processor_only_and_has_the_same_shape(recording):
    g = _graph(entailment=ENTAILMENT.RDFS)
    sq = StarQuery("ASK { ?s ?p ?o }", entailment=ENTAILMENT.RDFS)
    sq.query(g)
    assert sq.last_operation.method == "query" and g.last_operation is None
    shown = sq.last_operation.to_dict()
    assert shown["method"] == "StarQuery.query" and shown["settings"]["source"] == sq.source
    assert shown["settings"]["entailment"] == [ENTAILMENT.RDFS.value]  # a StarQuery shows a regime shorthand as the list of regimes
    assert shown["target"]["type"] == "StarGraph" and shown["target"]["triples"] == len(g)


@pytest.mark.parametrize("make", [StarGraph, StarDataset])
def test_every_basic_method_records_on_the_caller_both_ways(recording, make):
    g, other = _graph(make), _graph(make)
    rules, processor = StarRuleSet(SRL), StarShacl(_shapes())
    sq, up = StarQuery("ASK { ?s ?p ?o }"), StarQuery(f"INSERT DATA {{ <{EX}n> <{EX}p> <{EX}m> }}")
    for graph_call, config_call, config, name in (
        (lambda: g.query(sq), lambda: sq.query(other), sq, "query"),
        (lambda: g.update(up), lambda: up.update(other), up, "update"),
        (lambda: g.apply_srl_rules(rules), lambda: rules.apply_srl_rules(other), rules, "apply_srl_rules"),
        (lambda: g.apply_shacl_rules(processor), lambda: processor.apply_shacl_rules(other), processor, "apply_shacl_rules"),
        (lambda: g.validate(processor), lambda: processor.validate(other), processor, "validate"),
    ):
        g.last_operation = other.last_operation = None
        object.__setattr__(config, "last_operation", None)
        graph_call()
        assert g.last_operation.method == name and config.last_operation is None, name
        assert g.last_operation.to_dict()["settings"] == config.to_dict(), name
        g.last_operation = None
        config_call()
        assert config.last_operation.method == name and g.last_operation is None and other.last_operation is None, name
        assert config.last_operation.to_dict()["target"]["type"] == make.__name__, name
        assert config.last_operation.to_dict()["method"] == f"{type(config).__name__}.{name}", name


def test_text_and_infer_are_recorded(recording):
    g = _graph()
    g.query("ASK { ?s ?p ?o }")
    assert g.last_operation.to_dict()["settings"] == {"source": "ASK { ?s ?p ?o }"} and g.last_operation.to_dict()["method"] == "StarQuery.query"
    g.apply_srl_rules(SRL)
    assert g.last_operation.method == "apply_srl_rules" and g.last_operation.to_dict()["method"] == "StarRuleSet.apply_srl_rules"
    g.infer(ENTAILMENT.RDFS)
    shown = g.last_operation.to_dict()
    assert g.last_operation.method == "infer" and shown["method"] == "StarGraph.infer" and shown["settings"]["entailment"]["regimes"] == [ENTAILMENT.RDFS.value]
    g.infer()
    assert g.last_operation.to_dict()["settings"]["entailment"]["regimes"] == []  # the graph holds none


def test_a_chained_call_names_both_sides(recording):
    held = StarEntailment(ENTAILMENT.RDFS)
    g = _graph(entailment=held)
    g.infer(ENTAILMENT["OWL-RDF-Based"], mode="delta")
    shown = g.last_operation.to_dict()
    assert shown["target"]["entailment"]["regimes"] == [ENTAILMENT.RDFS.value]  # the held one is part of the target
    assert shown["settings"]["entailment"]["regimes"] == [ENTAILMENT["OWL-RDF-Based"].value]  # and the one chained over it is the call's


def test_to_json_works_and_a_later_call_replaces_the_record(recording):
    g = _graph()
    g.query("ASK { ?s ?p ?o }")
    first = g.last_operation
    assert json.loads(first.to_json())["method"] == "StarQuery.query"
    g.update(f"INSERT DATA {{ <{EX}n> <{EX}p> <{EX}m> }}")
    assert g.last_operation is not first and g.last_operation.method == "update"
    starlayer.RECORD_LAST_OPERATION = False
    g.query("ASK { ?s ?p ?o }")
    assert g.last_operation.method == "update"  # off: nothing replaced, nothing recorded
