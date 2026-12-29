"""A validation report and a report difference write the cells of their tables as CSV."""

from __future__ import annotations

import csv
import io

from starlayer.graph import StarGraph
from starlayer.shacl import diff_reports, validate

SHAPES = """
    @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
    ex:S a sh:NodeShape ; sh:targetNode ex:a ;
      sh:sparql [ sh:message "too short, sorry" ;
        sh:select "PREFIX ex: <http://example.org/> SELECT $this ?value WHERE { $this ex:name ?value . FILTER (STRLEN(?value) < 9) }" ;
        sh:resultAnnotation [ sh:annotationProperty ex:reviewedBy ; sh:annotationValue "ops" ] ] .
"""


def graph(text: str) -> StarGraph:
    g = StarGraph()
    g.parse(data="@prefix ex: <http://example.org/> . " + text, format="turtle")
    return g


def rows(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text)))


def test_a_report_is_a_csv_with_the_columns_of_its_table():
    report = validate(data_graph=graph('ex:a ex:name "ann" .'), shacl_graph=graph(SHAPES))
    found = rows(report.results.to_csv())
    assert found[0][:6] == ["severity", "focus", "path", "value", "component", "message"]
    assert found[1][:3] == ["Violation", "ex:a", ""] and found[1][3] == "ann" and found[1][5] == "too short, sorry"
    assert "ex:reviewedBy" in found[0] and "ops" in found[1]
    assert rows(report.results.to_csv(annotations=False))[0] == found[0][:6]
    assert "http://example.org/a" in report.results.to_csv(iris="full")


def test_a_report_that_conforms_has_only_the_header():
    report = validate(data_graph=graph('ex:a ex:name "long enough name" .'), shacl_graph=graph(SHAPES))
    assert report.results.to_csv().splitlines() == ["severity,focus,path,value,component,message"]


def test_a_difference_is_a_csv_with_a_change_column_first():
    old = validate(data_graph=graph('ex:a ex:name "ann" .'), shacl_graph=graph(SHAPES))
    new = validate(data_graph=graph('ex:a ex:name "long enough name" .'), shacl_graph=graph(SHAPES))
    found = rows(diff_reports(old, new).to_csv())
    assert found[0][0] == "change" and found[0][1:7] == ["severity", "focus", "path", "value", "component", "message"]
    assert {row[0] for row in found[1:]} <= {"added", "fixed", "unchanged"} and found[1:]
