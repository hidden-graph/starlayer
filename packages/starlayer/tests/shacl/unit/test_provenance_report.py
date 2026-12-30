"""``ProvenanceReport``: the optional provenance record of a validation. The report graph is the Core ``sh:ValidationReport`` only; ``report.provenance`` is ``None``
unless the ``provenance`` setting is on."""

from __future__ import annotations

import datetime as dt
import json
import pickle

import pyoxigraph as ox
import pytest

from starlayer.graph import StarDataset, StarGraph
from starlayer.shacl import ProvenanceReport, StarShacl, ValidationReport, validate, validate_each
from starlayer.shacl.engine import report as report_module

P = "@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . "
SHAPES = P + "ex:S a sh:NodeShape ; sh:targetClass ex:C ; sh:property [ sh:path ex:p ; sh:minCount 1 ] ."
GOOD, BAD = P + "ex:a a ex:C ; ex:p 1 .", P + "ex:a a ex:C ."
SH = "http://www.w3.org/ns/shacl#"
PROV = "http://www.w3.org/ns/prov#"
TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
D, S = ox.NamedNode("http://e/data"), ox.NamedNode("http://e/shapes")


def g(text):
    return StarGraph().parse(data=text, format="turtle")


def processor(**kw):
    return StarShacl(g(SHAPES), **kw)


@pytest.fixture
def clock(monkeypatch):
    moments = iter(dt.datetime(2026, 12, 30, 9, 15, 2 + 2 * i, tzinfo=dt.timezone.utc) for i in range(30))
    monkeypatch.setattr(report_module, "_now", lambda: next(moments))


def test_by_default_there_is_no_provenance_and_the_report_graph_is_the_core_report_only():
    r = processor(data_graph_iri="http://e/data", shapes_graph_iri="http://e/shapes").validate(g(BAD))
    assert isinstance(r, ValidationReport) and r.provenance is None
    predicates = {t[1].value for t in r.report_graph.triples((None, None, None))}
    assert not [p for p in predicates if p.startswith(PROV) or "urn:starlayer" in p] and SH + "usedDataGraph" not in predicates
    assert not list(r.report_graph.triples((None, TYPE, ox.NamedNode(SH + "ShaclActivity")))) and not list(r.report_graph.triples((None, TYPE, ox.NamedNode(SH + "DataGraph"))))


def test_the_default_report_graph_is_byte_identical_across_runs():
    from starlayer.graph import isomorphic

    a, b = processor().validate(g(BAD)), processor().validate(g(BAD))
    assert isomorphic(a.report_graph, b.report_graph) and a.report_text == b.report_text


def test_the_names_are_attributes_of_the_report_with_and_without_provenance():
    for on in (False, True):
        r = processor(provenance=on, data_graph_iri="http://e/data", shapes_graph_resource="http://e/shapes").validate(g(GOOD))
        assert r.data_graph_iri == D and r.shapes_graph_iri == S and (r.provenance is not None) == on
    unnamed = processor().validate(g(GOOD))
    assert unnamed.data_graph_iri is None and unnamed.shapes_graph_iri is None
    ident = validate(data_graph=StarGraph(identifier=D), shacl_graph=g(SHAPES)).data_graph_iri
    assert ident == D  # the graph's own identifier


def test_the_report_text_still_lists_the_names_it_knows():
    text = processor(data_graph_iri="http://e/data", shapes_graph_iri="http://e/shapes").validate(g(GOOD)).report_text
    assert "Used Data Graph: ex:data" in text and "Used Shapes Graph: ex:shapes" in text and "sh:conformsToShapesGraph" in text


def test_the_provenance_refers_back_to_its_report_and_has_the_fields(clock):
    r = processor(provenance=True, data_graph_iri="http://e/data", shapes_graph_iri="http://e/shapes").validate(g(GOOD))
    p = r.provenance
    assert isinstance(p, ProvenanceReport) and p.report is r
    assert (p.data_graph_iri, p.shapes_graph_iri) == (D, S) and p.agent.value.endswith("/shacl")
    assert p.started == dt.datetime(2026, 12, 30, 9, 15, 2, tzinfo=dt.timezone.utc) and p.ended == dt.datetime(2026, 12, 30, 9, 15, 4, tzinfo=dt.timezone.utc)
    assert p.options["metaShacl"] is False and p.options["followImports"] is True and "includeTiming" not in p.options


