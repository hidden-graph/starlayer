"""``prefixes=`` gives a ``StarQuery`` and a ``StarRuleSet`` their prefixes, as it does a ``StarGraph`` and a ``StarDataset``; ``initNs=`` is
gone from both (no alias) and stays the name on the rdflib-style graph calls. ``found_prefixes`` is what the object looked up when it was made."""

from __future__ import annotations

import pytest
from starlayer.errors import ExecutionError, FormatError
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
        assert (len(list(obj.query(_data()))) if make is StarQuery else len(obj.apply_srl_rules(_data()))) == 1

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_shared_prefix_set_is_held_by_reference(self, make):
        text = SELECT if make is StarQuery else RULES
        shared = StarPrefixSet({"ex": "http://other.example/"})
        obj = make(text, prefixes=shared)
        assert obj.prefixes == shared and obj.prefixes is not shared and obj.prefixes.readonly  # the read-only view of the set the object holds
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
        q.prefixes = {"ex": EX}
        assert len(list(q.query(_data()))) == 1
        with pytest.raises(TypeError, match="initNs"):
            q.query(_data(), initNs={"ex": EX})

    def test_update_takes_prefixes_and_refuses_initNs(self):
        q = StarQuery(UPDATE, prefixes={"ex": EX})
        g = _bare()
        q.update(g)
        assert len(g) == 1
        g = _bare()
        other = StarQuery("INSERT DATA { ex:a ex:p ex:b }", prefixes={"ex": "http://x/"})
        other.update(g)
        assert [t[0].value for t in g] == ["http://x/a"]
        with pytest.raises(TypeError, match="prefixes"):
            other.update(_bare(), prefixes={"ex": EX})
        g = _bare()
        other.prefixes = {"ex": EX}
        other.update(g)
        assert [t[0].value for t in g] == [EX + "a"]
        with pytest.raises(TypeError, match="initNs"):
            q.update(_bare(), initNs={"ex": EX})

    def test_check_takes_prefixes_and_refuses_initNs(self):
        q = StarQuery(SELECT, prefixes={"ex": "urn:other:"})
        q.prefixes = {"ex": EX}
        assert not q.check().problems
        with pytest.raises(TypeError, match="initNs"):
            q.check(initNs={"ex": EX})

    def test_a_rule_set_takes_prefixes_on_every_call_and_refuses_initNs(self):
        rules = StarRuleSet(RULES, prefixes={"ex": EX})
        bare = _bare()
        bare.parse(data=f"<{EX}a> <{EX}p> <{EX}b> .", format="turtle")
        rules.prefixes = {"ex": EX}
        assert len(rules.apply_srl_rules(bare)) == 1
        rules.prefixes = {"ex": EX}
        assert rules.plan().strata
        rules.prefixes = {"ex": EX}
        assert len(rules.materialize(bare).inferred) == 1
        rules.prefixes = {"ex": EX}
        assert len(list(rules.query("?x ex:q ?y", bare))) == 1
        rules.prefixes = {"ex": EX}
        assert not rules.check().problems
        for call in (rules.apply_srl_rules, rules.materialize, rules.query):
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



class TestErrorNamesTheParameter:
    """A prefix nobody declares is found when the object runs on a graph; the error names ``prefixes`` (the only parameter that declares one now)."""

    def test_star_query_names_prefixes(self):
        with pytest.raises(FormatError, match="undeclared prefix 'ex'.*pass it as prefixes"):
            StarQuery(SELECT).query(_bare())
        with pytest.raises(FormatError, match="undeclared prefix 'ex'.*pass it as prefixes"):
            StarQuery(UPDATE).update(_bare())

    def test_a_custom_aggregate_query_names_prefixes(self):
        with pytest.raises(FormatError, match="pass it as prefixes"):
            StarQuery(SELECT, custom_aggregate_functions={"urn:agg": object}).query(_bare())

    def test_star_rule_set_names_prefixes(self):
        with pytest.raises(FormatError, match="pass it as prefixes"):
            StarRuleSet(RULES).apply_srl_rules(_bare())

    def test_the_graph_calls_with_text_name_prefixes(self):
        g = _bare()
        with pytest.raises(FormatError, match="pass it as prefixes"):
            g.query(SELECT)
        with pytest.raises(FormatError, match="pass it as prefixes"):
            g.update(UPDATE)
        with pytest.raises(FormatError, match="pass it as prefixes"):
            g.relevant_subgraph(SELECT)

    def test_a_rule_set_takes_a_prefix_from_the_graph_it_runs_on_and_from_none_else(self):
        assert len(StarRuleSet(RULES).apply_srl_rules(_data())) == 1
        rules = StarRuleSet(RULES)
        assert dict(rules.found_prefixes) == {}  # nothing is looked up before a graph is given


