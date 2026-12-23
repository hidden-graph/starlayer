"""One rule for the prefixes two objects exchange (``graph/CLAUDE.md``, "Prefixes (2026-12-18)"): an object with an INTERNAL prefix set adds a prefix it
does not bind, keeps one it binds (to the same namespace or another), and never adds a default.

Here: the text's own ``PREFIX`` lines go into the set of a ``StarQuery`` or ``StarRuleSet`` under that rule, and a run on a graph with an internal
set adds to it each prefix the text USES that the object resolved from itself, after the run succeeded."""

from __future__ import annotations

import pytest
from starlayer.errors import ExecutionError, FormatError
from starlayer.graph import DEFAULT_PREFIX_SET, StarDataset, StarGraph, StarPrefixSet
from starlayer.sparql import StarQuery, StarRuleSet

EX = "http://example.org/"
OTHER = "http://other.example/"
THIRD = "http://third.example/"
SELECT = "SELECT ?s WHERE { ?s ex:p ?o }"
UPDATE = "INSERT DATA { ex:a ex:p ex:b }"
RULES = "RULE { ?x ex:q ?y } WHERE { ?x ex:p ?y }"
GOAL = "?x ex:q ?y"
TRIPLE = f"<{EX}a> <{EX}p> <{EX}b> ."


def _graph(prefixes=None) -> StarGraph:
    """A graph with an internal set (``prefixes``, empty when none) holding one triple, written with full IRIs so the document declares nothing."""
    g = StarGraph(prefixes=dict(prefixes or {}))
    g.parse(data=TRIPLE, format="turtle")
    return g


def _text(make, declared: str = "") -> str:
    return declared + (SELECT if make is StarQuery else RULES)


def _run(obj, graph, **overrides):
    """Run ``obj`` on ``graph`` the way its class runs."""
    if obj.__class__ is StarQuery:
        return obj.update(graph, **overrides) if obj.is_update else obj.query(graph, **overrides)
    return obj.apply_rules(graph, **overrides)


class TestTextLinesGoIntoTheSetByTheRule:
    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_the_same_namespace_changes_nothing(self, make):
        obj = make(_text(make, f"PREFIX ex: <{EX}> "), prefixes={"ex": EX})
        assert obj.prefixes == {"ex": EX}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_contradicting_namespace_changes_nothing(self, make):
        obj = make(_text(make, f"PREFIX ex: <{EX}> "), prefixes={"ex": OTHER})
        assert obj.prefixes == {"ex": OTHER}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_new_name_is_added_and_every_declared_name_counts_used_or_not(self, make):
        obj = make(_text(make, f"PREFIX ez: <{OTHER}> PREFIX ex: <{EX}> "), prefixes={"keep": THIRD})
        assert obj.prefixes == {"keep": THIRD, "ez": OTHER, "ex": EX}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_the_run_still_reads_the_texts_own_line_first(self, make):
        obj = make(_text(make, f"PREFIX ex: <{EX}> "), prefixes={"ex": OTHER})
        g = _graph()
        assert (len(list(obj.query(g))) if make is StarQuery else len(obj.apply_rules(g))) == 1

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_assignment_and_copy_follow_the_same_rule(self, make):
        obj = make(_text(make, f"PREFIX ex: <{EX}> PREFIX ez: <{EX}> "), prefixes={"ex": OTHER})
        obj.prefixes = {"ez": THIRD}
        assert obj.prefixes == {"ez": THIRD, "ex": EX}
        assert obj.copy().prefixes == {"ez": THIRD, "ex": EX}
        assert obj.copy(text=_text(make, f"PREFIX ex: <{OTHER}> PREFIX ey: <{EX}> ")).prefixes == {"ez": THIRD, "ex": EX, "ey": EX}

    def test_update_text_follows_it_too(self):
        q = StarQuery(f"PREFIX ex: <{EX}> PREFIX ez: <{EX}> " + UPDATE, prefixes={"ex": OTHER})
        assert q.prefixes == {"ex": OTHER, "ez": EX}

    def test_a_custom_aggregate_query_follows_it_too(self):
        q = StarQuery(f"PREFIX ex: <{EX}> PREFIX ez: <{EX}> " + SELECT, prefixes={"ex": OTHER}, custom_aggregate_functions={"urn:agg": object})
        assert q.prefixes == {"ex": OTHER, "ez": EX}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_shared_set_is_still_not_written(self, make):
        shared = StarPrefixSet({"ex": OTHER})
        obj = make(_text(make, f"PREFIX ex: <{EX}> PREFIX ez: <{EX}> "), prefixes=shared)
        assert shared == {"ex": OTHER} and obj.prefixes == {"ex": OTHER}


