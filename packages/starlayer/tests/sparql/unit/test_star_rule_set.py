"""``StarRuleSet`` - the one way into SRL rules: the text is parsed when the object is made and the options of a run (entailment,
imports loader, ignore_imports, graph) are bound once, as ``StarQuery`` binds a query's, and overridden for one call by a keyword."""

from __future__ import annotations

import json

import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError, FormatError
from starlayer.graph import ENTAILMENT, StarLayerGraph
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.sparql import StarRuleSet, srl

EX = "http://example.org/"
P = f"PREFIX ex: <{EX}>\n"
ANC = P + "RULE { ?x ex:anc ?y } WHERE { ?x ex:parent ?y }"
SEEN = P + "RULE { ?x ex:seen true } WHERE { ?x a ex:Animal }"
LIB = EX + "lib.srl"
LIB_TEXT = P + "RULE { ?x ex:anc ?y } WHERE { ?x ex:parent ?y }"
WITH_IMPORT = f"IMPORTS <{LIB}>\n" + P + "RULE { ?x ex:known ?y } WHERE { ?x ex:anc ?y }"


def _graph(data: str = "ex:a ex:parent ex:b .") -> StarLayerGraph:
    g = StarLayerGraph()
    g.parse(data=f"@prefix ex: <{EX}> . " + data, format="turtle")
    return g


def _animals() -> StarLayerGraph:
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
            unbound_head.infer(_graph())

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
        rules.infer(_graph())
        assert calls == [LIB]  # run time reads nothing again

    def test_imports_stay_unresolved_without_a_loader_and_running_refuses_them(self):
        rules = StarRuleSet(WITH_IMPORT)
        assert not rules.is_resolved
        with pytest.raises(ExecutionError) as raised:
            rules.infer(_graph())
        assert raised.value.kind == "import"

    def test_ignore_imports_at_construction_resolves_nothing_even_with_a_loader(self):
        def loader(iri):
            raise AssertionError("must not be read")

        rules = StarRuleSet(WITH_IMPORT, entailment=StarEntailment(imports_loader=loader, ignore_imports=True))
        assert not rules.is_resolved
        assert rules.infer(_graph()) is not None  # and every run leaves the imports out too


class TestBoundOptionsAreUsed:
    def test_entailment_bound_at_construction_is_applied_by_infer_query_and_materialize(self):
        plain = StarRuleSet(SEEN)
        bound = StarRuleSet(SEEN, entailment=ENTAILMENT.RDFS)
        base = _animals()
        assert len(plain.infer(base)) == 0 and len(bound.infer(base)) == 1
        assert len(plain.query("ex:rex ex:seen ?v", base)) == 0 and len(bound.query("ex:rex ex:seen ?v", base)) == 1
        assert not plain.materialize(base).query("ex:rex ex:seen ?v") and bound.materialize(base).query("ex:rex ex:seen ?v")

    def test_a_call_object_that_turns_ignore_imports_off_brings_its_own_loader(self):
        # ignore_imports=True kept them out of the construction-time resolution; a call's object replaces the bound one as a whole,
        # so the loader that resolves them for the call is the call object's
        rules = StarRuleSet(WITH_IMPORT, entailment=StarEntailment(imports_loader=_loader, ignore_imports=True))
        assert len(rules.infer(_graph())) == 0  # the bound ignore_imports: the document's own rule alone, which needs ex:anc
        on = StarEntailment(imports_loader=_loader, ignore_imports=False)
        assert len(rules.infer(_graph(), entailment=on)) == 2
        assert len(rules.query("?x ex:known ?y", _graph(), entailment=on)) == 1
        assert len(rules.plan(entailment=on).strata) >= 1
        with pytest.raises(ExecutionError):  # no loader on the call's object: the bound loader is not borrowed
            rules.infer(_graph(), entailment=StarEntailment(ignore_imports=False))

    def test_a_bound_ignore_imports_applies_to_every_method(self):
        rules = StarRuleSet(WITH_IMPORT, entailment=StarEntailment(ignore_imports=True))
        assert len(rules.infer(_graph())) == 0
        assert len(rules.query("?x ex:known ?y", _graph())) == 0
        assert len(rules.materialize(_graph()).inferred) == 0
        assert len(rules.plan().strata) == 1