class TestRdflibStyleCallsKeepInitNs:
    def test_graph_query_and_update_take_initNs(self):
        g = _bare()
        g.update(StarQuery(UPDATE, prefixes={"ex": EX}))
        assert len(list(g.query(StarQuery(SELECT, prefixes={"ex": EX})))) == 1
        assert len(list(g.query(StarQuery(SELECT, prefixes={"ex": EX})))) == 1  # prefixes= is the same call under the Star objects' name

    def test_relevant_subgraph_takes_initNs(self):
        g = _bare()
        g.update(StarQuery(UPDATE, prefixes={"ex": EX}))
        assert len(relevant_subgraph(g, SELECT, initNs={"ex": EX})) == 1
        assert len(g.relevant_subgraph(StarQuery(SELECT, prefixes={"ex": EX}))) == 1


def _text(make, declared: str = "") -> str:
    """The query or rule text of the parametrised ``make``, with ``declared`` (``PREFIX`` lines) in front."""
    return declared + (SELECT if make is StarQuery else RULES)


OTHER = "http://other.example/"


class TestInternalAndSharedSets:
    """``prefixes`` of a ``StarQuery`` or ``StarRuleSet`` is an internal or a shared ``StarPrefixSet``, as for a graph."""

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    @pytest.mark.parametrize("given", ["dict", "pairs", "none"])
    def test_a_dict_pairs_or_nothing_give_an_internal_copy(self, make, given):
        value = {"dict": {"ex": EX}, "pairs": [("ex", EX)], "none": None}[given]
        keep = dict(value) if given == "dict" else None
        obj = make(_text(make), prefixes=value) if given != "none" else make(_text(make, f"PREFIX ex: <{EX}> "))
        assert isinstance(obj.prefixes, StarPrefixSet) and not obj.prefixes.readonly
        assert obj.prefixes == {"ex": EX}
        if keep is not None:
            obj.prefixes.bind("zz", OTHER)  # fully editable, and the caller's dict is neither held nor changed
            assert value == keep and "zz" not in value
        obj.prefixes["yy"] = OTHER
        obj.prefixes.update({"xx": OTHER})
        assert obj.prefixes.unbind("yy") and obj.prefixes["xx"] == OTHER
        obj.prefixes.set_prefixes({"ex": EX})
        assert obj.prefixes == {"ex": EX}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_an_internal_set_is_not_the_callers_dict_even_when_changed_later(self, make):
        mine = {"ex": EX}
        obj = make(_text(make), prefixes=mine)
        mine["ex"] = OTHER
        assert obj.prefixes == {"ex": EX}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_shared_set_is_a_read_only_view_and_every_edit_raises(self, make):
        shared = StarPrefixSet({"ex": EX})
        obj = make(_text(make), prefixes=shared)
        view = obj.prefixes
        assert view.readonly and view == shared
        for edit in (
            lambda: view.bind("zz", OTHER),
            lambda: view.__setitem__("zz", OTHER),
            lambda: view.update({"zz": OTHER}),
            lambda: view.unbind("ex"),
            lambda: view.set_prefixes({}),
            lambda: view.pop("ex"),
            lambda: view.clear(),
        ):
            with pytest.raises(ExecutionError) as caught:
                edit()
            assert caught.value.kind == "shared"
        assert shared == {"ex": EX}

    def test_a_change_to_a_shared_set_is_seen_at_the_next_run_of_a_query(self):
        shared = StarPrefixSet({"ex": OTHER})
        q = StarQuery(SELECT, prefixes=shared)
        assert list(q.query(_data())) == []
        shared.bind("ex", EX)
        assert len(list(q.query(_data()))) == 1
        shared.bind("ex", OTHER)
        assert list(q.query(_data())) == []

    def test_a_change_to_a_shared_set_is_seen_by_a_rule_sets_goal(self):
        shared = StarPrefixSet({"ex": EX})
        rules = StarRuleSet(RULES, prefixes=shared)
        graph = _data()
        assert len(list(rules.query("?x ex:q ?y", graph))) == 1
        shared.bind("ex", OTHER)  # the rules were read when the rule set was made, a goal is read at each call
        assert not list(rules.query("?x ex:q ?y", graph))

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_view_given_back_is_shared_too(self, make):
        shared = StarPrefixSet({"ex": EX})
        first = make(_text(make), prefixes=shared)
        second = make(_text(make), prefixes=first.prefixes)  # the read-only view of a set shares that set
        shared.bind("ex", OTHER)
        assert second.prefixes == {"ex": OTHER} and second.prefixes.readonly

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_bad_values_are_refused_and_change_nothing(self, make):
        obj = make(_text(make), prefixes={"ex": EX})
        with pytest.raises(ValueError):
            obj.prefixes = {"ex": "not an iri"}
        with pytest.raises(TypeError, match="prefixes"):
            obj.prefixes = 5
        assert obj.prefixes == {"ex": EX}