class TestARunWritesTheUsedPrefixesIntoTheGraph:
    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_new_prefix_from_the_texts_line_is_added(self, make):
        g = _graph()
        _run(make(_text(make, f"PREFIX ex: <{EX}> ")), g)
        assert g.prefixes == {"ex": EX}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_new_prefix_from_the_objects_set_is_added(self, make):
        g = _graph()
        _run(make(_text(make), prefixes={"ex": EX}), g)
        assert g.prefixes == {"ex": EX}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_the_same_namespace_changes_nothing(self, make):
        g = _graph({"ex": EX})
        _run(make(_text(make, f"PREFIX ex: <{EX}> ")), g)
        assert g.prefixes == {"ex": EX}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_contradiction_changes_nothing(self, make):
        g = _graph({"ex": OTHER})
        _run(make(_text(make, f"PREFIX ex: <{EX}> ")), g)
        assert g.prefixes == {"ex": OTHER}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_prefix_only_declared_is_not_passed(self, make):
        g = _graph()
        _run(make(_text(make, f"PREFIX ex: <{EX}> PREFIX un: <{OTHER}> "), prefixes={"unused": THIRD}), g)
        assert g.prefixes == {"ex": EX}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_default_prefix_is_not_passed(self, make):
        DEFAULT_PREFIX_SET.bind("ex", EX)
        try:
            obj = make(_text(make))
        finally:
            DEFAULT_PREFIX_SET.clear()
        assert dict(obj.found_prefixes) == {"ex": EX} and obj.prefixes == {}
        g = _graph()
        _run(obj, g)
        assert g.prefixes == {}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_prefix_found_in_the_graph_is_not_passed_to_another_graph_that_lacks_it_only_through_the_defaults(self, make):
        """What the object found in its creation graph is in its own set (written at creation), so it is the object's own and goes to another graph; what
        it found only in the defaults does not."""
        first = _graph({"ex": EX})
        obj = make(_text(make), data_graph=first)
        assert obj.prefixes == {"ex": EX}
        second = _graph()
        _run(obj, second)
        assert second.prefixes == {"ex": EX}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_shared_graph_set_is_not_changed_and_there_is_no_error(self, make):
        shared = StarPrefixSet({"zz": OTHER})
        g = StarGraph(prefixes=shared)
        g.parse(data=TRIPLE, format="turtle")
        _run(make(_text(make, f"PREFIX ex: <{EX}> ")), g)
        assert shared == {"zz": OTHER} and g.prefixes == {"zz": OTHER}

    def test_a_failing_query_changes_nothing(self):
        g = StarGraph(prefixes={}, follow_imports=True)  # #226: only a graph that follows its imports reads them
        g.parse(data=f"<{EX}o> <http://www.w3.org/2002/07/owl#imports> <{OTHER}missing> .", format="turtle")  # an import nobody can load
        q = StarQuery(f"PREFIX ex: <{EX}> " + SELECT, entailment="http://www.w3.org/ns/entailment/RDFS")
        with pytest.raises(ExecutionError):
            q.query(g)
        assert g.prefixes == {}

    def test_a_failing_update_changes_nothing(self):
        g = _graph()
        q = StarQuery(f"PREFIX ex: <{EX}> INSERT {{ ?s ex:q ?o }} WHERE {{ ?s ex:p ?o }}", initBindings={"s": "not a term"})
        with pytest.raises(Exception):
            q.update(g)
        assert g.prefixes == {}

    def test_update_text_writes_its_used_prefixes(self):
        g = StarGraph(prefixes={})
        StarQuery(f"PREFIX ex: <{EX}> PREFIX un: <{OTHER}> " + UPDATE).update(g)
        assert g.prefixes == {"ex": EX} and len(g) == 1

    def test_a_query_with_a_custom_aggregate_uses_the_token_scan(self):
        g = _graph()
        q = StarQuery(f"PREFIX ex: <{EX}> PREFIX un: <{OTHER}> " + SELECT, custom_aggregate_functions={"urn:agg": object})
        q.query(g)
        assert g.prefixes == {"ex": EX}

    def test_a_name_inside_a_string_or_an_iri_is_no_use(self):
        g = _graph()
        StarQuery(f'PREFIX ex: <{EX}> PREFIX un: <{OTHER}> SELECT ?s WHERE {{ ?s <{EX}un:p> "un:x" . ?s ex:p ?o }}').query(g)
        assert g.prefixes == {"ex": EX}

    def test_an_assigned_set_of_prefixes_is_what_the_run_wrote(self):
        g = _graph()
        q = StarQuery(_text(StarQuery), prefixes={"ex": OTHER})
        q.prefixes = {"ex": EX}
        q.query(g)
        assert g.prefixes == {"ex": EX}

    def test_the_graph_given_at_creation_is_written_too(self):
        g = _graph()
        q = StarQuery(_text(StarQuery, f"PREFIX ex: <{EX}> "), data_graph=g)
        assert g.prefixes == {}  # making the object writes nothing to the graph
        q.query()
        assert g.prefixes == {"ex": EX}

    def test_a_graph_given_at_the_call_is_written_not_the_bound_one(self):
        bound, called = _graph(), _graph()
        StarQuery(_text(StarQuery, f"PREFIX ex: <{EX}> "), data_graph=bound).query(called)
        assert called.prefixes == {"ex": EX} and bound.prefixes == {}

    def test_a_dataset_is_written_like_a_graph(self):
        d = StarDataset(prefixes={})
        d.parse(data=TRIPLE, format="turtle")
        StarQuery(_text(StarQuery, f"PREFIX ex: <{EX}> ")).query(d)
        assert d.prefixes == {"ex": EX}

    def test_the_rdflib_style_calls_of_the_graph_do_not_write(self):
        g = _graph()
        g.query(f"PREFIX ex: <{EX}> " + SELECT)
        g.query(SELECT, initNs={"ex": EX})
        g.update(f"PREFIX ex: <{EX}> " + UPDATE)
        g.update(UPDATE, initNs={"ex": EX})
        assert g.prefixes == {}

    def test_the_result_still_abbreviates_with_the_queries_prefixes_last(self):
        g = _graph()
        result = StarQuery(f"PREFIX ex: <{EX}> " + SELECT).query(g)
        assert "ex:a" in result.to_table()


