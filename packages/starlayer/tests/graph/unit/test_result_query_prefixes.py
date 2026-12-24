"""A query result abbreviates IRIs with the graph's prefixes, then ``DEFAULT_PREFIX_SET``, then the prefixes the query ran with as a fallback; a CONSTRUCT
result's graph carries the graph's prefixes and the query's for the names the graph does not bind. The SPARQL result formats and ``to_dict`` write whole IRIs."""

from __future__ import annotations

import json

import pytest
from starlayer.graph import DEFAULT_PREFIX_SET, StarGraph
from starlayer.graph.qnames import JsonTerms, writing_prefixes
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


class TestTheQueryLayer:
    def test_a_prefix_line_of_the_text_abbreviates(self):
        assert column(people().query(f"PREFIX p: <{PEOPLE}> {SELECT}")) == ["p:bob"]

    def test_the_text_without_a_prefix_is_unchanged(self):
        assert column(people().query(SELECT)) == [f"<{PEOPLE}bob>"]

    def test_initns_abbreviates(self):
        assert column(people().query(StarQuery(SELECT, prefixes={"p": PEOPLE}))) == ["p:bob"]

    def test_the_text_and_initns_are_both_in_the_layer(self):
        result = people().query(StarQuery(f"PREFIX p: <{PEOPLE}> SELECT ?s ?o WHERE {{ ?s ?p ?o }}", prefixes={"q": OTHER}))
        assert result.to_table().splitlines()[2] == "p:bob  q:al"

    def test_csv_and_json_use_it_and_a_row_too(self):
        result = people().query(f"PREFIX p: <{PEOPLE}> {SELECT}")
        assert result.to_csv().splitlines()[1:] == ["p:bob"]
        assert json.loads(result.to_json())["rows"] == [{"s": "p:bob"}]
        assert json.loads(result.rows[0].to_json()) == {"s": "p:bob"}

    def test_ask_and_construct_triples_in_a_table(self):
        g = people()
        table = g.query(f"PREFIX p: <{PEOPLE}> CONSTRUCT {{ ?s ?p ?o }} WHERE {{ ?s ?p ?o }}").to_table()
        assert "p:bob" in table and "p:knows" in table

    def test_prefix_map_lists_the_query_prefixes_used(self):
        result = people().query(f"PREFIX p: <{PEOPLE}> PREFIX unused: <http://unused.example/> {SELECT}")
        assert json.loads(result.to_json(prefix_map=True))["prefixes"] == {"p": PEOPLE}

    def test_full_iris_use_no_prefix_and_to_dict_is_whole(self):
        result = people().query(f"PREFIX p: <{PEOPLE}> {SELECT}")
        assert column_full(result) == [f"{PEOPLE}bob"]
        assert json.loads(result.to_json(iris="full"))["rows"] == [{"s": f"{PEOPLE}bob"}]
        assert result.to_dict()["rows"] == [{"s": f"{PEOPLE}bob"}]

    def test_serialize_writes_whole_iris(self):
        result = people().query(f"PREFIX p: <{PEOPLE}> {SELECT}")
        for fmt in ("json", "xml", "csv", "tsv"):
            text = result.serialize(format=fmt)
            if isinstance(text, bytes):
                text = text.decode()
            assert f"{PEOPLE}bob" in text and "p:bob" not in text


def column_full(result) -> list[str]:
    return result.to_table(iris="full").splitlines()[2:]


class TestOrderAndConflicts:
    def test_a_graph_name_beats_a_query_name_of_the_same_name(self):
        DEFAULT_PREFIX_SET["p"] = "http://default.example/"
        g = people({"p": OTHER})
        result = g.query(f"PREFIX p: <{PEOPLE}> SELECT ?s ?o WHERE {{ ?s ?p ?o }}")
        # p means OTHER for this result: the query's p (the people namespace) is not used, so bob is written whole
        assert result.to_table().splitlines()[2] == f"<{PEOPLE}bob>  p:al"

    def test_a_default_name_beats_a_query_name_of_the_same_name(self):
        DEFAULT_PREFIX_SET["p"] = OTHER
        result = people().query(f"PREFIX p: <{PEOPLE}> SELECT ?s ?o WHERE {{ ?s ?p ?o }}")
        assert result.to_table().splitlines()[2] == f"<{PEOPLE}bob>  p:al"

    def test_the_graphs_name_beats_the_defaults(self):
        DEFAULT_PREFIX_SET["g"] = "http://default.example/"
        g = people({"g": PEOPLE})
        assert column(g.query(SELECT)) == ["g:bob"]
        DEFAULT_PREFIX_SET["g"] = PEOPLE
        g2 = people({"h": PEOPLE})
        assert column(g2.query(SELECT)) == ["h:bob"]

    def test_the_graphs_name_beats_the_query_name_for_one_namespace(self):
        g = people({"g": PEOPLE})
        assert column(g.query(f"PREFIX p: <{PEOPLE}> {SELECT}")) == ["g:bob"]

    def test_a_default_name_beats_the_query_name_for_one_namespace(self):
        DEFAULT_PREFIX_SET["d"] = PEOPLE
        assert column(people().query(f"PREFIX p: <{PEOPLE}> {SELECT}")) == ["d:bob"]
        assert column(people().query(SELECT)) == ["d:bob"]

    def test_the_query_serves_an_iri_the_graph_and_the_defaults_cannot_abbreviate(self):
        DEFAULT_PREFIX_SET["d"] = "http://default.example/"
        g = people({"g": PEOPLE})
        result = g.query(f"PREFIX q: <{OTHER}> SELECT ?s ?o WHERE {{ ?s ?p ?o }}")
        assert result.to_table().splitlines()[2] == "g:bob  q:al"

    def test_a_longer_namespace_in_a_later_layer_does_not_beat_an_earlier_name(self):
        g = people({"long": PEOPLE + "b"})
        assert column(g.query(f"PREFIX p: <{PEOPLE}> {SELECT}")) == ["long:ob"]

    def test_text_prefix_beats_initns_for_one_name(self):
        result = people().query(StarQuery(f"PREFIX p: <{PEOPLE}> {SELECT}", prefixes={"p": OTHER}))
        assert column(result) == ["p:bob"]

    def test_no_query_prefixes_and_no_defaults_is_the_graphs_alone(self):
        assert column(people({"g": PEOPLE}).query(SELECT)) == ["g:bob"]

    def test_found_prefixes_are_not_a_separate_layer(self):
        # an undeclared prefix found in the graph is the graph's, so a graph name that is not the query's stays at the graph's layer
        g = people({"g": PEOPLE})
        result = g.query("SELECT ?s WHERE { ?s g:knows ?o }")
        assert column(result) == ["g:bob"]


