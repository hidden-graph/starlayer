"""``StarRuleSet.query`` and ``Materialization.query`` answer with the ``Result`` that ``StarLayerGraph.query()`` returns: SELECT for a goal
with variables, ASK for one without."""

from __future__ import annotations

import json

import pyoxigraph as ox
from starlayer.graph import StarLayerGraph
from starlayer.graph.execution.result import Result
from starlayer.sparql import StarRuleSet

EX = "http://example.org/"
RULES = (
    f"PREFIX ex: <{EX}>\n"
    "RULE { ?a ex:ancestorOf ?b } WHERE { ?a ex:parentOf ?b }\n"
    "RULE { ?a ex:ancestorOf ?c } WHERE { ?a ex:parentOf ?b . ?b ex:ancestorOf ?c }"
)


def _graph(data: str = "ex:alice ex:parentOf ex:bob . ex:bob ex:parentOf ex:carol .") -> StarLayerGraph:
    g = StarLayerGraph(prefixes={"ex": EX})
    g.parse(data=f"@prefix ex: <{EX}> . " + data, format="turtle")
    return g


def _ex(name: str) -> ox.NamedNode:
    return ox.NamedNode(EX + name)


def test_a_goal_with_variables_is_a_select_result():
    result = StarRuleSet(RULES).query("?who ex:ancestorOf ex:carol", _graph())
    assert isinstance(result, Result) and result.type == "SELECT"
    assert [v.value for v in result.vars] == ["who"]
    assert len(result) == 2 and bool(result)
    assert [row.who for row in result] == [_ex("alice"), _ex("bob")]
    assert result.rows[0]["who"] == _ex("alice")


def test_the_columns_are_the_goal_variables_in_order_of_first_appearance():
    result = StarRuleSet(RULES).query("?b ex:ancestorOf ?a", _graph())
    assert [v.value for v in result.vars] == ["b", "a"]
    assert result.to_table() == "b         a\n--------  --------\nex:alice  ex:bob\nex:alice  ex:carol\nex:bob    ex:carol"


def test_rows_are_sorted_by_their_terms_text_whatever_order_the_graph_was_written_in():
    rules = StarRuleSet(RULES)
    forward = _graph("ex:c ex:parentOf ex:d . ex:a ex:parentOf ex:b .")
    backward = _graph("ex:a ex:parentOf ex:b . ex:c ex:parentOf ex:d .")
    first = rules.query("?x ex:ancestorOf ?y", forward)
    assert [(r.x, r.y) for r in first] == [(_ex("a"), _ex("b")), (_ex("c"), _ex("d"))]
    assert first.rows == rules.query("?x ex:ancestorOf ?y", backward).rows


def test_a_row_is_not_repeated():
    rules = StarRuleSet(f"PREFIX ex: <{EX}>\nRULE {{ ?x ex:q ex:o }} WHERE {{ ?x ex:p ?y }}")
    assert len(rules.query("?x ex:q ex:o", _graph("ex:s ex:p ex:a , ex:b ."))) == 1


def test_the_table_is_printed_with_the_prefixes_the_goal_was_resolved_with():
    result = StarRuleSet(RULES).query("?who ex:ancestorOf ex:carol", _graph())
    assert result.to_table() == "who\n--------\nex:alice\nex:bob"
    assert result.to_table(prefixes="full").splitlines()[2] == f"{EX}alice"


def test_the_rule_sets_prefixes_are_used_when_the_graph_has_none():
    g = StarLayerGraph(prefixes={})
    g.parse(data=f"<{EX}alice> <{EX}parentOf> <{EX}bob> .", format="ntriples")
    assert StarRuleSet(RULES).query("?who ex:ancestorOf ex:bob", g).to_table() == "who\n--------\nex:alice"


def test_to_json_abbreviates_with_the_same_prefixes():
    result = StarRuleSet(RULES).query("?who ex:ancestorOf ex:carol", _graph())
    assert json.loads(result.to_json()) == {"variables": ["who"], "rows": [{"who": "ex:alice"}, {"who": "ex:bob"}]}


def test_a_goal_with_no_variable_is_an_ask_result():
    rules = StarRuleSet(RULES)
    yes = rules.query("ex:alice ex:ancestorOf ex:carol", _graph())
    no = rules.query("ex:carol ex:ancestorOf ex:alice", _graph())
    assert yes.type == no.type == "ASK"
    assert yes.askAnswer is True and bool(yes) is True
    assert no.askAnswer is False and bool(no) is False
    assert yes.to_table() == "true" and no.to_table() == "false"
    assert json.loads(yes.to_json()) == {"boolean": True}


def test_a_goal_that_matches_nothing_is_an_empty_result_with_its_header():
    result = StarRuleSet(RULES).query("?who ex:ancestorOf ex:alice", _graph())
    assert result.type == "SELECT" and len(result) == 0 and not result
    assert result.to_table() == "who\n---"
    assert json.loads(result.to_json()) == {"variables": ["who"], "rows": []}


def test_a_triple_pattern_goal_is_accepted():
    rules = StarRuleSet(RULES)
    result = rules.query(rules.rules[0].head[0], _graph())
    assert [v.value for v in result.vars] == ["a", "b"] and len(result) == 3


def test_a_materialization_answers_with_the_same_kind_of_result():
    rules, base = StarRuleSet(RULES), _graph()
    kept = rules.materialize(base)
    select = kept.query("?who ex:ancestorOf ex:carol")
    assert isinstance(select, Result)
    assert select.to_table() == "who\n--------\nex:alice\nex:bob"
    assert select.rows == rules.query("?who ex:ancestorOf ex:carol", base).rows
    assert kept.query("ex:alice ex:ancestorOf ex:carol").askAnswer is True
    assert kept.query("ex:carol ex:ancestorOf ex:alice").askAnswer is False


def test_the_old_list_of_dicts_is_gone():
    result = StarRuleSet(RULES).query("?who ex:ancestorOf ex:carol", _graph())
    assert not isinstance(result, list)
    assert all(not isinstance(row, dict) for row in result)
