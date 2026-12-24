"""``Result.serialize``: SPARQL Results JSON, XML, CSV and TSV for SELECT and ASK, RDF syntaxes for CONSTRUCT and DESCRIBE."""

from __future__ import annotations

import io
import json

import pyoxigraph as ox
import pytest
from starlayer.graph import StarGraph
from starlayer.sparql import StarQuery

DATA = '<urn:a> <urn:p> "x"@en--rtl, "y"@fr, 5, <<( <urn:s> <urn:p> <urn:o> )>>, _:b, "q\\"u,o\\nte" .'
SELECT = "SELECT ?s ?o ?u WHERE { ?s <urn:p> ?o OPTIONAL { ?s <urn:zz> ?u } }"


@pytest.fixture
def g():
    graph = StarGraph()
    graph.parse(data=DATA, format="turtle")
    return graph


def _bindings(text):
    """Oxigraph's own JSON for the same query, with blank node ids left out (they differ between runs of a store)."""
    out = []
    for binding in json.loads(text)["results"]["bindings"]:
        out.append(json.dumps({k: {kk: vv for kk, vv in v.items() if not (kk == "value" and v["type"] == "bnode")} for k, v in binding.items()}, sort_keys=True))
    return sorted(out)


def test_json_is_what_oxigraph_writes_for_the_same_query(g):
    ours = g.query(SELECT).serialize()
    theirs = g.store.query(SELECT).serialize(format=ox.QueryResultsFormat.JSON).decode()
    assert json.loads(ours)["head"] == json.loads(theirs)["head"]
    assert _bindings(ours) == _bindings(theirs)


@pytest.mark.parametrize("format", ["csv", "tsv", "xml", "text/csv", ".tsv", "application/sparql-results+xml", ox.QueryResultsFormat.CSV])
def test_each_results_format_matches_what_oxigraph_writes(g, format):
    ours = g.query("SELECT ?o WHERE { ?s <urn:p> ?o FILTER(isLiteral(?o)) }").serialize(format=format)
    from starlayer.graph.execution.result import results_format

    theirs = g.store.query("SELECT ?o WHERE { ?s <urn:p> ?o FILTER(isLiteral(?o)) }").serialize(format=results_format(format)).decode()
    assert sorted(ours.splitlines()) == sorted(theirs.splitlines())


def test_the_rows_can_still_be_read_after_and_before_serializing(g):
    result = g.query(SELECT)
    rows_before = list(result)
    text = result.serialize()
    assert list(result) == rows_before and json.loads(text)["results"]["bindings"]
    fresh = g.query(SELECT)
    assert fresh.serialize() and len(fresh) == len(rows_before)


def test_a_directional_literal_and_a_triple_term_survive_the_json(g):
    parsed = ox.parse_query_results(g.query(SELECT).serialize(), format=ox.QueryResultsFormat.JSON)
    objects = {sol["o"] for sol in parsed}
    assert ox.Literal("x", language="en", direction=ox.BaseDirection.RTL) in objects
    assert ox.Triple(ox.NamedNode("urn:s"), ox.NamedNode("urn:p"), ox.NamedNode("urn:o")) in objects


def test_a_pre_bound_query_whose_extra_column_is_hidden_serializes_without_it(g):
    result = g.query(StarQuery("SELECT ?o WHERE { ?s <urn:p> ?o }", initBindings={"s": ox.NamedNode("urn:a"), "extra": ox.BlankNode("k")}))
    assert json.loads(result.serialize())["head"]["vars"] == ["o"]


def test_ask_in_every_results_format(g):
    assert json.loads(g.query("ASK { ?s ?p ?o }").serialize()) == {"head": {}, "boolean": True}
    assert "<boolean>false</boolean>" in g.query("ASK { <urn:none> ?p ?o }").serialize(format="xml")
    assert g.query("ASK { ?s ?p ?o }").serialize(format="tsv").strip() == "true"


def test_to_a_path_and_to_a_file_object(g, tmp_path):
    path = tmp_path / "out.csv"
    assert g.query("SELECT ?o WHERE { <urn:a> <urn:p> 5 BIND(5 AS ?o) }").serialize(path, format="csv") is None
    assert path.read_bytes() == b"o\r\n5\r\n"
    binary, text = io.BytesIO(), io.StringIO()
    g.query("ASK {}").serialize(binary)
    g.query("ASK {}").serialize(text)
    assert binary.getvalue().decode() == text.getvalue()


