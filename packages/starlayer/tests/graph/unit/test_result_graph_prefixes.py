"""A CONSTRUCT or DESCRIBE result's graph carries the prefixes the query ran with, so Turtle abbreviates without being told."""

from __future__ import annotations

from starlayer.graph import StarLayerGraph

EX = "http://example.org/"


def graph() -> StarLayerGraph:
    g = StarLayerGraph(prefixes={"ex": EX})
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
    assert g.query("CONSTRUCT { ?s ex:q ?o } WHERE { ?s ex:p ?o }", initNs={"z": "http://z.example/"}).graph.prefixes == {"ex": EX, "z": "http://z.example/"}
    result = g.query("PREFIX q: <http://q.example/> CONSTRUCT { ?s q:q ?o } WHERE { ?s ex:p ?o }")
    assert result.graph.prefixes == {"ex": EX, "q": "http://q.example/"}


def test_the_result_graph_is_a_new_graph_and_does_not_change_the_queried_one():
    g = graph()
    result = g.query("PREFIX q: <http://q.example/> CONSTRUCT { ?s q:q ?o } WHERE { ?s ex:p ?o }")
    assert result.graph is result.graph
    assert result.graph is not g
    assert g.prefixes == {"ex": EX}
    assert len(g) == 1
