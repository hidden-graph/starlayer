"""``prefixes=`` gives a ``StarQuery`` and a ``StarRuleSet`` their prefixes, as it does a ``StarGraph`` and a ``StarDataset``; ``initNs=`` is
gone from both (no alias) and stays the name on the rdflib-style graph calls. ``found_prefixes`` is what the object looked up when it was made."""

from __future__ import annotations

import pytest
from starlayer.errors import FormatError
from starlayer.graph import DEFAULT_PREFIX_SET, StarGraph, StarPrefixSet
from starlayer.sparql import StarQuery, StarRuleSet
from starlayer.sparql.relevant import relevant_subgraph

EX = "http://example.org/"
SELECT = "SELECT ?s WHERE { ?s ex:p ?o }"
UPDATE = "INSERT DATA { ex:a ex:p ex:b }"
RULES = "RULE { ?x ex:q ?y } WHERE { ?x ex:p ?y }"


def _data() -> StarGraph:
    g = StarGraph()
    g.parse(data=f"@prefix ex: <{EX}> . ex:a ex:p ex:b .", format="turtle")
    return g


def _bare() -> StarGraph:
    return StarGraph(prefixes={})


class TestConstructorKeyword:
    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_dict_declares_the_prefix(self, make):
        text = SELECT if make is StarQuery else RULES
        obj = make(text, prefixes={"ex": EX})
        assert obj.prefixes == {"ex": EX}
        assert (len(list(obj.query(_data()))) if make is StarQuery else len(obj.infer(_data()))) == 1

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_shared_prefix_set_is_held_by_reference(self, make):
        text = SELECT if make is StarQuery else RULES
        shared = StarPrefixSet({"ex": "http://other.example/"})
        obj = make(text, prefixes=shared)
        assert obj.prefixes is shared
        shared["ex"] = EX  # changed after the object was made
        assert obj.prefixes == {"ex": EX}
        if make is StarQuery:  # a query resolves its prefixes at each run; a rule set read its text when it was made
            assert len(list(obj.query(_data()))) == 1

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_initNs_is_a_type_error(self, make):
        with pytest.raises(TypeError, match="initNs"):
            make(SELECT if make is StarQuery else RULES, initNs={"ex": EX})

    def test_the_text_prefixes_of_a_query_are_checked_for_the_given_ones(self):
        with pytest.raises(TypeError, match="prefixes"):
            StarQuery(SELECT, prefixes=5)
        with pytest.raises(TypeError, match="prefixes"):
            StarRuleSet(RULES, prefixes=5)


class TestPerCallOverrides:
    def test_query_takes_prefixes_and_refuses_initNs(self):
        q = StarQuery(SELECT, prefixes={"ex": "http://other.example/"})
        assert list(q.query(_data())) == []
        assert len(list(q.query(_data(), prefixes={"ex": EX}))) == 1
        with pytest.raises(TypeError, match="initNs"):
            q.query(_data(), initNs={"ex": EX})

    def test_update_takes_prefixes_and_refuses_initNs(self):
        q = StarQuery(UPDATE, prefixes={"ex": EX})
        g = _bare()
        q.update(g)
        assert len(g) == 1
        g = _bare()
        StarQuery("INSERT DATA { ex:a ex:p ex:b }", prefixes={"ex": "http://x/"}).update(g, prefixes={"ex": EX})
        assert [t[0].value for t in g] == [EX + "a"]
        with pytest.raises(TypeError, match="initNs"):
            q.update(_bare(), initNs={"ex": EX})

    def test_check_takes_prefixes_and_refuses_initNs(self):
        q = StarQuery(SELECT, prefixes={"ex": "urn:other:"})
        assert not q.check(prefixes={"ex": EX}).problems
        with pytest.raises(TypeError, match="initNs"):
            q.check(initNs={"ex": EX})

    def test_a_rule_set_takes_prefixes_on_every_call_and_refuses_initNs(self):
        rules = StarRuleSet(RULES, prefixes={"ex": EX})
        bare = _bare()
        bare.parse(data=f"<{EX}a> <{EX}p> <{EX}b> .", format="turtle")
        assert len(rules.infer(bare, prefixes={"ex": EX})) == 1
        assert rules.plan(prefixes={"ex": EX}).strata
        assert len(rules.materialize(bare, prefixes={"ex": EX}).inferred) == 1
        assert len(list(rules.query("?x ex:q ?y", bare, prefixes={"ex": EX}))) == 1
        assert not rules.check(prefixes={"ex": EX}).problems
        for call in (rules.infer, rules.materialize, rules.query):
            args = ("?x ex:q ?y", bare) if call == rules.query else (bare,)
            with pytest.raises(TypeError, match="initNs"):
                call(*args, initNs={"ex": EX})
        with pytest.raises(TypeError, match="initNs"):
            rules.plan(initNs={"ex": EX})
        with pytest.raises(TypeError, match="initNs"):
            rules.check(initNs={"ex": EX})


