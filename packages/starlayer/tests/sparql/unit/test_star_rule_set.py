"""``StarRuleSet`` - the one way into SRL rules: the text is parsed when the object is made and the options of a run (entailment,
imports loader, ignore_imports, graph) are bound once, as ``StarQuery`` binds a query's, and overridden for one call by a keyword."""

from __future__ import annotations

import json

import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError, FormatError
from starlayer.graph import ENTAILMENT, StarGraph
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.sparql import StarQuery, StarRuleSet, sparql_to_tree, srl, tree_to_sparql

EX = "http://example.org/"
P = f"PREFIX ex: <{EX}>\n"
ANC = P + "RULE { ?x ex:anc ?y } WHERE { ?x ex:parent ?y }"
SEEN = P + "RULE { ?x ex:seen true } WHERE { ?x a ex:Animal }"
LIB = EX + "lib.srl"
LIB_TEXT = P + "RULE { ?x ex:anc ?y } WHERE { ?x ex:parent ?y }"
WITH_IMPORT = f"IMPORTS <{LIB}>\n" + P + "RULE { ?x ex:known ?y } WHERE { ?x ex:anc ?y }"


def _graph(data: str = "ex:a ex:parent ex:b .") -> StarGraph:
    g = StarGraph()
    g.parse(data=f"@prefix ex: <{EX}> . " + data, format="turtle")
    return g


def _animals() -> StarGraph:
    return _graph("@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . ex:Dog rdfs:subClassOf ex:Animal . ex:rex a ex:Dog .")


def _loader(iri):
    return {LIB: LIB_TEXT}[iri.value]


def _count(rows) -> int:
    return len(list(rows))


class TestConstruction:
    def test_the_text_is_parsed_when_the_object_is_made(self):
        rules = StarRuleSet(ANC)
        assert len(rules.rules) == 1 and rules.is_resolved

    def test_a_syntax_error_raises_at_construction(self):
        with pytest.raises(FormatError) as raised:
            StarRuleSet("RULE { ?x")
        assert raised.value.kind == "srl"

    def test_the_section_4_2_conditions_are_not_checked_when_it_is_made(self):
        unbound_head = StarRuleSet(P + "RULE { ?x ex:p ?z } WHERE { ?x ex:q ?y }")  # ?z is never bound: loads, running refuses
        with pytest.raises(FormatError):
            unbound_head.apply_rules(_graph())

    def test_the_old_class_name_is_gone(self):  # the old constructor function is guarded in tests/repo/test_function_names.py
        assert not hasattr(srl, "RuleSet")
        assert srl.StarRuleSet is StarRuleSet

    def test_the_imports_are_resolved_at_construction_when_a_loader_is_bound(self):
        calls = []

        def loader(iri):
            calls.append(iri.value)
            return _loader(iri)

        rules = StarRuleSet(WITH_IMPORT, entailment=StarEntailment(imports_loader=loader))
        assert rules.is_resolved and len(rules.rules) == 2 and calls == [LIB]
        rules.apply_rules(_graph())
        assert calls == [LIB]  # run time reads nothing again

    def test_imports_stay_unresolved_without_a_loader_and_running_refuses_them(self):
        rules = StarRuleSet(WITH_IMPORT)
        assert not rules.is_resolved
        with pytest.raises(ExecutionError) as raised:
            rules.apply_rules(_graph())
        assert raised.value.kind == "import"

    def test_ignore_imports_at_construction_resolves_nothing_even_with_a_loader(self):
        def loader(iri):
            raise AssertionError("must not be read")

        rules = StarRuleSet(WITH_IMPORT, entailment=StarEntailment(imports_loader=loader, ignore_imports=True))
        assert not rules.is_resolved
        assert rules.apply_rules(_graph()) is not None  # and every run leaves the imports out too