def test_construct_and_describe_are_written_as_rdf(g):
    built = g.query("CONSTRUCT { ?s <urn:q> 5 } WHERE { ?s <urn:p> 5 }")
    assert built.serialize(format="nt").strip() == '<urn:a> <urn:q> "5"^^<http://www.w3.org/2001/XMLSchema#integer> .'
    described = g.query("DESCRIBE <urn:a>")
    assert "urn:p" in described.serialize()


def test_an_unknown_format_and_stray_options_are_errors(g):
    with pytest.raises(ValueError, match="unknown query results format"):
        g.query("ASK {}").serialize(format="docx")
    with pytest.raises(TypeError):
        g.query("ASK {}").serialize(prefixes={})


def test_reading_rows_or_triples_of_the_wrong_query_form_is_a_value_error(g):
    """A result in a state the read cannot use (an ASK has no rows, a SELECT has no triples) is a ``ValueError``, not a ``TypeError``."""
    with pytest.raises(ValueError, match="ASK result has no rows"):
        g.query("ASK {}").rows
    with pytest.raises(ValueError, match="ASK result has no rows"):
        g.query("ASK {}").bindings
    with pytest.raises(ValueError, match="SELECT result has no triples"):
        g.query("SELECT * WHERE {}").triples


# ---- to_dict / to_json: plain Python values with the prefixes of the queried graph ----------------------------------------------


def _people():
    g = StarGraph()
    g.parse(data='@prefix ex: <http://example.org/> . ex:alice ex:knows ex:bob ; ex:name "Alice"@en .', format="turtle")
    return g


def test_a_select_result_is_its_variables_and_rows_as_text_to_dict_with_whole_iris_to_json_with_the_graphs_prefixes():

    result = _people().query("PREFIX ex: <http://example.org/> SELECT ?who ?name ?nick WHERE { ?who ex:name ?name . OPTIONAL { ?who ex:nick ?nick } }")
    assert result.to_dict() == {"variables": ["who", "name", "nick"], "rows": [{"who": "http://example.org/alice", "name": {"value": "Alice", "language": "en"}}]}
    assert json.loads(result.to_json()) == {"variables": ["who", "name", "nick"], "rows": [{"who": "ex:alice", "name": "Alice"}]}
    assert json.loads(result.to_json(typed=True, iris="full")) == result.to_dict()
    assert "\n" in result.to_json() and "\n" not in result.to_json(indent=None)


def test_a_row_is_its_bound_variables_and_an_unprefixed_iri_is_in_angle_brackets():
    g = StarGraph()
    g.parse(data="<http://nowhere.test/a> <http://nowhere.test/p> <http://nowhere.test/b> .", format="turtle")
    row = g.query("SELECT ?o WHERE { ?s ?p ?o }").rows[0]
    assert row.to_dict() == {"o": "http://nowhere.test/b"}
    assert json.loads(row.to_json()) == {"o": "<http://nowhere.test/b>"}
    assert json.loads(row.to_json(iris="full")) == row.to_dict()
    with pytest.raises(TypeError):  # a row has no place for a prefix map
        row.to_json(prefix_map=True)


def test_an_ask_result_is_a_boolean_and_a_construct_result_is_triples_as_text():
    g = _people()
    assert g.query("ASK { ?s ?p ?o }").to_dict() == {"boolean": True}
    built = g.query("PREFIX ex: <http://example.org/> CONSTRUCT { ?s ex:knows ?o } WHERE { ?s ex:knows ?o }")
    assert built.to_dict() == {"triples": [["http://example.org/alice", "http://example.org/knows", "http://example.org/bob"]]}
    assert json.loads(built.to_json()) == {"triples": [["ex:alice", "ex:knows", "ex:bob"]]}


def test_a_result_can_be_written_as_json_after_it_was_iterated():
    result = _people().query("PREFIX ex: <http://example.org/> SELECT ?o WHERE { ?s ex:knows ?o }")
    assert [row.o.value for row in result] == ["http://example.org/bob"]
    assert result.to_dict()["rows"] == [{"o": "http://example.org/bob"}]
    assert json.loads(result.to_json())["rows"] == [{"o": "ex:bob"}]


