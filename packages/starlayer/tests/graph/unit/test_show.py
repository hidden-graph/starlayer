"""``to_dict()`` and ``to_json()`` of the objects that hold terms, numbers and text (appendix E): every one writes whole IRIs in ``to_dict`` and the same data abbreviated in ``to_json``."""

from __future__ import annotations

import json

import pyoxigraph as ox
import pytest
from starlayer.graph import GraphDelta, StarGraph, align_blank_nodes
from starlayer.graph.config import DEFAULT_PREFIXES, set_default_prefixes
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.shacl import build_form, candidate_values, select_widgets
from starlayer.sparql import check_query

EX = "http://example.org/"
PFX = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"


@pytest.fixture(autouse=True)
def prefixes():
    before = dict(DEFAULT_PREFIXES)
    set_default_prefixes({"ex": EX, "sh": "http://www.w3.org/ns/shacl#", "xsd": "http://www.w3.org/2001/XMLSchema#"})
    yield
    set_default_prefixes(before)


def BASELINE():
    """StarLayer's own catalog of widget scores, given explicitly so the test does not depend on the default."""
    from starlayer import starontology

    return starontology.get_ontology_graph("shacl_ui_baseline")


def g(turtle: str) -> StarGraph:
    return StarGraph().parse(data=PFX + turtle, format="turtle")


def node(name: str) -> ox.NamedNode:
    return ox.NamedNode(EX + name)


def agrees(obj) -> dict:
    """``to_dict`` is what ``to_json(typed=True, prefixes="full")`` writes."""
    assert json.loads(obj.to_json(typed=True, prefixes="full")) == obj.to_dict()
    return obj.to_dict()


def test_a_delta_is_its_added_and_removed_triples():
    delta = GraphDelta(added={(node("a"), node("p"), ox.Literal("v", language="en"))})
    assert agrees(delta) == {"added": [[EX + "a", EX + "p", {"value": "v", "language": "en"}]], "removed": []}
    assert json.loads(delta.to_json())["added"] == [["ex:a", "ex:p", "v"]]