class TestAssignmentCopyAndShow:
    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_assignment_is_checked_and_works(self, make):
        obj = make(SELECT if make is StarQuery else RULES, prefixes={"ex": EX})
        with pytest.raises(TypeError, match="prefixes"):
            obj.prefixes = "nope"
        with pytest.raises(TypeError, match="prefixes"):
            obj.prefixes = {1: EX}
        assert obj.prefixes == {"ex": EX}
        obj.prefixes = {"ex": "http://changed.example/"}
        assert obj.prefixes == {"ex": "http://changed.example/"}
        with pytest.raises(AttributeError, match="prefixes"):
            obj.initNs = {"ex": EX}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_to_dict_has_a_prefixes_key_and_no_initNs(self, make):
        shown = make(SELECT if make is StarQuery else RULES, prefixes={"ex": EX}).to_dict()
        assert shown["prefixes"] == {"ex": EX} and "initNs" not in shown
        assert make(SELECT if make is StarQuery else RULES, prefixes={"ex": EX}).to_json()

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_copy_replaces_prefixes(self, make):
        obj = make(SELECT if make is StarQuery else RULES, prefixes={"ex": EX})
        copy = obj.copy(prefixes={"ex": "http://other.example/"})
        assert copy.prefixes == {"ex": "http://other.example/"} and obj.prefixes == {"ex": EX}
        with pytest.raises(TypeError, match="initNs"):
            obj.copy(initNs={"ex": EX})
        assert "prefixes" in repr(obj)


class TestFoundPrefixes:
    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_found_prefixes_holds_what_the_graph_supplied_and_not_the_given_ones(self, make):
        text = SELECT if make is StarQuery else RULES
        text = text.replace("?o }", "?o . ?o ey:p ?z }") if make is StarQuery else text.replace("?y }", "?y . ?y ey:p ?z }")
        graph = StarGraph(prefixes={"ex": "http://graph.example/", "ey": "http://ey.example/", "unused": "http://unused.example/"})
        obj = make(text, prefixes={"ex": EX}, data_graph=graph)
        found = obj.found_prefixes
        assert isinstance(found, StarPrefixSet)
        assert dict(found) == {"ey": "http://ey.example/"}  # the given ex is not in it, nor is a prefix the text does not use
        assert obj.prefixes == {"ex": EX}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_found_prefixes_include_the_defaults_and_are_a_copy(self, make):
        text = SELECT if make is StarQuery else RULES
        DEFAULT_PREFIX_SET.bind("ex", EX)
        try:
            obj = make(text)
        finally:
            DEFAULT_PREFIX_SET.clear()
        found = obj.found_prefixes
        assert dict(found) == {"ex": EX}
        found["ex"] = "http://changed.example/"
        assert dict(obj.found_prefixes) == {"ex": EX}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_found_prefixes_is_read_only(self, make):
        obj = make(SELECT if make is StarQuery else RULES, prefixes={"ex": EX})
        with pytest.raises(AttributeError, match="read-only"):
            obj.found_prefixes = {}
        assert dict(obj.found_prefixes) == {}

    def test_run_time_order_is_the_text_then_prefixes_then_what_was_found(self):
        graph = StarGraph(prefixes={"ex": "http://graph.example/"})
        q = StarQuery(SELECT, data_graph=graph)
        assert q.found_prefixes == {"ex": "http://graph.example/"}
        g = StarGraph(prefixes={})
        g.parse(data="<http://graph.example/a> <http://graph.example/p> <http://graph.example/b> .", format="turtle")
        assert len(list(q.query(g))) == 1  # the found one is used
        assert list(q.query(g, prefixes={"ex": EX})) == []  # the call's prefixes come before the found ones
        assert list(StarQuery("PREFIX ex: <urn:x:> " + SELECT, prefixes={"ex": EX}, data_graph=graph).query(g)) == []  # the text's own line first


class TestErrorNamesTheParameter:
    @pytest.mark.parametrize("text", [SELECT, UPDATE])
    def test_star_query_names_prefixes(self, text):
        with pytest.raises(FormatError, match="undeclared prefix 'ex'.*pass it as prefixes"):
            StarQuery(text, data_graph=_bare())

    def test_a_custom_aggregate_query_names_prefixes(self):
        with pytest.raises(FormatError, match="pass it as prefixes"):
            StarQuery(SELECT, custom_aggregate_functions={"urn:agg": object})

    def test_star_rule_set_names_prefixes(self):
        with pytest.raises(FormatError, match="pass it as prefixes"):
            StarRuleSet(RULES, data_graph=_bare())

    def test_the_rdflib_style_graph_calls_name_initNs(self):
        g = _bare()
        with pytest.raises(FormatError, match="pass it as initNs"):
            g.query(SELECT)
        with pytest.raises(FormatError, match="pass it as initNs"):
            g.update(UPDATE)
        with pytest.raises(FormatError, match="pass it as initNs"):
            g.relevant_subgraph(SELECT)


class TestRdflibStyleCallsKeepInitNs:
    def test_graph_query_and_update_take_initNs(self):
        g = _bare()
        g.update(UPDATE, initNs={"ex": EX})
        assert len(list(g.query(SELECT, initNs={"ex": EX}))) == 1
        with pytest.raises(TypeError, match="prefixes"):
            g.query(SELECT, prefixes={"ex": EX})

    def test_relevant_subgraph_takes_initNs(self):
        g = _bare()
        g.update(UPDATE, initNs={"ex": EX})
        assert len(relevant_subgraph(g, SELECT, initNs={"ex": EX})) == 1
        assert len(g.relevant_subgraph(SELECT, initNs={"ex": EX})) == 1