class TestTheWriterHelper:
    def test_the_layers_in_order(self):
        DEFAULT_PREFIX_SET["d"] = "http://default.example/"
        DEFAULT_PREFIX_SET["a"] = "http://clash.example/"
        DEFAULT_PREFIX_SET["l"] = "http://clash2.example/"
        merged = writing_prefixes({"a": "http://own.example/", "o": "http://o.example/"}, {"a": "http://tail.example/", "l": "http://l.example/", "t": "http://t.example/"})
        assert dict(merged) == {"a": "http://own.example/", "o": "http://o.example/", "d": "http://default.example/", "l": "http://clash2.example/", "t": "http://t.example/"}
        assert merged.tail == {"t"} and merged.defaults == {"d", "l"} and merged.own == {"a", "o"}

    def test_no_tail_is_the_old_behaviour(self):
        own = {"x": "http://x.example/"}
        assert writing_prefixes(own) is own
        assert writing_prefixes(own, None) is own
        assert writing_prefixes(own, {}) is own

    def test_json_terms_takes_the_tail_last(self):
        terms = JsonTerms({"g": PEOPLE}, tail={"p": PEOPLE, "q": OTHER})
        from pyoxigraph import NamedNode

        assert terms(NamedNode(PEOPLE + "bob")) == "g:bob"
        assert terms(NamedNode(OTHER + "al")) == "q:al"
        assert terms.mapping() == {"g": PEOPLE, "q": OTHER}

    def test_tail_needs_the_defaults(self):
        with pytest.raises(ValueError):
            JsonTerms({}, defaults=False, tail={"p": PEOPLE})


class TestTheSnapshot:
    def test_the_result_keeps_the_prefixes_it_ran_with(self):
        initns = {"p": PEOPLE}
        result = people().query(StarQuery(SELECT, prefixes=initns))
        initns["p"] = OTHER
        initns["q"] = PEOPLE
        assert column(result) == ["p:bob"]


class TestConstructGraph:
    CONSTRUCT = "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }"

    def test_the_graph_serializes_with_the_query_prefix(self):
        result = people().query(f"PREFIX p: <{PEOPLE}> {self.CONSTRUCT}")
        assert result.graph.prefixes["p"] == PEOPLE
        assert "p:bob p:knows" in result.graph.serialize()
        assert "@prefix p: <http://example.org/people/>" in result.graph.serialize()

    def test_only_the_used_prefixes_are_declared(self):
        text = people().query(f"PREFIX p: <{PEOPLE}> PREFIX u: <http://unused.example/> {self.CONSTRUCT}").graph.serialize()
        assert "@prefix u:" not in text

    def test_initns_is_carried_and_the_graphs_name_wins_a_conflict(self):
        g = people({"p": OTHER, "keep": "http://keep.example/"})
        result = g.query(StarQuery(self.CONSTRUCT, prefixes={"p": PEOPLE, "q": "http://q.example/"}))
        assert result.graph.prefixes == {"p": OTHER, "keep": "http://keep.example/", "q": "http://q.example/"}
        assert "p:al" in result.graph.serialize()
        assert g.prefixes == {"p": OTHER, "keep": "http://keep.example/"}

    def test_without_query_prefixes_it_is_the_graphs(self):
        assert people({"g": PEOPLE}).query(self.CONSTRUCT).graph.prefixes == {"g": PEOPLE}

    def test_describe_too(self):
        result = people().query(f"PREFIX p: <{PEOPLE}> DESCRIBE p:bob")
        assert "p:bob p:knows" in result.graph.serialize()

    def test_the_prefix_set_of_the_result_graph_is_its_own(self):
        g = people({"g": PEOPLE})
        result = g.query(f"PREFIX p: <{OTHER}> {self.CONSTRUCT}")
        assert "p" not in g.prefixes
        assert result.graph.prefixes == {"p": OTHER, "g": PEOPLE}
        assert "@prefix g: <http://example.org/people/>" in result.graph.serialize()


class TestUnchanged:
    def test_the_defaults_alone_still_abbreviate(self):
        DEFAULT_PREFIX_SET["d"] = PEOPLE
        assert column(people().query(SELECT)) == ["d:bob"]

    def test_empty_everything_is_whole_iris(self):
        assert column(people().query(SELECT)) == [f"<{PEOPLE}bob>"]
        assert json.loads(people().query(SELECT).to_json(prefix_map=True))["prefixes"] == {}
