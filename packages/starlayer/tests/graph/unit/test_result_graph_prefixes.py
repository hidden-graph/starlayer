"""A CONSTRUCT or DESCRIBE result's graph carries the prefixes the query ran with, so Turtle abbreviates without being told."""

from __future__ import annotations

from starlayer.graph import StarGraph
from starlayer.sparql import StarQuery

EX = "http://example.org/"


def graph() -> StarGraph:
    g = StarGraph(prefixes={"ex": EX})
    g.parse(data='@prefix ex: <http://example.org/> . ex:a ex:p "x" .', format="turtle")
    return g


def test_construct_graph_has_the_prefixes_of_the_queried_graph():
    result = graph().query("CONSTRUCT { ?s ex:q ?o } WHERE { ?s ex:p ?o }")
    assert result.graph.prefixes == {"ex": EX}
    assert "ex:a ex:q" in result.graph.serialize(format="turtle")


def test_describe_result_serializes_with_the_prefixes_of_the_queried_graph():
    assert "ex:a ex:p" in graph().query("DESCRIBE ex:a").serialize(format="turtle")


def test_initns_and_prefix_lines_of_the_query_are_carried_too():
    g = graph()
    assert g.query(StarQuery("CONSTRUCT { ?s ex:q ?o } WHERE { ?s ex:p ?o }", prefixes={"z": "http://z.example/", **dict(g.prefixes)})).graph.prefixes == {"ex": EX, "z": "http://z.example/"}
    result = g.query("PREFIX q: <http://q.example/> CONSTRUCT { ?s q:q ?o } WHERE { ?s ex:p ?o }")
    assert result.graph.prefixes == {"ex": EX, "q": "http://q.example/"}


def test_the_result_graph_is_a_new_graph_and_does_not_change_the_queried_one():
    g = graph()
    result = g.query("PREFIX q: <http://q.example/> CONSTRUCT { ?s q:q ?o } WHERE { ?s ex:p ?o }")
    assert result.graph is result.graph
    assert result.graph is not g
    assert len(g) == 1  # the triples are untouched
    assert g.prefixes == {"ex": EX, "q": "http://q.example/"}  # text is StarQuery(text): the prefix the text declared and used is added to the graph's own set (the exchange rule)


def test_a_table_and_a_csv_write_a_language_tag_unless_skipped():
    g = StarGraph(prefixes={"ex": "http://example.org/"})
    g.parse(data='@prefix ex: <http://example.org/> . ex:a ex:v "hi"@en, "hej"@sv, "1", "مرحبا"@ar--rtl .', format="turtle")
    result = g.query("SELECT ?v WHERE { ex:a ex:v ?v } ORDER BY STR(?v)")
    assert result.to_table().splitlines()[2:] == ["1", '"hej"@sv', '"hi"@en', '"مرحبا"@ar--rtl']
    assert result.to_csv().splitlines()[1:] == ["1", '"""hej""@sv"', '"""hi""@en"', '"""مرحبا""@ar--rtl"']
    assert result.to_table(skip_language=True).splitlines()[2:] == ["1", "hej", "hi", "مرحبا"]
    assert result.to_csv(skip_language=True).splitlines()[1:] == ["1", "hej", "hi", "مرحبا"]