class TestARuleSetRunWritesTheUsedPrefixes:
    def test_query_writes_the_goals_prefix_from_the_set_and_the_rules(self):
        g = _graph()
        rules = StarRuleSet(f"PREFIX ex: <{EX}> " + RULES, prefixes={"gg": THIRD, "unused": OTHER})
        rules.query("?x ex:q gg:z", g)
        assert g.prefixes == {"ex": EX, "gg": THIRD}

    def test_a_goal_prefix_the_graph_binds_differently_is_left(self):
        g = _graph({"gg": OTHER})
        StarRuleSet(f"PREFIX ex: <{EX}> " + RULES, prefixes={"gg": THIRD}).query("?x ex:q gg:z", g)
        assert g.prefixes == {"gg": OTHER, "ex": EX}

    def test_a_goal_prefix_taken_from_the_graph_is_not_written_back_elsewhere(self):
        g = _graph({"gg": THIRD})
        StarRuleSet(f"PREFIX ex: <{EX}> " + RULES).query("?x ex:q gg:z", g)
        assert g.prefixes == {"gg": THIRD, "ex": EX}

    def test_a_goal_with_an_undeclared_prefix_fails_and_writes_nothing(self):
        g = _graph()
        with pytest.raises(FormatError):
            StarRuleSet(f"PREFIX ex: <{EX}> " + RULES).query("?x nope:q ?y", g)
        assert g.prefixes == {}

    def test_materialize_writes(self):
        g = _graph()
        StarRuleSet(f"PREFIX ex: <{EX}> PREFIX un: <{OTHER}> " + RULES).materialize(g)
        assert g.prefixes == {"ex": EX}

    def test_plan_writes_to_the_graph_given_or_bound(self):
        given, bound = _graph(), _graph()
        rules = StarRuleSet(f"PREFIX ex: <{EX}> " + RULES, data_graph=bound)
        rules.plan(given)
        assert given.prefixes == {"ex": EX} and bound.prefixes == {}
        rules.plan()
        assert bound.prefixes == {"ex": EX}
        free = StarRuleSet(f"PREFIX ex: <{EX}> " + RULES)
        free.plan()  # no graph: nothing to write to

    def test_a_graph_given_at_creation_is_written_by_infer(self):
        g = _graph()
        rules = StarRuleSet(f"PREFIX ex: <{EX}> " + RULES, data_graph=g)
        assert g.prefixes == {}
        rules.apply_rules()
        assert g.prefixes == {"ex": EX}

    def test_an_infer_that_fails_changes_nothing(self):
        g = _graph()
        rules = StarRuleSet(f"PREFIX ex: <{EX}> RULE {{ ?x ex:q ?y }} WHERE {{ ?x ex:p ?y }} RULE {{ ?x ex:p ?y }} WHERE {{ ?x ex:q ?y NOT {{ ?x ex:p ?y }} }}")
        with pytest.raises(Exception):
            rules.apply_rules(g)
        assert g.prefixes == {}

    def test_a_shared_graph_set_is_not_changed(self):
        shared = StarPrefixSet({"zz": OTHER})
        g = StarGraph(prefixes=shared)
        g.parse(data=TRIPLE, format="turtle")
        rules = StarRuleSet(f"PREFIX ex: <{EX}> " + RULES)
        rules.apply_rules(g)
        rules.query(GOAL, g)
        assert shared == {"zz": OTHER}