class TestBoundOptionsAreUsed:
    def test_entailment_bound_at_construction_is_applied_by_infer_query_and_materialize(self):
        plain = StarRuleSet(SEEN)
        bound = StarRuleSet(SEEN, entailment=ENTAILMENT.RDFS)
        base = _animals()
        assert len(plain.apply_rules(base)) == 0 and len(bound.apply_rules(base)) == 1
        assert len(plain.query("ex:rex ex:seen ?v", base)) == 0 and len(bound.query("ex:rex ex:seen ?v", base)) == 1
        assert not plain.materialize(base).query("ex:rex ex:seen ?v") and bound.materialize(base).query("ex:rex ex:seen ?v")

    def test_a_call_object_that_turns_ignore_imports_off_brings_its_own_loader(self):
        # ignore_imports=True kept them out of the construction-time resolution; a call's object replaces the bound one as a whole,
        # so the loader that resolves them for the call is the call object's
        rules = StarRuleSet(WITH_IMPORT, entailment=StarEntailment(imports_loader=_loader, ignore_imports=True))
        assert len(rules.apply_rules(_graph())) == 0  # the bound ignore_imports: the document's own rule alone, which needs ex:anc
        on = StarEntailment(imports_loader=_loader, ignore_imports=False)
        assert len(rules.apply_rules(_graph(), entailment=on)) == 2
        assert len(rules.query("?x ex:known ?y", _graph(), entailment=on)) == 1
        assert len(rules.plan(entailment=on).strata) >= 1
        with pytest.raises(ExecutionError):  # no loader on the call's object: the bound loader is not borrowed
            rules.apply_rules(_graph(), entailment=StarEntailment(ignore_imports=False))

    def test_a_bound_ignore_imports_applies_to_every_method(self):
        rules = StarRuleSet(WITH_IMPORT, entailment=StarEntailment(ignore_imports=True))
        assert len(rules.apply_rules(_graph())) == 0
        assert len(rules.query("?x ex:known ?y", _graph())) == 0
        assert len(rules.materialize(_graph()).inferred) == 0
        assert len(rules.plan().strata) == 1


class TestOverridesWinForOneCall:
    def test_a_call_entailment_wins_and_leaves_the_bound_value(self):
        rules = StarRuleSet(SEEN)
        base = _animals()
        assert len(rules.apply_rules(base)) == 0
        assert len(rules.apply_rules(base, entailment=ENTAILMENT.RDFS)) == 1
        assert rules.entailment.regimes == frozenset()
        assert len(rules.query("ex:rex ex:seen ?v", base, entailment=ENTAILMENT.RDFS)) == 1
        assert rules.materialize(base, entailment=ENTAILMENT.RDFS).query("ex:rex ex:seen ?v")
        assert len(rules.apply_rules(base)) == 0

    def test_entailment_none_switches_a_bound_entailment_off_for_one_call(self):
        rules = StarRuleSet(SEEN, entailment=ENTAILMENT.RDFS)
        base = _animals()
        assert len(rules.apply_rules(base)) == 1
        assert len(rules.apply_rules(base, entailment=None)) == 0
        assert len(rules.query("ex:rex ex:seen ?v", base, entailment=None)) == 0
        assert not rules.materialize(base, entailment=None).query("ex:rex ex:seen ?v")
        assert rules.entailment.regimes == StarEntailment(ENTAILMENT.RDFS).regimes
        assert len(rules.apply_rules(base)) == 1  # bound again on the next call

    def test_a_call_loader_wins_over_the_bound_one(self):
        def refusing(iri):
            return None

        rules = StarRuleSet(WITH_IMPORT, entailment=StarEntailment(imports_loader=refusing, ignore_imports=True))
        with pytest.raises(ExecutionError):
            rules.apply_rules(_graph(), entailment=StarEntailment(imports_loader=refusing, ignore_imports=False))
        assert len(rules.apply_rules(_graph(), entailment=StarEntailment(imports_loader=_loader, ignore_imports=False))) == 2
        assert rules.entailment.imports_loader is refusing and rules.entailment.ignore_imports is True

    def test_an_unknown_keyword_is_a_type_error(self):
        rules = StarRuleSet(ANC)
        for call in (
            lambda: rules.apply_rules(_graph(), bogus=1),
            lambda: rules.query("?x ex:anc ?y", _graph(), bogus=1),
            lambda: rules.materialize(_graph(), bogus=1),
            lambda: rules.plan(bogus=1),
        ):
            with pytest.raises(TypeError):
                call()