def test_prefixes_true_adds_the_prefixes_used_and_only_those():
    g = _people()
    g.bind("unused", "http://unused.test/")
    result = g.query("PREFIX ex: <http://example.org/> SELECT ?o WHERE { ?s ex:knows ?o }")
    assert json.loads(result.to_json(prefix_map=True)) == {"prefixes": {"ex": "http://example.org/"}, "variables": ["o"], "rows": [{"o": "ex:bob"}]}
    assert "prefixes" not in json.loads(result.to_json()) and "prefixes" not in result.to_dict()
    assert "prefixes" not in json.loads(result.to_json(iris="full"))
    with pytest.raises(ValueError, match="iris must be"):
        result.to_json(iris="abbreviated")


def test_typed_writes_a_literal_with_its_datatype_language_and_direction():
    g = StarGraph()
    g.parse(data='@prefix ex: <http://example.org/> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> . ex:a ex:p 5, "x", "hi"@en--ltr .', format="turtle")
    rows = json.loads(g.query("SELECT ?o WHERE { ?s ?p ?o }").to_json(typed=True))["rows"]
    assert {"o": {"value": "5", "datatype": "xsd:integer"}} in rows
    assert {"o": {"value": "5", "datatype": "http://www.w3.org/2001/XMLSchema#integer"}} in g.query("SELECT ?o WHERE { ?s ?p ?o }").to_dict()["rows"]
    assert {"o": {"value": "x"}} in rows
    assert {"o": {"value": "hi", "language": "en", "direction": "ltr"}} in rows
    assert json.loads(g.query("SELECT ?o WHERE { ?s ?p ?o }").to_json(prefix_map=True, typed=True))["prefixes"]["xsd"] == "http://www.w3.org/2001/XMLSchema#"


def test_a_select_result_is_an_aligned_table_with_blank_cells_for_unbound_variables():
    g = _people()
    table = g.query("PREFIX ex: <http://example.org/> SELECT ?who ?name ?nick WHERE { ?who ex:name ?name . OPTIONAL { ?who ex:nick ?nick } }").to_table()
    assert table.splitlines() == ["who       name        nick", "--------  ----------  ----", 'ex:alice  "Alice"@en']
    assert g.query("PREFIX ex: <http://example.org/> SELECT ?who ?name ?nick WHERE { ?who ex:name ?name . OPTIONAL { ?who ex:nick ?nick } }").to_table(skip_language=True).splitlines() == [
        "who       name   nick", "--------  -----  ----", "ex:alice  Alice"]


def test_an_ask_result_is_true_or_false_and_a_construct_result_is_a_table_of_triples():
    g = _people()
    assert g.query("ASK { ?s ?p ?o }").to_table() == "true"
    assert g.query("ASK { ?s <urn:none> ?o }").to_table() == "false"
    built = g.query("PREFIX ex: <http://example.org/> CONSTRUCT { ?s ex:knows ?o } WHERE { ?s ex:knows ?o }").to_table()
    assert built.splitlines() == ["subject   predicate  object", "--------  ---------  ------", "ex:alice  ex:knows   ex:bob"]


def test_a_line_break_in_a_literal_is_shown_as_backslash_n_so_the_columns_stay_aligned():
    g = StarGraph()
    g.parse(data='<urn:a> <urn:p> "one\\ntwo" .', format="turtle")
    assert g.query("SELECT ?o WHERE { ?s ?p ?o }").to_table().splitlines()[-1] == "one\\ntwo"


def test_a_table_with_prefixes_full_writes_whole_iris_and_has_no_place_for_the_prefix_map():
    g = _people()
    result = g.query("PREFIX ex: <http://example.org/> SELECT ?who ?name WHERE { ?who ex:name ?name }")
    with pytest.raises(TypeError):  # a table has no place for the prefix map
        result.to_table(prefix_map=True)
    assert result.to_table(iris="full", skip_language=True).splitlines() == ["who                       name", "------------------------  -----", "http://example.org/alice  Alice"]
    assert result.to_table().splitlines()[-1] == 'ex:alice  "Alice"@en'
