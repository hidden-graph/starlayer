"""The result of ``StarQuery.query()`` is written with the graph's prefixes, then ``DEFAULT_PREFIX_SET``, then the query's (its text's ``PREFIX`` lines, then the ``prefixes`` set or the call's
override) as a fallback; what the object found in the graph or the defaults when it was made is not a layer of its own."""

from __future__ import annotations

import json

import pytest
from starlayer.graph import DEFAULT_PREFIX_SET, StarGraph, StarPrefixSet
from starlayer.sparql import StarQuery

PEOPLE = "http://example.org/people/"
OTHER = "http://other.example/"
SELECT = "SELECT ?s WHERE { ?s ?p ?o }"


@pytest.fixture(autouse=True)
def empty_defaults():
    saved = dict(DEFAULT_PREFIX_SET)
    DEFAULT_PREFIX_SET.clear()
    try:
        yield
    finally:
        DEFAULT_PREFIX_SET.clear()
        DEFAULT_PREFIX_SET.update(saved)


def people(prefixes=None) -> StarGraph:
    g = StarGraph(prefixes=prefixes if prefixes is not None else {})
    g.parse(data=f"<{PEOPLE}bob> <{PEOPLE}knows> <{OTHER}al> .", format="turtle")
    return g


def column(result) -> list[str]:
    return result.to_table().splitlines()[2:]


def test_a_prefix_line_of_the_text():
    assert column(StarQuery(f"PREFIX p: <{PEOPLE}> {SELECT}").query(people())) == ["p:bob"]


def test_no_prefixes_is_unchanged():
    assert column(StarQuery(SELECT).query(people())) == [f"<{PEOPLE}bob>"]
    assert column(StarQuery(SELECT).query(people({"g": PEOPLE}))) == ["g:bob"]


def test_a_prefixes_dict():
    assert column(StarQuery(SELECT, prefixes={"p": PEOPLE}).query(people())) == ["p:bob"]


def test_a_shared_prefix_set_is_read_when_the_query_runs_and_a_result_keeps_its_snapshot():
    shared = StarPrefixSet({"p": PEOPLE})
    query = StarQuery(SELECT, prefixes=shared)
    first = query.query(people())
    shared["p"] = OTHER
    shared["q"] = PEOPLE
    assert column(first) == ["p:bob"]
    assert column(query.query(people())) == ["q:bob"]


def test_changing_an_internal_set_later_does_not_change_an_existing_result():
    query = StarQuery(SELECT, prefixes={"p": PEOPLE})
    result = query.query(people())
    query.prefixes["p"] = OTHER
    query.prefixes["z"] = PEOPLE
    assert column(result) == ["p:bob"]
    assert json.loads(result.to_json(prefix_map=True))["prefixes"] == {"p": PEOPLE}


def test_a_per_call_override_replaces_the_set_for_the_call():
    query = StarQuery(SELECT, prefixes={"p": PEOPLE})
    assert column(query.query(people(), prefixes={"z": PEOPLE})) == ["z:bob"]
    assert column(query.query(people())) == ["p:bob"]


def test_the_texts_prefix_line_comes_before_the_set():
    query = StarQuery(f"PREFIX p: <{PEOPLE}> {SELECT}", prefixes=StarPrefixSet({"p": OTHER, "s": PEOPLE}))
    assert column(query.query(people())) == ["p:bob"]


def test_the_graphs_and_the_defaults_come_before_the_query():
    DEFAULT_PREFIX_SET["p"] = "http://default.example/"
    DEFAULT_PREFIX_SET["d"] = PEOPLE
    query = StarQuery(SELECT, prefixes={"p": PEOPLE})
    assert column(query.query(people({"g": PEOPLE}))) == ["g:bob"]
    assert column(query.query(people())) == ["d:bob"]
    assert column(StarQuery(SELECT).query(people({"g": PEOPLE}))) == ["g:bob"]


def test_a_graph_or_default_name_beats_a_query_name_of_the_same_name():
    query = StarQuery(SELECT, prefixes={"p": PEOPLE})
    assert column(query.query(people({"p": OTHER}))) == [f"<{PEOPLE}bob>"]
    DEFAULT_PREFIX_SET["p"] = OTHER
    assert column(query.query(people())) == [f"<{PEOPLE}bob>"]


def test_found_prefixes_are_not_the_query_layer():
    # the text uses ``g:`` without declaring it: it is looked up in the creation graph, and written as that graph's prefix, so a second graph's own
    # name for the namespace is not displaced by it when the query runs on the second graph
    first = people({"g": PEOPLE})
    query = StarQuery("SELECT ?s WHERE { ?s g:knows ?o }", data_graph=first)
    assert query.found_prefixes == {"g": PEOPLE}
    assert column(query.query(people({"h": PEOPLE, "g": OTHER}))) == ["h:bob"]


def test_prefix_map_names_the_query_prefixes_used():
    result = StarQuery(f"PREFIX p: <{PEOPLE}> PREFIX u: <http://unused.example/> {SELECT}").query(people())
    assert json.loads(result.to_json(prefix_map=True))["prefixes"] == {"p": PEOPLE}


def test_iris_full_and_the_result_formats_are_whole():
    result = StarQuery(SELECT, prefixes={"p": PEOPLE}).query(people())
    assert column_full(result) == [f"{PEOPLE}bob"]
    for fmt in ("json", "xml", "csv", "tsv"):
        written = result.serialize(format=fmt)
        written = written.decode() if isinstance(written, bytes) else written
        assert f"{PEOPLE}bob" in written and "p:bob" not in written
    assert result.to_dict()["rows"] == [{"s": f"{PEOPLE}bob"}]


def column_full(result) -> list[str]:
    return result.to_table(iris="full").splitlines()[2:]


def test_a_construct_graph_carries_the_query_prefixes():
    query = StarQuery("CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }", prefixes={"p": PEOPLE})
    graph = query.query(people({"g": OTHER})).graph
    assert graph.prefixes == {"p": PEOPLE, "g": OTHER}
    assert "p:bob p:knows" in graph.serialize()


def test_a_construct_graph_keeps_the_graphs_name_over_the_query_name():
    query = StarQuery("CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }", prefixes={"p": PEOPLE, "q": OTHER})
    graph = query.query(people({"p": OTHER})).graph
    assert graph.prefixes == {"p": OTHER, "q": OTHER}
    assert "p:al" in graph.serialize()


def test_a_regime_run_on_the_copy_is_written_the_same():
    from starlayer.graph import ENTAILMENT

    query = StarQuery(SELECT, prefixes={"p": PEOPLE}, entailment=ENTAILMENT.RDFS)
    assert "p:bob" in column(query.query(people()))