class TestBoundGraph:
    def test_a_bound_graph_is_used_when_a_call_gives_none(self):
        rules = StarRuleSet(ANC, data_graph=_graph())
        assert len(rules.apply_rules()) == 1
        assert len(rules.query("?x ex:anc ?y")) == 1
        assert rules.materialize().query("?x ex:anc ?y")

    def test_a_call_graph_overrides_the_bound_one_for_that_call_only(self):
        bound = _graph("ex:a ex:parent ex:b .")
        other = _graph("ex:c ex:parent ex:d . ex:e ex:parent ex:f .")
        rules = StarRuleSet(ANC, data_graph=bound)
        assert len(rules.apply_rules(other)) == 2
        assert len(rules.query("?x ex:anc ?y", other)) == 2
        assert len(rules.apply_rules()) == 1 and rules.data_graph is bound

    def test_the_bound_graph_is_held_by_reference(self):
        graph = _graph("ex:a ex:parent ex:b .")
        rules = StarRuleSet(ANC, data_graph=graph)
        assert len(rules.apply_rules()) == 1
        graph.parse(data=f"@prefix ex: <{EX}> . ex:b ex:parent ex:c .", format="turtle")
        assert len(rules.apply_rules()) == 2

    def test_no_graph_anywhere_is_a_type_error(self):
        rules = StarRuleSet(ANC)
        for call in (lambda: rules.apply_rules(), lambda: rules.query("?x ex:anc ?y"), lambda: rules.materialize()):
            with pytest.raises(TypeError, match="needs a graph"):
                call()


class TestQueryArgumentOrder:
    def test_the_goal_comes_first_and_the_graph_second(self):
        rules = StarRuleSet(ANC)
        rows = rules.query("?x ex:anc ex:b", _graph())
        assert [row.x for row in rows] == [ox.NamedNode(EX + "a")]

    def test_the_old_order_is_not_understood(self):
        rules = StarRuleSet(ANC)
        with pytest.raises(Exception):
            rules.query(_graph(), "?x ex:anc ex:b")


class TestShow:
    def test_to_dict_and_to_json_show_the_options_as_bound(self):
        rules = StarRuleSet(ANC, entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=_loader, ignore_imports=True), data_graph=_graph())
        shown = rules.to_dict()
        assert shown["entailment"]["regimes"] == [str(ENTAILMENT.RDFS.value if hasattr(ENTAILMENT.RDFS, "value") else ENTAILMENT.RDFS)]
        assert shown["entailment"]["imports_loader"] == "_loader"
        assert shown["entailment"]["ignore_imports"] is True
        assert shown["data_graph"]["triples"] == 1
        assert json.loads(rules.to_json()) == shown

    def test_unset_options_are_null_and_what_was_shown_before_is_still_shown(self):
        shown = StarRuleSet(ANC).to_dict()
        assert shown["data_graph"] is None
        assert shown["entailment"] == {
            "regimes": [], "ont_graph": None, "engine": "hermit", "timeout": None, "cache": "auto", "imports_loader": None, "ignore_imports": None,
            "follow_imports": None,
        }
        assert list(shown) == ["text", "base", "prefixes", "entailment", "data_graph"]
        query_only = {"initBindings", "custom_functions", "custom_aggregate_functions"}
        assert set(shown) == set(StarQuery("SELECT * WHERE { ?s ?p ?o }").to_dict()) - query_only

    def test_a_rule_set_decoded_from_its_tree_carries_no_option(self):
        graph, root = srl._ruleset_to_tree(StarRuleSet(ANC, entailment=ENTAILMENT.RDFS, data_graph=_graph()))
        decoded = srl._tree_to_ruleset(graph, root)
        assert decoded.entailment.regimes == frozenset() and decoded.data_graph is None and decoded == StarRuleSet(ANC)