class TestPrefixLinesOfTheText:
    """The ``PREFIX`` lines of the text are added to an internal set (a name the set binds already keeps its binding), and are not added to a shared set."""

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_the_texts_lines_are_added_to_an_internal_set(self, make):
        obj = make(_text(make, f"PREFIX ex: <{EX}> PREFIX ez: <{OTHER}> "))
        assert obj.prefixes == {"ex": EX, "ez": OTHER}
        assert dict(obj.found_prefixes) == {}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_binding_of_the_same_name_is_kept_and_the_run_reads_the_line_first(self, make):
        obj = make(_text(make, f"PREFIX ex: <{EX}> "), prefixes={"ex": OTHER, "keep": OTHER})
        assert obj.prefixes == {"ex": OTHER, "keep": OTHER}  # rule (2): a contradiction changes nothing
        assert (len(list(obj.query(_data()))) if make is StarQuery else len(obj.apply_srl_rules(_data()))) == 1  # the text's own line is still read first

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_the_same_binding_changes_nothing_and_a_new_name_is_added(self, make):
        obj = make(_text(make, f"PREFIX ex: <{EX}> PREFIX ez: <{OTHER}> "), prefixes={"ex": EX})
        assert obj.prefixes == {"ex": EX, "ez": OTHER}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_copy_keeps_the_binding_and_a_new_text_adds_only_what_the_set_lacks(self, make):
        obj = make(_text(make, f"PREFIX ex: <{EX}> "), prefixes={"ex": OTHER})
        assert obj.copy().prefixes == {"ex": OTHER}
        other = obj.copy(source=_text(make, f"PREFIX ex: <{EX}> PREFIX ez: <{EX}> "))
        assert other.prefixes == {"ex": OTHER, "ez": EX}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_a_shared_set_does_not_get_the_texts_lines(self, make):
        shared = StarPrefixSet({"ex": OTHER})
        obj = make(_text(make, f"PREFIX ex: <{EX}> "), prefixes=shared)
        assert shared == {"ex": OTHER} and obj.prefixes == {"ex": OTHER}
        if make is StarQuery:
            assert len(list(obj.query(_data()))) == 1  # the text's own line still comes first at a run

    def test_update_text_adds_its_lines_too(self):
        q = StarQuery(f"PREFIX ex: <{EX}> PREFIX ez: <{EX}> " + UPDATE, prefixes={"ex": OTHER})
        assert q.prefixes == {"ex": OTHER, "ez": EX}
        g = _bare()
        q.update(g)
        assert len(g) == 1
        shared = StarPrefixSet({"zz": OTHER})
        assert StarQuery(f"PREFIX ex: <{EX}> " + UPDATE, prefixes=shared).prefixes == {"zz": OTHER} and shared == {"zz": OTHER}

    def test_a_query_with_a_custom_aggregate_adds_its_lines_too(self):
        q = StarQuery(f"PREFIX ex: <{EX}> " + SELECT, custom_aggregate_functions={"urn:agg": object})
        assert q.prefixes == {"ex": EX}

    def test_a_rule_set_made_by_hand_holds_its_prefixes_and_one_decoded_from_its_tree_holds_the_tree_declarations(self):
        from starlayer.sparql import srl

        rules = StarRuleSet(f"PREFIX ex: <{EX}> " + RULES)
        made = StarRuleSet._of(rules.rules, prefixes={"ex": EX})
        assert made.prefixes == {"ex": EX} and StarRuleSet(made.source) == made
        graph, root = srl._ruleset_to_tree(rules)
        assert srl._tree_to_ruleset(graph, root).prefixes == {"ex": EX}  # the tree holds the declarations (2026-12-19)

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_assignment_of_a_dict_adds_the_texts_lines_to_the_new_set(self, make):
        obj = make(_text(make, f"PREFIX ex: <{EX}> "))
        old = obj.prefixes
        obj.prefixes = {"ex": OTHER, "other": OTHER}
        assert obj.prefixes is not old and obj.prefixes == {"ex": OTHER, "other": OTHER}  # the new set's own binding is kept
        obj.prefixes = None
        assert obj.prefixes == {"ex": EX}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_assignment_of_a_set_shares_it_and_adds_nothing(self, make):
        obj = make(_text(make, f"PREFIX ex: <{EX}> "))
        shared = StarPrefixSet({"zz": OTHER})
        obj.prefixes = shared
        assert obj.prefixes.readonly and obj.prefixes == {"zz": OTHER} and shared == {"zz": OTHER}
        shared.bind("yy", OTHER)
        assert obj.prefixes == {"zz": OTHER, "yy": OTHER}
        with pytest.raises(ExecutionError) as caught:
            obj.prefixes.bind("xx", OTHER)
        assert caught.value.kind == "shared"
        obj.prefixes = {"ex": EX}  # a dict gives it a set of its own again
        assert not obj.prefixes.readonly


