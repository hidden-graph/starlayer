"""``report.results`` is a ``ValidationResults``: a tuple that writes itself as a table, CSV or JSON; the report itself has no ``to_table`` or ``to_csv``."""

from __future__ import annotations

import json
import pickle

import pyoxigraph as ox
import pytest

from starlayer.graph import StarGraph
from starlayer.shacl import StarShacl, ValidationResults

P = "@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . "
SHAPES = P + 'ex:S a sh:NodeShape ; sh:targetClass ex:C ; sh:property [ sh:path ex:p ; sh:minCount 1 ; sh:message "p is needed" ] .'
A, B = ox.NamedNode("http://e/a"), ox.NamedNode("http://e/b")


def report(data):
    return StarShacl(StarGraph().parse(data=SHAPES, format="turtle")).validate(StarGraph().parse(data=P + data, format="turtle"))


BAD = report("ex:a a ex:C . ex:b a ex:C .")
GOOD = report("ex:a a ex:C ; ex:p 1 .")
HEADER = "severity,focus,path,value,component,message\n"


def test_results_is_a_tuple_and_the_others_return_the_type():
    r = BAD.results
    assert isinstance(r, ValidationResults) and isinstance(r, tuple) and len(r) == 2 and r[0].focus in (A, B)
    assert r == tuple(r) and isinstance(r[:1], tuple) and not isinstance(r[:1], ValidationResults)
    for found in (BAD.for_node(A), BAD.node_level(A), BAD.for_field(A, ox.NamedNode("http://e/p")), BAD.deduplicated()):
        assert isinstance(found, ValidationResults)
    from starlayer.shacl.report_results import report_results

    assert isinstance(report_results(BAD.report_graph), ValidationResults)


def test_to_table_and_to_csv_are_the_old_report_outputs():
    table = BAD.results.to_table().splitlines()
    assert table[0].split() == ["severity", "focus", "path", "value", "component", "message"] and len(table) == 4
    assert table[2].split()[:4] == ["Violation", "ex:a", "ex:p", "sh:MinCountConstraintComponent"] or "ex:a" in table[2]
    assert "p is needed" in table[2]
    assert BAD.results.to_csv().splitlines()[0] == HEADER.strip() and len(BAD.results.to_csv().splitlines()) == 3
    assert "http://e/a" in BAD.results.to_table(iris="full") and "http://e/a" in BAD.results.to_csv(iris="full")
    assert BAD.for_node(A).to_table().count("ex:a") == 1 and "ex:b" not in BAD.for_node(A).to_table()
    with pytest.raises(TypeError):
        BAD.results.to_table(prefix_map=True)


def test_a_conforming_report_gives_the_header_only():
    assert GOOD.results == () and GOOD.results.to_csv() == HEADER
    assert GOOD.results.to_table().splitlines()[0].split() == ["severity", "focus", "path", "value", "component", "message"] and len(GOOD.results.to_table().splitlines()) == 2
    assert ValidationResults().to_csv() == HEADER and GOOD.results.to_dict() == [] and json.loads(GOOD.results.to_json()) == []


def test_to_dict_and_to_json_write_a_list_as_report_results_do():
    listed = BAD.results.to_dict()
    assert isinstance(listed, list) and [d["focus"] for d in listed] == [r.focus.value for r in BAD.results]
    assert listed == BAD.to_dict()["results"] and listed[0] == BAD.results[0].to_dict()
    assert json.loads(BAD.results.to_json(typed=True, iris="full")) == listed
    short = json.loads(BAD.results.to_json())
    assert short[0]["focus"] in ("ex:a", "ex:b", "<http://e/a>", "<http://e/b>")
    with_map = json.loads(BAD.results.to_json(prefix_map=True))
    assert set(with_map) == {"prefixes", "results"} and len(with_map["results"]) == 2


def test_the_annotations_column_and_annotations_false():
    shapes = P + """ex:Pf sh:declare [ sh:prefix "ex" ; sh:namespace "http://e/" ] .
    ex:S a sh:NodeShape ; sh:targetNode ex:bob ; sh:sparql [ sh:prefixes ex:Pf ;
      sh:select "SELECT $this ?a WHERE { $this ex:score ?a FILTER(?a < 50) }" ;
      sh:resultAnnotation [ sh:annotationProperty ex:reviewedBy ; sh:annotationValue "ops" ] ] ."""
    r = StarShacl(StarGraph().parse(data=shapes, format="turtle")).validate(StarGraph().parse(data=P + "ex:bob ex:score 20 .", format="turtle"))
    assert "ex:reviewedBy" in r.results.to_table().splitlines()[0] and "ex:reviewedBy" not in r.results.to_table(annotations=False).splitlines()[0]
    assert "ex:reviewedBy" in r.results.to_csv().splitlines()[0] and "ex:reviewedBy" not in r.results.to_csv(annotations=False)


def test_the_report_has_no_to_table_or_to_csv_and_keeps_its_own_to_dict_and_to_json():
    for name in ("to_table", "to_csv"):
        assert not hasattr(BAD, name)
        with pytest.raises(AttributeError):
            getattr(BAD, name)
    assert BAD.to_dict()["conforms"] is False and json.loads(BAD.to_json())["conforms"] is False


def test_the_collection_pickles_and_compares_as_a_tuple():
    again = pickle.loads(pickle.dumps(ValidationResults(BAD.results)))
    assert isinstance(again, ValidationResults) and again == BAD.results
    assert ValidationResults([1, 2]) == (1, 2) and hash(ValidationResults((1,))) == hash((1,))


def test_a_value_check_holds_its_results_as_the_type():
    from starlayer.shacl import validate_value

    shapes = StarGraph().parse(data=P + "ex:S a sh:NodeShape ; sh:targetClass ex:C ; sh:property ex:PS . ex:PS sh:path ex:p ; sh:datatype <http://www.w3.org/2001/XMLSchema#integer> .", format="turtle")
    got = validate_value(ox.NamedNode("http://e/PS"), A, ox.Literal("x"), shacl_graph=shapes, data_graph=StarGraph().parse(data=P + "ex:a a ex:C .", format="turtle"))
    assert isinstance(got.results, ValidationResults) and not hasattr(got, "to_table") and got.results.to_table().count("\n") >= 2