class TestDatasetInput:
    """A dataset is read as a query reads it: the union of its graphs when it is ``default_union``, else its default graph; either way
    the rules derive one graph."""

    RULES = "PREFIX ex: <http://example.org/> RULE { ?c ex:childOf ?p } WHERE { ?p ex:parentOf ?c }"
    DATA = "@prefix ex: <http://example.org/> . ex:alice ex:parentOf ex:bob . ex:fam { ex:bob ex:parentOf ex:carol }"

    def _dataset(self, default_union):
        from starlayer.graph import StarDataset

        ds = StarDataset(default_union=default_union)
        ds.parse(data=self.DATA, format="trig")
        return ds

    def test_a_default_union_dataset_is_read_as_the_union_of_its_graphs(self):
        ruleset = StarRuleSet(self.RULES)
        assert len(ruleset.apply_rules(self._dataset(True))) == 2
        assert len(ruleset.query(goal="?c ex:childOf ?p", data_graph=self._dataset(True))) == 2

    def test_a_dataset_without_default_union_is_read_as_its_default_graph(self):
        ruleset = StarRuleSet(self.RULES)
        assert len(ruleset.apply_rules(self._dataset(False))) == 1
        assert len(ruleset.query(goal="?c ex:childOf ?p", data_graph=self._dataset(False))) == 1


KIN = P + "RULE { ?x ex:kin ?y } WHERE { ?x ex:parent ?y }"


def _predicates(rules, graph=None) -> set[str]:
    return {t[1].value for t in rules.apply_rules(graph if graph is not None else _graph())}


def _normalised(text: str, base: str | None = None) -> str:
    """The text written again from its ``sqe:RuleSet`` tree: no comments or layout, relative IRIs made absolute."""
    return tree_to_sparql(*sparql_to_tree(text, base=base))


class TestText:
    def test_the_normalised_text_reads_back_as_an_equal_rule_set(self):
        rules = StarRuleSet(f"BASE <{EX}>\n" + P + "DATA { ex:a ex:parent ex:b . }\nRULE { ?x ex:anc ?y } WHERE { ?x ex:parent ?y FILTER(?x != ?y) }")
        again = StarRuleSet(_normalised(rules.text))
        assert again == rules and again.data and _normalised(again.text) == _normalised(rules.text)

    def test_a_triple_term_in_data_survives_the_round_trip(self):
        rules = StarRuleSet(P + "DATA { ex:a ex:says <<( ex:b ex:p 1 )>> . }\nRULE { ?x ex:anc ?y } WHERE { ?x ex:parent ?y }")
        assert StarRuleSet(_normalised(rules.text)) == rules

    def test_imports_survive_the_round_trip(self):
        rules = StarRuleSet(WITH_IMPORT)
        again = StarRuleSet(_normalised(rules.text))
        assert again == rules and again.imports == [ox.NamedNode(LIB)]

    def test_a_relative_iri_is_written_absolute(self):
        rules = StarRuleSet("RULE { ?x <p> ?y } WHERE { ?x <q> ?y }", base=EX)
        assert StarRuleSet(_normalised(rules.text, EX)) == rules

    def test_a_rule_set_made_by_hand_has_text(self):
        made = StarRuleSet._of(StarRuleSet(ANC).rules, prefixes={"ex": EX})
        assert StarRuleSet(made.text) == made and made.text.startswith("PREFIX ex:")

    def test_a_rule_set_decoded_from_its_tree_has_the_rules_as_text(self):
        graph, root = srl._ruleset_to_tree(StarRuleSet(ANC))
        decoded = srl._tree_to_ruleset(graph, root)
        assert decoded.to_dict()["text"] == decoded.text and StarRuleSet(decoded.text) == decoded

    def test_text_is_the_text_as_given(self):
        given = f"# a comment\nBASE <{EX}>\n" + P + "RULE { ?x <anc> ?y } WHERE { ?x ex:parent ?y }"
        rules = StarRuleSet(given)
        assert rules.text == given and _normalised(given) != given
        assert StarRuleSet(_normalised(given)) == rules
        assert rules.copy().text == given and rules.copy(ANC).text == ANC
        assert rules.to_dict()["text"] == given

    def test_text_and_base_are_read_only(self):
        rules = StarRuleSet(ANC, base=EX)
        for name in ("text", "base"):
            with pytest.raises(AttributeError, match="copy"):
                setattr(rules, name, "x")
        assert rules.base == EX and "anc" in rules.text and rules.text == ANC

    def test_copy_with_new_text_derives_what_the_new_text_says(self):
        rules = StarRuleSet(ANC)
        assert _predicates(rules) == {EX + "anc"}
        assert _predicates(rules.copy(KIN)) == {EX + "kin"}
        assert _predicates(rules) == {EX + "anc"}  # the original is unchanged

    def test_the_base_of_the_rule_set_is_used_for_the_new_text(self):
        relative = "RULE { ?x <p> ?y } WHERE { ?x <q> ?y }"
        assert StarRuleSet(ANC, base=EX).copy(relative) == StarRuleSet(relative, base=EX)

    def test_copy_text_with_a_syntax_error_raises_and_changes_nothing(self):
        rules = StarRuleSet(ANC)
        with pytest.raises(FormatError) as raised:
            rules.copy("RULE { ?x")
        assert raised.value.kind == "srl" and _predicates(rules) == {EX + "anc"}

    def test_imports_in_the_new_text_are_resolved_with_the_bound_loader(self):
        rules = StarRuleSet(SEEN, entailment=StarEntailment(imports_loader=_loader)).copy(WITH_IMPORT)
        assert rules.is_resolved and len(rules.rules) == 2
        assert EX + "known" in _predicates(rules)