class TestCopyAndShowWithSets:
    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_copy_copies_an_internal_set_and_shares_a_shared_one(self, make):
        obj = make(_text(make), prefixes={"ex": EX})
        copy = obj.copy()
        copy.prefixes.bind("zz", OTHER)
        assert "zz" not in obj.prefixes and copy.prefixes == {"ex": EX, "zz": OTHER}
        shared = StarPrefixSet({"ex": EX})
        held = make(_text(make), prefixes=shared)
        again = held.copy()
        assert again.prefixes.readonly
        shared.bind("yy", OTHER)
        assert "yy" in again.prefixes and "yy" in held.prefixes
        assert not held.copy(prefixes={"ex": EX}).prefixes.readonly  # a dict replaces it with a set of its own

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_to_dict_shows_the_set_with_the_texts_lines_for_an_internal_one(self, make):
        shown = make(_text(make, f"PREFIX ez: <{OTHER}> "), prefixes={"ex": EX}).to_dict()
        assert shown["prefixes"] == {"ex": EX, "ez": OTHER}
        shared = StarPrefixSet({"ex": EX})
        assert make(_text(make, f"PREFIX ez: <{OTHER}> "), prefixes=shared).to_dict()["prefixes"] == {"ex": EX}
        assert StarQuery("SELECT * WHERE { ?s ?p ?o }").to_dict()["prefixes"] == {}

    @pytest.mark.parametrize("make", [StarQuery, StarRuleSet])
    def test_repr_names_prefixes_for_a_shared_set_or_more_than_the_text_declares(self, make):
        declared = f"PREFIX ex: <{EX}> "
        assert "prefixes" not in repr(make(_text(make, declared)))
        assert "prefixes" in repr(make(_text(make, declared), prefixes={"zz": OTHER}))
        assert "prefixes" in repr(make(_text(make, declared), prefixes=StarPrefixSet()))

    def test_check_uses_the_objects_prefixes_and_an_assigned_set_replaces_them(self):
        q = StarQuery(SELECT, prefixes={"ex": OTHER})
        assert not q.check().problems
        q.prefixes = StarPrefixSet({"ex": EX})
        assert not q.check().problems
        rules = StarRuleSet(RULES, prefixes=StarPrefixSet({"ex": EX}))
        assert not rules.check().problems
        q.prefixes = StarPrefixSet({"ex": EX})
        assert len(list(q.query(_data()))) == 1