class TestOverridesWinForOneCall:
    def test_a_call_entailment_wins_and_leaves_the_bound_value(self):
        rules = StarRuleSet(SEEN)
        base = _animals()
        assert len(rules.infer(base)) == 0
        assert len(rules.infer(base, entailment=ENTAILMENT.RDFS)) == 1
        assert rules.entailment.regimes == frozenset()
        assert len(rules.query("ex:rex ex:seen ?v", base, entailment=ENTAILMENT.RDFS)) == 1
        assert rules.materialize(base, entailment=ENTAILMENT.RDFS).query("ex:rex ex:seen ?v")
        assert len(rules.infer(base)) == 0

    def test_entailment_none_switches_a_bound_entailment_off_for_one_call(self):
        rules = StarRuleSet(SEEN, entailment=ENTAILMENT.RDFS)
        base = _animals()
        assert len(rules.infer(base)) == 1
        assert len(rules.infer(base, entailment=None)) == 0
        assert len(rules.query("ex:rex ex:seen ?v", base, entailment=None)) == 0
        assert not rules.materialize(base, entailment=None).query("ex:rex ex:seen ?v")
        assert rules.entailment.regimes == StarEntailment(ENTAILMENT.RDFS).regimes
        assert len(rules.infer(base)) == 1  # bound again on the next call

    def test_a_call_loader_wins_over_the_bound_one(self):
        def refusing(iri):
            return None

        rules = StarRuleSet(WITH_IMPORT, entailment=StarEntailment(imports_loader=refusing, ignore_imports=True))
        with pytest.raises(ExecutionError):
            rules.infer(_graph(), entailment=StarEntailment(imports_loader=refusing, ignore_imports=False))
        assert len(rules.infer(_graph(), entailment=StarEntailment(imports_loader=_loader, ignore_imports=False))) == 2
        assert rules.entailment.imports_loader is refusing and rules.entailment.ignore_imports is True

    def test_an_unknown_keyword_is_a_type_error(self):
        rules = StarRuleSet(ANC)
        for call in (
            lambda: rules.infer(_graph(), bogus=1),
            lambda: rules.query("?x ex:anc ?y", _graph(), bogus=1),
            lambda: rules.materialize(_graph(), bogus=1),
            lambda: rules.plan(bogus=1),
        ):
            with pytest.raises(TypeError):
                call()


class TestBoundGraph:
    def test_a_bound_graph_is_used_when_a_call_gives_none(self):
        rules = StarRuleSet(ANC, data_graph=_graph())
        assert len(rules.infer()) == 1
        assert len(rules.query("?x ex:anc ?y")) == 1
        assert rules.materialize().query("?x ex:anc ?y")

    def test_a_call_graph_overrides_the_bound_one_for_that_call_only(self):
        bound = _graph("ex:a ex:parent ex:b .")
        other = _graph("ex:c ex:parent ex:d . ex:e ex:parent ex:f .")
        rules = StarRuleSet(ANC, data_graph=bound)
        assert len(rules.infer(other)) == 2
        assert len(rules.query("?x ex:anc ?y", other)) == 2
        assert len(rules.infer()) == 1 and rules.data_graph is bound

    def test_the_bound_graph_is_held_by_reference(self):
        graph = _graph("ex:a ex:parent ex:b .")
        rules = StarRuleSet(ANC, data_graph=graph)
        assert len(rules.infer()) == 1
        graph.parse(data=f"@prefix ex: <{EX}> . ex:b ex:parent ex:c .", format="turtle")
        assert len(rules.infer()) == 2

    def test_no_graph_anywhere_is_a_type_error(self):
        rules = StarRuleSet(ANC)
        for call in (lambda: rules.infer(), lambda: rules.query("?x ex:anc ?y"), lambda: rules.materialize()):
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
        }
        assert {"imports", "rules", "data"} <= set(shown)
        assert shown["rules"][0]["text"].startswith("RULE")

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
        from starlayer.graph import StarLayerDataset

        ds = StarLayerDataset(default_union=default_union)
        ds.parse(data=self.DATA, format="trig")
        return ds

    def test_a_default_union_dataset_is_read_as_the_union_of_its_graphs(self):
        ruleset = StarRuleSet(self.RULES)
        assert len(ruleset.infer(self._dataset(True))) == 2
        assert len(ruleset.query(goal="?c ex:childOf ?p", data_graph=self._dataset(True))) == 2

    def test_a_dataset_without_default_union_is_read_as_its_default_graph(self):
        ruleset = StarRuleSet(self.RULES)
        assert len(ruleset.infer(self._dataset(False))) == 1
        assert len(ruleset.query(goal="?c ex:childOf ?p", data_graph=self._dataset(False))) == 1


KIN = P + "RULE { ?x ex:kin ?y } WHERE { ?x ex:parent ?y }"


def _predicates(rules, graph=None) -> set[str]:
    return {t[1].value for t in rules.infer(graph if graph is not None else _graph())}