class TestAssignment:
    def test_entailment_is_checked_as_the_constructor_checks_it(self):
        rules = StarRuleSet(ANC)
        rules.entailment = ENTAILMENT.RDFS
        assert rules.entailment == StarEntailment(ENTAILMENT.RDFS)
        with pytest.raises(Exception) as raised:
            StarRuleSet(ANC, entailment=42)
        with pytest.raises(type(raised.value)):
            rules.entailment = 42
        assert rules.entailment == StarEntailment(ENTAILMENT.RDFS)

    def test_init_ns_and_data_graph_are_checked_on_assignment(self):
        rules = StarRuleSet(ANC)
        with pytest.raises(TypeError, match="prefixes"):
            rules.prefixes = 5
        with pytest.raises(TypeError, match="prefixes"):
            rules.prefixes = {1: EX}
        with pytest.raises(TypeError, match="data_graph"):
            rules.data_graph = "not a graph"
        graph = _graph()
        rules.data_graph, rules.prefixes = graph, {"ex": EX}
        assert rules.data_graph is graph and rules.prefixes == {"ex": EX}
        rules.data_graph = None

    def test_the_same_checks_run_at_construction(self):
        with pytest.raises(TypeError, match="prefixes"):
            StarRuleSet(ANC, prefixes=5)
        with pytest.raises(TypeError, match="data_graph"):
            StarRuleSet(ANC, data_graph="not a graph")

    @pytest.mark.parametrize("name", ["rules", "data", "imports", "entailmnet", "base_graph"])
    def test_any_other_name_is_an_attribute_error_that_lists_the_settable_ones(self, name):
        rules = StarRuleSet(ANC)
        with pytest.raises(AttributeError, match=r"prefixes.*entailment.*data_graph"):
            setattr(rules, name, 1)
        assert not hasattr(rules, "entailmnet")


class TestCopy:
    def test_every_parameter_is_carried_and_replaceable_by_name(self):
        graph, ns = _graph(), {"ex": EX}
        mine = StarEntailment(ENTAILMENT.RDFS)
        rules = StarRuleSet(ANC, base=EX, prefixes=ns, entailment=mine, data_graph=graph)
        same = rules.copy()
        assert same == rules and same.text == rules.text == ANC
        assert (same.base, dict(same.prefixes), same.entailment, same.data_graph) == (EX, ns, mine, graph)
        changed = rules.copy(base="http://other/", prefixes={"o": "http://o/"}, entailment=None, data_graph=None)
        assert (changed.base, dict(changed.prefixes), changed.entailment.regimes, changed.data_graph) == ("http://other/", {"o": "http://o/", "ex": EX}, frozenset(), None)

    def test_the_mapping_is_copied_and_the_graph_shared(self):
        graph, ns = _graph(), {"ex": EX}
        rules = StarRuleSet(ANC, prefixes=ns, data_graph=graph)
        copied = rules.copy()
        assert copied.prefixes == ns and copied.prefixes is not ns and copied.data_graph is graph
        copied.prefixes["more"] = "http://m/"
        assert rules.prefixes == {"ex": EX}

    def test_an_unknown_name_is_a_type_error(self):
        with pytest.raises(TypeError, match="rules"):
            StarRuleSet(ANC).copy(rules=[])

    def test_the_copy_resolves_its_own_prefixes(self):
        undeclared = "RULE { ?x ex:anc ?y } WHERE { ?x ex:parent ?y }"
        rules = StarRuleSet(undeclared, prefixes={"ex": EX})
        assert _predicates(rules.copy(), _bound(EX, bind=False, predicate="parent")) == {EX + "anc"}
        other = StarRuleSet(undeclared.replace("anc", "anc"), prefixes={"ex": "http://other/"})
        assert {t[1].value for t in other.copy().apply_rules(_bound("http://other/", bind=False, predicate="parent"))} == {"http://other/anc"}
        assert _predicates(rules) == {EX + "anc"}

    def test_copy_is_the_copy_protocol(self):
        import copy

        rules = StarRuleSet(ANC, base=EX)
        assert copy.copy(rules) == rules and copy.copy(rules) is not rules


