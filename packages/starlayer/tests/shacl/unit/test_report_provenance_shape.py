"""The report graph's provenance: the activity carries the options of the run as ``slopt:`` properties (no ``sh:usedConfiguration``), the used graphs are typed, and
the activity has ``prov:startedAtTime`` / ``prov:endedAtTime`` (a plain report has no activity, so it stays reproducible)."""

from __future__ import annotations

import datetime as dt

import pyoxigraph as ox
import pytest

from starlayer.graph import StarGraph
from starlayer.shacl import StarShacl, validate, validate_each
from starlayer.shacl.engine import report as report_module

P = "@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . "
SHAPES = P + "ex:S a sh:NodeShape ; sh:targetClass ex:C ; sh:property [ sh:path ex:p ; sh:minCount 1 ] ."
SH = "http://www.w3.org/ns/shacl#"
PROV = "http://www.w3.org/ns/prov#"
RDF_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
OPTION = "urn:starlayer:shacl-engine:option:"
DATA_IRI, SHAPES_IRI = "http://e/data", "http://e/shapes"


def g(text):
    return StarGraph().parse(data=text, format="turtle")


def run(**kw):
    """The results graph (report plus activity) of a validation with provenance."""
    return validate(data_graph=g(P + "ex:a a ex:C ."), shacl_graph=g(SHAPES), provenance=True, **kw).provenance.graph


def plain(**kw):
    return validate(data_graph=g(P + "ex:a a ex:C ."), shacl_graph=g(SHAPES), **kw).report_graph


def activity(graph):
    (found,) = [s for s, _p, _o in graph.triples((None, RDF_TYPE, ox.NamedNode(SH + "ShaclActivity")))]
    return found


@pytest.fixture
def clock(monkeypatch):
    moments = iter([dt.datetime(2026, 12, 30, 9, 15, 2, 900000, tzinfo=dt.timezone.utc), dt.datetime(2026, 12, 30, 9, 15, 4, tzinfo=dt.timezone.utc)])
    monkeypatch.setattr(report_module, "_now", lambda: next(moments))


def test_the_options_are_properties_of_the_activity_and_there_is_no_configuration_node():
    r = run(data_graph_iri=DATA_IRI, shapes_graph_iri=SHAPES_IRI)
    a = activity(r)
    names = {p.value[len(OPTION):] for p, _o in r.predicate_objects(a) if p.value.startswith(OPTION)}
    assert {"abortOnFirst", "metaShacl", "followImports"} <= names
    assert not list(r.triples((None, ox.NamedNode(SH + "usedConfiguration"), None)))
    assert not list(r.triples((None, RDF_TYPE, ox.NamedNode(SH + "ProcessorConfiguration"))))
    assert not [t for t in r.triples((None, None, None)) if t[0] != a and isinstance(t[0], ox.BlankNode) and any(p.value.startswith(OPTION) for p, _ in r.predicate_objects(t[0]))]


def test_the_used_graphs_are_typed():
    r = run(data_graph_iri=DATA_IRI, shapes_graph_iri=SHAPES_IRI)
    assert (ox.NamedNode(DATA_IRI), RDF_TYPE, ox.NamedNode(SH + "DataGraph")) in r
    assert (ox.NamedNode(SHAPES_IRI), RDF_TYPE, ox.NamedNode(SH + "ShapesGraph")) in r
    assert (ox.NamedNode(DATA_IRI), ox.NamedNode(SH + "conformsToShapesGraph"), ox.NamedNode(SHAPES_IRI)) not in r  # the data does not conform
    ok = validate(data_graph=g(P + "ex:a a ex:C ; ex:p 1 ."), shacl_graph=g(SHAPES), data_graph_iri=DATA_IRI, shapes_graph_iri=SHAPES_IRI, provenance=True).provenance.graph
    assert (ox.NamedNode(DATA_IRI), ox.NamedNode(SH + "conformsToShapesGraph"), ox.NamedNode(SHAPES_IRI)) in ok  # derive_conforms_to still works