class TestText:
    def test_the_text_reads_back_as_an_equal_rule_set(self):
        rules = StarRuleSet(f"BASE <{EX}>\n" + P + "DATA { ex:a ex:parent ex:b . }\nRULE { ?x ex:anc ?y } WHERE { ?x ex:parent ?y FILTER(?x != ?y) }")
        again = StarRuleSet(rules.text)
        assert again == rules and again.prefixes == rules.prefixes and again.data and again.text == rules.text

    def test_a_triple_term_in_data_survives_the_round_trip(self):
        rules = StarRuleSet(P + "DATA { ex:a ex:says <<( ex:b ex:p 1 )>> . }\nRULE { ?x ex:anc ?y } WHERE { ?x ex:parent ?y }")
        assert StarRuleSet(rules.text) == rules

    def test_imports_and_prefixes_survive_the_round_trip(self):
        rules = StarRuleSet(WITH_IMPORT)
        again = StarRuleSet(rules.text)
        assert again == rules and again.imports == [ox.NamedNode(LIB)] and again.prefixes == {"ex": EX}

    def test_a_relative_iri_is_written_absolute(self):
        rules = StarRuleSet("RULE { ?x <p> ?y } WHERE { ?x <q> ?y }", base=EX)
        assert StarRuleSet(rules.text) == rules

    def test_a_rule_set_made_by_hand_has_text(self):
        made = StarRuleSet._of(StarRuleSet(ANC).rules)
        assert StarRuleSet(made.text) == made

    def test_new_text_changes_what_infer_derives(self):
        rules = StarRuleSet(ANC)
        assert _predicates(rules) == {EX + "anc"}
        rules.text = KIN
        assert _predicates(rules) == {EX + "kin"} and len(rules.rules) == 1

    def test_a_bound_graph_is_still_used_afterwards(self):
        rules = StarRuleSet(ANC, data_graph=_graph())
        rules.text = KIN
        assert {t[1].value for t in rules.infer()} == {EX + "kin"}

    def test_the_bound_options_are_untouched(self):
        graph = _graph()
        rules = StarRuleSet(ANC, data_graph=graph, entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=_loader))
        rules.text = SEEN
        assert rules.data_graph is graph and rules.entailment.imports_loader is _loader and rules.entailment.regimes == StarEntailment(ENTAILMENT.RDFS).regimes

    def test_a_syntax_error_leaves_the_old_rules(self):
        rules = StarRuleSet(ANC)
        before_rules, before = list(rules.rules), _predicates(rules)
        with pytest.raises(FormatError) as raised:
            rules.text = "RULE { ?x"
        assert raised.value.kind == "srl"
        assert rules.rules == before_rules and _predicates(rules) == before and rules.prefixes == {"ex": EX}

    def test_an_import_error_from_the_loader_leaves_the_old_rules(self):
        rules = StarRuleSet(ANC, entailment=StarEntailment(imports_loader=lambda iri: None))
        before_rules, before = list(rules.rules), _predicates(rules)
        with pytest.raises(ExecutionError) as raised:
            rules.text = WITH_IMPORT
        assert raised.value.kind == "import"
        assert rules.rules == before_rules and _predicates(rules) == before and rules.imports == []

    def test_imports_in_the_new_text_are_resolved_with_the_bound_loader(self):
        rules = StarRuleSet(SEEN, entailment=StarEntailment(imports_loader=_loader))
        rules.text = WITH_IMPORT
        assert rules.is_resolved and len(rules.rules) == 2
        assert EX + "known" in _predicates(rules)

    def test_ignore_imports_bound_skips_them(self):
        rules = StarRuleSet(SEEN, entailment=StarEntailment(imports_loader=_loader, ignore_imports=True))
        rules.text = WITH_IMPORT
        assert rules.imports == [ox.NamedNode(LIB)] and len(rules.rules) == 1

    def test_the_old_text_is_not_retained(self):
        rules = StarRuleSet(ANC)
        rules.text = SEEN
        assert "anc" not in rules.text
        assert not [name for name, value in vars(rules).items() if isinstance(value, str) and name not in ("engine", "cache")]

    def test_the_base_of_the_constructor_is_used_for_new_text(self):
        relative = "RULE { ?x <p> ?y } WHERE { ?x <q> ?y }"
        rules = StarRuleSet(ANC, base=EX)
        rules.text = relative
        assert rules == StarRuleSet(relative, base=EX)

    @pytest.mark.parametrize("value", [None, b"RULE", 5])
    def test_a_non_string_is_a_type_error(self, value):
        rules = StarRuleSet(ANC)
        with pytest.raises(TypeError):
            rules.text = value
        assert len(rules.rules) == 1