class TestRepr:
    def test_the_start_of_the_text_the_rule_count_and_the_names_of_the_parameters_set(self):
        text = "PREFIX ex: <http://example.org/> RULE { ?c ex:childOf ?p } WHERE { ?p ex:parentOf ?c }"
        rules = StarRuleSet(text, base=EX, prefixes={"other": EX})  # a set that is more than the text's own PREFIX lines is named
        assert repr(rules) == "StarRuleSet('PREFIX ex: <http://example.org/> RULE { ?c ex:childOf ?p } W...', 1 rule, base, prefixes)"

    def test_a_short_text_is_whole_and_rules_are_counted(self):
        two = P + "RULE { ?x ex:a ?y } WHERE { ?x ex:b ?y }\nRULE { ?x ex:c ?y } WHERE { ?x ex:d ?y }"
        assert repr(StarRuleSet(two)).endswith("...', 2 rules)")
        assert repr(StarRuleSet("")) == "StarRuleSet('', 0 rules)"

    def test_the_names_of_entailment_and_data_graph_when_set_and_no_graph_content(self):
        shown = repr(StarRuleSet(ANC, entailment=ENTAILMENT.RDFS, data_graph=_graph()))
        assert shown.endswith("1 rule, entailment, data_graph)") and "parent" not in shown.split("1 rule")[1]


UNDECLARED = "RULE { ?c ex:childOf ?p } WHERE { ?p ex:parentOf ?c }"
PARENTS = "ex:a ex:parentOf ex:b ."


def _bound(namespace: str, *, bind: bool = True, predicate: str = "parentOf", bound_to: str | None = None) -> StarGraph:
    """A graph with one triple in ``namespace``, declaring ``ex:`` as ``bound_to`` (default ``namespace``)."""
    g = StarGraph()
    if bind:
        g.bind("ex", bound_to or namespace)
    g.add((ox.NamedNode(namespace + "a"), ox.NamedNode(namespace + predicate), ox.NamedNode(namespace + "b")))
    return g