def test_a_shapes_graph_resource_that_is_a_module_is_typed_once():
    shapes = g(SHAPES + " <http://e/M> a sh:ShapesGraph . ex:S <http://www.w3.org/2000/01/rdf-schema#isDefinedBy> <http://e/M> .")
    r = validate(data_graph=g(P + "ex:a a ex:C ."), shacl_graph=shapes, shapes_graph_resource="http://e/M", provenance=True).provenance.graph
    assert len(list(r.triples((ox.NamedNode("http://e/M"), RDF_TYPE, ox.NamedNode(SH + "ShapesGraph"))))) == 1


def test_a_report_graph_has_no_activity_whatever_is_named_and_is_reproducible():
    from starlayer.graph import isomorphic

    first, second = plain(data_graph_iri=DATA_IRI, shapes_graph_iri=SHAPES_IRI), plain(data_graph_iri=DATA_IRI, shapes_graph_iri=SHAPES_IRI)
    assert not list(first.triples((None, RDF_TYPE, ox.NamedNode(SH + "ShaclActivity")))) and isomorphic(first, second)


def test_an_activity_carries_the_start_and_end_times_in_utc_to_the_second(clock):
    r = run(data_graph_iri=DATA_IRI)
    a = activity(r)
    (start,) = r.objects(a, ox.NamedNode(PROV + "startedAtTime"))
    (end,) = r.objects(a, ox.NamedNode(PROV + "endedAtTime"))
    xsd = ox.NamedNode("http://www.w3.org/2001/XMLSchema#dateTime")
    assert start == ox.Literal("2026-12-30T09:15:02Z", datatype=xsd) and end == ox.Literal("2026-12-30T09:15:04Z", datatype=xsd)
    assert start.value <= end.value


def test_the_configuration_record_does_not_list_timing(clock):
    r = run()
    a = activity(r)
    assert list(r.objects(a, ox.NamedNode(PROV + "startedAtTime"))) and not [p for p, _o in r.predicate_objects(a) if "iming" in p.value]


def test_two_runs_with_an_activity_differ_only_in_the_two_time_triples(monkeypatch):
    from starlayer.graph import isomorphic

    ticks = iter(dt.datetime(2026, 12, 30, 9, 0, s, tzinfo=dt.timezone.utc) for s in range(20))
    monkeypatch.setattr(report_module, "_now", lambda: next(ticks))
    first, second = run(data_graph_iri=DATA_IRI, shapes_graph_iri=SHAPES_IRI), run(data_graph_iri=DATA_IRI, shapes_graph_iri=SHAPES_IRI)

    def without_times(graph):
        out = StarGraph()
        for t in graph.triples((None, None, None)):
            if not t[1].value.startswith(PROV) or t[1].value.rsplit("#", 1)[-1] not in ("startedAtTime", "endedAtTime"):
                out.add(t)
        return out

    assert not isomorphic(first, second) and isomorphic(without_times(first), without_times(second))


def test_validate_each_gives_every_report_its_own_times(monkeypatch):
    ticks = iter(dt.datetime(2026, 12, 30, 9, 0, s, tzinfo=dt.timezone.utc) for s in range(40))
    monkeypatch.setattr(report_module, "_now", lambda: next(ticks))
    from starlayer.graph import StarDataset

    d = StarDataset()
    d.graph(ox.NamedNode("http://e/g1")).parse(data=P + "ex:a a ex:C .", format="turtle")
    d.graph(ox.NamedNode("http://e/g2")).parse(data=P + "ex:b a ex:C ; ex:p 1 .", format="turtle")
    reports = validate_each(dataset=d, shacl_graph=g(SHAPES), provenance=True)
    starts = [next(iter(r.provenance.graph.objects(activity(r.provenance.graph), ox.NamedNode(PROV + "startedAtTime")))).value for r in reports.values()]
    assert len(starts) == 2 and starts[0] != starts[1]