def test_the_results_graph_has_the_activity_centric_shape(clock):
    r = processor(provenance=True, data_graph_iri="http://e/data", shapes_graph_iri="http://e/shapes").validate(g(GOOD))
    graph = r.provenance.graph
    (activity,) = [s for s, _p, _o in graph.triples((None, TYPE, ox.NamedNode(SH + "ShaclActivity")))]
    assert (activity, ox.NamedNode(PROV + "generated"), next(graph.subjects(TYPE, ox.NamedNode(SH + "ValidationReport")))) in graph
    assert (D, TYPE, ox.NamedNode(SH + "DataGraph")) in graph and (S, TYPE, ox.NamedNode(SH + "ShapesGraph")) in graph
    assert (activity, ox.NamedNode(SH + "usedDataGraph"), D) in graph and (activity, ox.NamedNode(SH + "usedShapesGraph"), S) in graph
    xsd = ox.NamedNode("http://www.w3.org/2001/XMLSchema#dateTime")
    assert (activity, ox.NamedNode(PROV + "startedAtTime"), ox.Literal("2026-12-30T09:15:02Z", datatype=xsd)) in graph
    assert any(p.value.startswith("urn:starlayer:shacl-engine:option:") for p, _o in graph.predicate_objects(activity))
    assert (D, ox.NamedNode(SH + "conformsToShapesGraph"), S) in graph  # both names known and the report conforms
    assert not list(r.report_graph.triples((None, TYPE, ox.NamedNode(SH + "ShaclActivity"))))  # the report's own graph is untouched


def test_conforms_to_shapes_graph_needs_both_names_and_a_conforming_report():
    only = processor(provenance=True, data_graph_iri="http://e/data").validate(g(GOOD)).provenance.graph
    bad = processor(provenance=True, data_graph_iri="http://e/data", shapes_graph_iri="http://e/shapes").validate(g(BAD)).provenance.graph
    assert not list(only.triples((None, ox.NamedNode(SH + "conformsToShapesGraph"), None))) and not list(bad.triples((None, ox.NamedNode(SH + "conformsToShapesGraph"), None)))


def test_the_record_with_no_names_still_has_the_activity_and_the_agent():
    graph = processor(provenance=True).validate(g(GOOD)).provenance.graph
    assert len(list(graph.triples((None, TYPE, ox.NamedNode(SH + "ShaclActivity"))))) == 1 and not list(graph.triples((None, ox.NamedNode(SH + "usedDataGraph"), None)))


def test_to_dict_to_json_and_serialize(clock):
    p = processor(provenance=True, data_graph_iri="http://e/data", shapes_graph_iri="http://e/shapes").validate(g(BAD)).provenance
    d = p.to_dict()
    assert set(d) == {"report", "data_graph", "shapes_graph", "agent", "started", "ended", "options"}
    assert d["data_graph"] == "http://e/data" and d["started"] == "2026-12-30T09:15:02Z" and d["report"]["conforms"] is False and len(d["report"]["results"]) == 1
    assert json.loads(p.to_json()) == json.loads(json.dumps(d)) or json.loads(p.to_json())["data_graph"] == "http://e/data"
    text = p.serialize()
    assert "sh:ShaclActivity" in text and "slopt:metaShacl" in text and "prov:startedAtTime" in text
    assert "ProvenanceReport(" in repr(p) and "ValidationReport(" in repr(p.report)


def test_a_provenance_report_pickles_with_its_report():
    r = processor(provenance=True, data_graph_iri="http://e/data", shapes_graph_iri="http://e/shapes").validate(g(GOOD))
    again = pickle.loads(pickle.dumps(r.provenance))
    assert again.report.provenance is again and again.data_graph_iri == D and again.options == r.provenance.options and again.started == r.provenance.started
    assert again.report.conforms is True and len(again.graph) == len(r.provenance.graph)
    whole = pickle.loads(pickle.dumps(r))
    assert whole.provenance.report is whole and whole.data_graph_iri == D


def test_provenance_is_a_setting_of_the_processor():
    p = processor()
    assert p.provenance is False and "provenance" in StarShacl.SETTINGS and "include_used_configuration" not in StarShacl.SETTINGS
    assert p.copy(provenance=True).provenance is True and p.copy(provenance=True).validate(g(GOOD)).provenance is not None
    assert StarShacl.from_dict(p.copy(provenance=True).to_dict(), source=g(SHAPES)).provenance is True
    with pytest.raises(TypeError):
        p.validate(g(GOOD), provenance=True)  # a setting, not a per-call argument
    with pytest.raises(TypeError):
        processor(include_used_configuration=True)


def test_the_module_function_and_validate_each_take_provenance(clock):
    r = validate(data_graph=g(GOOD), shacl_graph=g(SHAPES), provenance=True)
    assert r.provenance is not None and validate(data_graph=g(GOOD), shacl_graph=g(SHAPES)).provenance is None
    d = StarDataset()
    d.graph(ox.NamedNode("http://e/g1")).parse(data=BAD, format="turtle")
    d.graph(ox.NamedNode("http://e/g2")).parse(data=GOOD, format="turtle")
    reports = validate_each(dataset=d, shacl_graph=g(SHAPES), provenance=True)
    assert {k.value: v.provenance.data_graph_iri.value for k, v in reports.items()} == {"http://e/g1": "http://e/g1", "http://e/g2": "http://e/g2"}
    assert all(v.provenance.report is v for v in reports.values())
    starts = {v.provenance.started for v in reports.values()}
    assert len(starts) == 2