def test_a_profile_and_a_property_use_are_counts_and_kinds():
    graph = g('ex:a a ex:C ; ex:n "x", 2 .')
    profile = graph.profile()
    whole = agrees(profile)
    assert whole["classes"] == {EX + "C": 1} and whole["properties"][EX + "n"] == 2
    use = profile.properties_of(profile.instances(node("C")))[0]
    assert agrees(use)["property"] in (EX + "n", "http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
    assert json.loads(profile.to_json())["classes"] == {"ex:C": 1}


def test_a_query_check_is_its_form_and_problems():
    found = check_query("SELECT * WHERE { ?s ?p ?o")
    whole = agrees(found)
    assert whole["form"] is None and whole["problems"][0]["severity"] == "error" and whole["problems"][0]["line"] == 1


def test_an_alignment_leaves_its_graph_out_and_lists_the_pairs():
    graph = g("_:x ex:p 1 .")
    whole = agrees(align_blank_nodes(graph, to=graph))
    assert set(whole) == {"pairs"} and whole["pairs"][0]["kind"] == "exact"


def test_candidates_and_widget_selection_and_form_parts_are_shown():
    shapes = g('ex:P a sh:NodeShape ; sh:targetClass ex:Person ; sh:property ex:PN, ex:PK . ex:PN sh:path ex:name ; sh:datatype xsd:string ; sh:minCount 1 . ex:PK sh:path ex:kind ; sh:in ("a" "b") .')
    data = g('ex:ada a ex:Person ; ex:name "Ada" .')
    assert agrees(candidate_values(shapes, node("PK"), data)) == {"kind": "list", "values": [{"value": "a"}, {"value": "b"}], "closed": True, "entry": []}
    selection = select_widgets(node_shape=node("P"), shapes_graph=shapes, scoring_graph=BASELINE(), role="editor")
    assert len(agrees(selection)) == 2
    form = build_form(node_shape=node("P"), shapes_graph=shapes, data_graph=data)
    form.load_data(node("ada"))
    field = form.fields[0]
    assert agrees(field)["property_shapes"] == [EX + "PK"] and json.loads(field.to_json())["property_shapes"] == ["ex:PK"]
    assert agrees(form.data.field("ex:name"))["values"][0]["term"] == {"value": "Ada"}


def test_a_form_its_data_and_a_search_are_whole_in_to_dict_and_abbreviated_in_to_json():
    shapes = g('ex:P a sh:NodeShape ; sh:targetClass ex:Person ; sh:property ex:PN . ex:PN sh:path ex:name ; sh:datatype xsd:string .')
    data = g('ex:ada a ex:Person ; ex:name "Ada" .')
    form = build_form(node_shape=node("P"), shapes_graph=shapes, data_graph=data)
    form.load_data(node("ada"))
    whole = agrees(form)
    assert whole["data"]["focus_node"] == EX + "ada" and whole["shape"] == EX + "P"
    shown = json.loads(form.to_json())
    assert shown["data"]["focus_node"] == "ex:ada" and shown["shape"] == "ex:P"
    assert json.loads(form.to_json(prefixes=True))["prefixes"] == {"ex": EX}
    assert agrees(form.data)["focus_node"] == EX + "ada" and json.loads(form.data.to_json())["focus_node"] == "ex:ada"
    found = form.search("ex:name", "")
    agrees(found)
    assert json.loads(found.to_json(prefixes=True)).get("prefixes", {}) in ({}, {"ex": EX})


def test_a_processor_and_an_endpoint_write_their_settings_and_never_the_credentials():
    from starlayer.graph import ENTAILMENT, Endpoint
    from starlayer.shacl import StarShaclProcessor

    endpoint = Endpoint("http://h/q", "http://h/u", auth=("user", "secret"), headers={"X-Key": "token"}, timeout=5)
    assert agrees(endpoint) == {"query_url": "http://h/q", "update_url": "http://h/u", "timeout": 5, "method": "POST", "headers": "omitted"}
    assert "secret" not in endpoint.to_json() and "token" not in endpoint.to_json() and "Authorization" not in endpoint.to_json()
    shapes = g("ex:S a sh:NodeShape ; sh:targetClass ex:C .")
    processor = StarShaclProcessor(shapes, entailment=ENTAILMENT.RDFS, allow_warnings=True, max_triples=None)
    whole = agrees(processor)
    assert whole["graphs"]["shacl_graph"] == 2 and whole["graphs"]["data_graph"] is None
    assert whole["entailment"]["entailment"] == ["http://www.w3.org/ns/entailment/RDFS"] and whole["implemented"] == "every widget"
    assert whole["allow_warnings"] is True and whole["allow_infos"] is None and whole["max_triples"] == "no cap"


def test_a_namespace_and_an_error_write_themselves_and_an_endpoint_says_its_headers_are_omitted():
    from starlayer.errors import ExecutionError, FormatError
    from starlayer.graph import Endpoint, Namespace

    assert Namespace(EX).to_dict() == {"namespace": EX} and json.loads(Namespace(EX).to_json()) == {"namespace": EX}
    assert str(Namespace(EX)) == EX and Namespace(EX).minCount == ox.NamedNode(EX + "minCount")
    error = ExecutionError("too many", kind="limit", context="rule ex:R")
    assert error.to_dict() == {"error": "ExecutionError", "message": "too many", "kind": "limit", "context": "rule ex:R"}
    try:
        StarGraph().parse(data="not turtle", format="turtle")
    except FormatError as caught:
        shown = json.loads(caught.to_json())
        assert shown["error"] == "FormatError" and shown["kind"] == "rdf" and shown["line"] == 1
    assert "headers" not in Endpoint("http://h/q").to_dict()
    assert Endpoint("http://h/q", auth=("u", "p")).to_dict()["headers"] == "omitted"


def test_blank_nodes_are_written_with_short_labels_the_same_in_every_output_of_a_graph():
    graph = g("ex:a ex:p [ ex:q 1 ] , [ ex:q 2 ] .")
    found = graph.query("SELECT ?o WHERE { ?s <http://example.org/p> ?o } ORDER BY ?o")
    shown = [row.o for row in found]
    assert found.to_table().splitlines()[2:] == ["_:b0", "_:b1"]
    assert json.loads(found.to_json())["rows"] == [{"o": "_:b0"}, {"o": "_:b1"}]
    assert found.to_dict()["rows"] == [{"o": "_:b0"}, {"o": "_:b1"}]
    assert [graph.qname_term(term) for term in shown] == ["_:b0", "_:b1"]
    assert graph.qname_term(shown[0], bnode_labels=None) == "_:" + shown[0].value


def test_a_widget_selection_and_a_trace_are_tables():
    from starlayer.shacl import explain_widgets

    shapes = g("@prefix shui: <http://www.w3.org/ns/shacl-ui/> . ex:P a sh:NodeShape ; sh:property [ sh:path ex:name ; sh:datatype xsd:string ] , [ sh:path ex:birthday ; sh:datatype xsd:date ] .")
    selection = select_widgets(node_shape=node("P"), shapes_graph=shapes, scoring_graph=BASELINE(), role="editor")
    lines = selection.to_table().splitlines()
    assert lines[0].split() == ["path", "value", "widget"] and lines[2].split()[:2] == ["ex:birthday", "(any"]
    assert "shui:DatePickerEditor" in selection.to_table() and "http://www.w3.org/ns/shacl-ui/DatePickerEditor" in selection.to_table(prefixes="full")
    trace = explain_widgets(node_shape=node("P"), path="ex:birthday", shapes_graph=shapes, scoring_graph=BASELINE(), role="editor")
    rows = [line.split() for line in trace.to_table().splitlines()]
    assert rows[0] == ["widget", "score", "outcome"] and rows[2] == ["shui:DatePickerEditor", "10", "selected"]  # (the W3C score for a date: the baseline adds none)
    with pytest.raises(ValueError, match="no place for the prefix map"):
        trace.to_table(prefixes=True)


def test_a_widget_selection_and_a_trace_write_the_cells_of_their_tables_as_csv():
    import csv
    import io

    from starlayer.shacl import explain_widgets

    shapes = g("@prefix shui: <http://www.w3.org/ns/shacl-ui/> . ex:P a sh:NodeShape ; sh:property [ sh:path ex:birthday ; sh:datatype xsd:date ] .")
    selection = select_widgets(node_shape=node("P"), shapes_graph=shapes, scoring_graph=BASELINE(), role="editor")
    rows = list(csv.reader(io.StringIO(selection.to_csv())))
    assert rows[0] == ["path", "value", "widget"] and rows[1] == ["ex:birthday", "(any value)", "shui:DatePickerEditor"]
    assert "http://www.w3.org/ns/shacl-ui/DatePickerEditor" in selection.to_csv(prefixes="full")
    trace = explain_widgets(node_shape=node("P"), path="ex:birthday", shapes_graph=shapes, scoring_graph=BASELINE(), role="editor")
    assert list(csv.reader(io.StringIO(trace.to_csv())))[:2] == [["widget", "score", "outcome"], ["shui:DatePickerEditor", "10", "selected"]]
    with pytest.raises(ValueError, match="CSV has no place for the prefix map"):
        trace.to_csv(prefixes=True)


def test_a_result_writes_the_cells_of_its_table_as_csv():
    graph = StarGraph(prefixes={"ex": "http://example.org/"})
    graph.parse(data='@prefix ex: <http://example.org/> . ex:a ex:name "a, \\"b\\"" ; ex:n 1 .', format="turtle")
    found = graph.query("SELECT ?s ?n WHERE { ?s ex:name ?n }")
    assert found.to_csv() == 's,n\nex:a,"a, ""b"""\n'
    assert found.to_csv(prefixes="full") == 's,n\nhttp://example.org/a,"a, ""b"""\n'
    assert graph.query("ASK { ?s ex:n 1 }").to_csv() == "boolean\ntrue\n"
    assert graph.query("CONSTRUCT { ?s ex:q ?o } WHERE { ?s ex:n ?o }").to_csv() == "subject,predicate,object\nex:a,ex:q,1\n"
    with pytest.raises(ValueError, match="CSV has no place for the prefix map"):
        found.to_csv(prefixes=True)


def test_a_processor_shows_every_option_and_names_a_loader_by_its_qualname():
    from starlayer.shacl import StarShaclProcessor
    from starlayer.shacl.validator import SLOPT_NAMES

    def loader(iri):
        return None

    whole = agrees(StarShaclProcessor())
    assert set(SLOPT_NAMES) <= set(whole) and whole["entailment"]["imports_loader"] is None and whole["implemented"] == "every widget"
    assert whole["entailment"]["entailment"] == [] and all(whole[name] is None for name in ("meta_shacl", "meta_shapes_extra"))
    assert not {"engine", "timeout", "cache", "imports_loader", "ont_graph", "ignore_imports"} & set(whole)  # the object's settings are nested under entailment
    assert whole["graphs"] == {"shacl_graph": None, "data_graph": None, "scoring_graph": None}
    loaded = agrees(StarShaclProcessor(entailment=StarEntailment(imports_loader=loader, timeout=3), implemented=None))
    assert loaded["entailment"]["imports_loader"].endswith("<locals>.loader") and loaded["entailment"]["timeout"] == 3 and loaded["implemented"] is None
