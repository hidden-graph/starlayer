"""``validate_sparql_tree`` writes each tree that conforms to the shapes out as text and reads the text back with the library's own parser;
it runs nothing, so a query that calls an extension function is fine and an update is never applied."""

import pyoxigraph as ox
from starlayer.shacl.engine.terms import SH
from starlayer.sparql import sparql_to_tree, validate_sparql_tree
from starlayer.sparql.check import check_query
from starlayer.sparql.vocab import PY_STR_DATATYPE, SQE

GOOD = "SELECT ?x WHERE { ?x <urn:p> ?y }"
EXTENSION = "SELECT ?x WHERE { ?x <urn:p> ?y } ORDER BY <urn:nope>(?y)"  # in the grammar and the shapes; the engine has no function <urn:nope>
SERVICE = "SELECT ?x WHERE { SERVICE <http://127.0.0.1:1/sparql> { ?x <urn:p> ?y } }"
UPDATE = "INSERT DATA { <http://e/a> <http://e/b> <http://e/c> }"
RULES = "RULE { ?x <http://e/q> ?y } WHERE { ?x <http://e/p> ?y }"


def _messages(report):
    return [m.value for m in report.report_graph.objects(None, SH.resultMessage)]


def test_good_trees_of_every_kind_conform():
    for text in (GOOD, UPDATE, RULES, ""):
        tree, _ = sparql_to_tree(text)
        report = validate_sparql_tree(tree)
        assert report.conforms and "Conforms: True" in report.report_text, text


def test_a_query_that_calls_an_extension_function_conforms_because_nothing_is_run():
    tree, _ = sparql_to_tree(EXTENSION)
    assert validate_sparql_tree(tree).conforms
    assert [p.kind for p in check_query(EXTENSION).problems].count("engine") == 1  # check_query is the check that asks the engine


def test_a_query_with_service_is_not_run():
    tree, _ = sparql_to_tree(SERVICE)
    assert validate_sparql_tree(tree).conforms


def test_a_tree_whose_text_contradicts_its_version_does_not_conform():
    tree, root = sparql_to_tree(GOOD)
    tree.add((root, SQE.version, ox.Literal("9.9", datatype=PY_STR_DATATYPE)))
    report = validate_sparql_tree(tree)
    assert not report.conforms
    (result,) = report.results
    assert result.focus == root and str(result.severity) == str(SH.Violation)
    (message,) = _messages(report)
    assert "contradicts its VERSION" in message and "9.9" in message


def test_two_queries_in_one_graph_only_the_bad_one_is_reported():
    tree, first = sparql_to_tree(GOOD)
    _, second = sparql_to_tree(GOOD, tree_graph=tree)
    tree.add((second, SQE.version, ox.Literal("9.9", datatype=PY_STR_DATATYPE)))
    report = validate_sparql_tree(tree)
    assert [r.focus for r in report.results] == [second] and first != second


def test_a_broken_tree_is_reported_by_the_shapes_only():
    tree, _ = sparql_to_tree("SELECT ?x WHERE { ?a <urn:p> ?y }")
    report = validate_sparql_tree(tree)
    assert not report.conforms and all("rendered text" not in m for m in _messages(report))