class TestPrefixesResolvedWhenMade:
    def test_an_undeclared_prefix_nothing_supplies_is_an_error_when_the_rule_set_is_made(self):
        with pytest.raises(FormatError, match="undeclared prefix 'ex'") as raised:
            StarRuleSet(UNDECLARED)
        assert raised.value.kind == "srl"
        with pytest.raises(FormatError, match="undeclared prefix 'ex'"):
            StarRuleSet(UNDECLARED, data_graph=StarGraph())

    def test_other_syntax_errors_still_raise_when_it_is_made(self):
        with pytest.raises(FormatError) as raised:
            StarRuleSet("RULE { ?c ex:childOf ?p } WHERE { ?p ex:parentOf ?c ")
        assert raised.value.kind == "srl" and "undeclared" not in str(raised.value)
        with pytest.raises(FormatError):
            StarRuleSet(UNDECLARED + " junk")

    def test_the_bound_graphs_prefixes_resolve_it_and_only_the_used_ones_are_kept(self):
        g = _bound(EX)
        g.bind("unused", "http://unused.example/")
        rules = StarRuleSet(UNDECLARED, data_graph=g)
        assert rules.found_prefixes == {"ex": EX}
        assert {t[1].value for t in rules.apply_rules()} == {EX + "childOf"}
        assert _count(rules.query("?c ex:childOf ?p")) == 1

    def test_the_prefixes_are_fixed_when_the_graph_changes_later(self):
        g = _bound(EX)
        rules = StarRuleSet(UNDECLARED, data_graph=g)
        g.bind("ex", "http://changed/")
        assert rules.found_prefixes == {"ex": EX}
        assert {t[1].value for t in rules.apply_rules(_bound(EX))} == {EX + "childOf"}

    def test_a_graph_given_to_a_run_supplies_data_and_no_prefixes(self):
        rules = StarRuleSet(UNDECLARED, prefixes={"ex": "http://one/"})
        assert {t[1].value for t in rules.apply_rules(_bound("http://one/", bound_to="http://other/"))} == {"http://one/childOf"}

    def test_init_ns_comes_before_the_graph(self):
        rules = StarRuleSet(UNDECLARED, prefixes={"ex": "http://bound/"}, data_graph=_bound("http://graph/"))
        assert rules.found_prefixes == {}  # the given prefixes are not in it
        assert {t[1].value for t in rules.apply_rules(_bound("http://bound/", bound_to="http://graph/"))} == {"http://bound/childOf"}

    def test_a_prefix_line_in_the_text_comes_before_init_ns_and_the_graph(self):
        text = "PREFIX ex: <http://text/>\n" + UNDECLARED + "\nRULE { ?c ey:kin ?p } WHERE { ?p ey:parentOf ?c }"
        rules = StarRuleSet(text, prefixes={"ex": "http://bound/", "ey": "http://bound-y/"}, data_graph=_bound("http://graph/"))
        graph = _bound("http://text/", bound_to="http://graph/")
        graph.add((ox.NamedNode("http://bound-y/a"), ox.NamedNode("http://bound-y/parentOf"), ox.NamedNode("http://bound-y/b")))
        assert {t[1].value for t in rules.apply_rules(graph)} == {"http://text/childOf", "http://bound-y/kin"}

    def test_the_default_prefixes_come_last(self):
        from starlayer.graph import DEFAULT_PREFIX_SET

        DEFAULT_PREFIX_SET.bind("ex", EX)
        try:
            rules = StarRuleSet(UNDECLARED)
        finally:
            DEFAULT_PREFIX_SET.clear()
        assert rules.found_prefixes == {"ex": EX}
        assert {t[1].value for t in rules.apply_rules(_bound(EX))} == {EX + "childOf"}

    def test_a_copy_keeps_what_the_original_found(self):
        g = _bound(EX)
        rules = StarRuleSet(UNDECLARED, data_graph=g)
        g.bind("ex", "http://changed/")
        assert rules.copy().prefixes == {"ex": EX}  # the copy holds what the original wrote, so it looks nothing up

    def test_the_goal_follows_the_same_order(self):
        rules = StarRuleSet("PREFIX ex: <http://text/>\n" + UNDECLARED)
        graph = _bound("http://text/")
        assert len(list(rules.query("?c ex:childOf ?p", graph))) == 1
        # the rule set's own line comes before prefixes and the graph, for the goal as for the rules
        assert len(list(rules.query("?c ex:childOf ?p", _bound("http://graph/"), prefixes={"ex": "http://call/"}))) == 0
        assert len(list(rules.query("?c ex:childOf ?p", _bound("http://text/"), prefixes={"ex": "http://call/"}))) == 1

    def test_an_imported_text_is_still_strict_about_its_prefixes(self):
        loader = StarEntailment(imports_loader=lambda iri: "RULE { ?x ez:p ?y } WHERE { ?x ez:q ?y }")
        with pytest.raises(FormatError, match="not a valid rule set"):
            StarRuleSet(f"IMPORTS <{LIB}>\n" + ANC, entailment=loader)

    def test_a_per_call_init_ns_is_checked(self):
        with pytest.raises(TypeError, match="prefixes"):
            StarRuleSet(ANC).apply_rules(_graph(), prefixes=5)

    def test_to_dict_lists_base_and_init_ns(self):
        shown = StarRuleSet(ANC, base=EX, prefixes={"ex": EX}).to_dict()
        assert shown["base"] == EX and shown["prefixes"] == {"ex": EX}
        assert StarRuleSet(ANC).to_dict()["prefixes"] == {"ex": EX}  # the text's own PREFIX line, added to the rule set's set
