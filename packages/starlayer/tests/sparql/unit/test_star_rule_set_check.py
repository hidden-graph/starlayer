"""``StarRuleSet`` as symmetrical with ``StarQuery``: ``check()``, a keyword-only ``base``, the ``**overrides`` of every call, ``help()`` and
the keys of ``to_dict()``."""

from __future__ import annotations

import json

import pyoxigraph as ox
import pytest
from starlayer.graph import ENTAILMENT, StarGraph
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.sparql import QueryCheck, StarQuery, StarRuleSet, srl
from starlayer.sparql.sqe.vocab import SQE

EX = "http://example.org/"
P = f"PREFIX ex: <{EX}>\n"
ANC = P + "RULE { ?x ex:anc ?y } WHERE { ?x ex:parent ?y }"
UNDECLARED = "RULE { ?x ex:anc ?y } WHERE { ?x ex:parent ?y }"
LIB = EX + "lib.srl"
WITH_IMPORT = f"IMPORTS <{LIB}>\n" + P + "RULE { ?x ex:known ?y } WHERE { ?x ex:anc ?y }"


def _graph(namespace: str = EX, *, predicate: str = "parent", bind: bool = True) -> StarGraph:
    g = StarGraph()
    if bind:
        g.bind("ex", namespace)
    g.add((ox.NamedNode(namespace + "a"), ox.NamedNode(namespace + predicate), ox.NamedNode(namespace + "b")))
    return g


def _kinds(check: QueryCheck) -> list[tuple[str, str]]:
    return [(p.kind, p.severity) for p in check.problems]


class TestCheck:
    def test_a_valid_rule_set_has_no_problem(self):
        result = StarRuleSet(ANC).check()
        assert isinstance(result, QueryCheck) and result.form == "RULES" and result.ok and result.problems == ()

    def test_an_unbound_head_variable_is_an_error_and_the_rule_set_still_loads(self):
        rules = StarRuleSet(P + "RULE { ?x ex:p ?z } WHERE { ?x ex:q ?y }")
        result = rules.check()
        assert not result.ok and _kinds(result) == [("srl", "error")] and "unbound_head_variable" in result.errors[0].message

    def test_a_cycle_through_not_cannot_be_ordered(self):
        rules = StarRuleSet(P + "RULE { ?x ex:a ?y } WHERE { ?x ex:b ?y NOT { ?x ex:a ?y } }\nRULE { ?x ex:b ?y } WHERE { ?x ex:a ?y }")
        result = rules.check()
        assert not result.ok and _kinds(result) == [("plan", "error")] and "stratification" in result.errors[0].message
        with pytest.raises(Exception, match="stratification"):
            rules.plan()  # the same message plan() raises

    def test_an_undeclared_prefix_is_a_warning_without_prefixes_and_the_rest_is_still_checked(self):
        result = StarRuleSet(UNDECLARED + "\nRULE { ?x ex:p ?z } WHERE { ?x ex:q ?y }").check()
        assert _kinds(result) == [("prefix", "warning"), ("srl", "error")]
        assert (result.problems[0].line, result.problems[0].column) == (1, 11) and "'ex'" in result.problems[0].message

    def test_an_undeclared_prefix_is_an_error_when_prefixes_are_given_and_none_declares_it(self):
        rules = StarRuleSet(UNDECLARED)
        result = rules.check(_graph(bind=False))
        assert result.form is None and _kinds(result) == [("prefix", "error")]
        assert rules.check(initNs={"other": EX}).form is None

    def test_the_prefixes_of_the_graph_or_of_init_ns_declare_it(self):
        rules = StarRuleSet(UNDECLARED)
        assert rules.check(_graph()).problems == () and rules.check(initNs={"ex": EX}).problems == ()
        assert StarRuleSet(UNDECLARED, data_graph=_graph()).check().problems == ()  # the bound graph counts
        assert StarRuleSet(UNDECLARED, initNs={"ex": EX}).check(initNs={"zz": EX}).form is None  # a call's initNs replaces the bound one

    def test_an_unresolved_imports_is_a_warning(self):
        rules = StarRuleSet(WITH_IMPORT)
        result = rules.check()
        assert result.ok and _kinds(result) == [("imports", "warning")] and LIB in result.warnings[0].message

    def test_a_loader_resolves_imports_so_their_rules_are_checked_too(self):
        lib_with_a_problem = P + "RULE { ?x ex:p ?z } WHERE { ?x ex:q ?y }"
        rules = StarRuleSet(WITH_IMPORT)
        assert rules.check(entailment=StarEntailment(imports_loader=lambda iri: ANC)).problems == ()
        result = rules.check(entailment=StarEntailment(imports_loader=lambda iri: lib_with_a_problem))
        assert _kinds(result) == [("srl", "error")]
        assert _kinds(rules.check(entailment=StarEntailment(imports_loader=lambda iri: None))) == [("imports", "warning")]

    def test_a_loader_that_raises_is_a_warning_not_an_exception(self):
        def loader(iri):
            raise KeyError(iri)

        assert _kinds(StarRuleSet(WITH_IMPORT).check(entailment=StarEntailment(imports_loader=loader))) == [("imports", "warning")]

    def test_ignore_imports_leaves_them_out(self):
        assert StarRuleSet(WITH_IMPORT).check(entailment=StarEntailment(ignore_imports=True)).problems == ()

    def test_the_bound_entailment_object_is_used_unless_a_call_replaces_it(self):
        rules = StarRuleSet(WITH_IMPORT, entailment=StarEntailment(imports_loader=lambda iri: ANC, ignore_imports=True))
        assert rules.check().problems == ()
        assert _kinds(rules.check(entailment=None)) == [("imports", "warning")]

    def test_a_finding_of_the_shapes_is_reported(self, monkeypatch):
        real = srl._ruleset_to_tree

        def without_the_flag(rule_set, *args, **kwargs):  # a tree that the shapes find malformed, which the text of a rule set never gives
            tree, root = real(rule_set, *args, **kwargs)
            for triple in list(tree.triples((None, SQE["ruleEvalground"], None))):
                tree.remove(triple)
            return tree, root

        monkeypatch.setattr(srl, "_ruleset_to_tree", without_the_flag)
        result = StarRuleSet(ANC).check()
        assert _kinds(result) == [("shape", "error")] and "ruleEvalground" in result.errors[0].message

    def test_a_shape_finding_is_not_reported_twice(self):
        result = StarRuleSet(P + "RULE { ?x ex:p ?z } WHERE { ?x ex:q ?y }").check()  # the §4.2 shape and srl_semantic_checks say the same
        assert len(result.problems) == 1

    def test_check_does_not_run_the_rules(self):
        graph = _graph()
        before = len(graph)
        StarRuleSet(ANC, data_graph=graph).check()
        assert len(graph) == before

    def test_check_takes_the_same_options_as_the_runs_and_no_other(self):
        rules = StarRuleSet(ANC)
        assert rules.check(base=EX, initNs={"ex": EX}, entailment=ENTAILMENT.RDFS).ok
        with pytest.raises(TypeError, match="check.*custom_functions"):
            rules.check(custom_functions={})
        with pytest.raises(TypeError, match="initNs"):
            rules.check(initNs=5)

    def test_a_rule_set_made_by_hand_can_be_checked(self):
        assert StarRuleSet._of(StarRuleSet(ANC).rules).check().ok

    def test_the_result_is_data(self):
        result = StarRuleSet(UNDECLARED).check()
        assert json.loads(result.to_json())["problems"][0]["kind"] == "prefix" and result.to_dict()["form"] == "RULES"


class TestBaseIsKeywordOnly:
    def test_base_cannot_be_given_by_position(self):
        with pytest.raises(TypeError):
            StarRuleSet(ANC, EX)  # type: ignore[misc]

    def test_base_by_keyword_is_kept(self):
        assert StarRuleSet(ANC, base=EX).base == EX and StarQuery("ASK { ?s ?p ?o }", base=EX).base == EX


RELATIVE = "RULE { ?x <p> ?y } WHERE { ?x <q> ?y }"


class TestOverrides:
    def test_every_call_takes_the_same_overrides_and_no_other(self):
        rules = StarRuleSet(ANC, data_graph=_graph())
        for call in (
            lambda **o: rules.infer(**o),
            lambda **o: rules.query("?x ex:anc ?y", **o),
            lambda **o: rules.materialize(**o),
            lambda **o: rules.plan(**o),
            lambda **o: rules.check(**o),
        ):
            with pytest.raises(TypeError, match="unexpected option.*custom_functions"):
                call(custom_functions={})
            with pytest.raises(TypeError, match="unexpected option.*initBindings"):
                call(initBindings={})
            call(initNs={"ex": EX}, base=EX, entailment=None)  # all three are accepted

    def test_the_message_names_the_call(self):
        with pytest.raises(TypeError, match=r"StarRuleSet\.plan\(\)"):
            StarRuleSet(ANC).plan(nope=1)

    def test_a_base_replaces_the_bound_one_for_one_call(self):
        rules = StarRuleSet(RELATIVE, base=EX + "one/")
        assert {t[1].value for t in rules.infer(_graph(EX + "one/", predicate="q", bind=False))} == {EX + "one/p"}
        # the data is in another namespace: the relative IRIs of the rules are resolved with the call's base
        two = _graph(EX + "two/", predicate="q", bind=False)
        assert {t[1].value for t in rules.infer(two, base=EX + "two/")} == {EX + "two/p"}
        assert rules.base == EX + "one/" and len(rules.infer(two)) == 0

    def test_a_base_must_be_text(self):
        with pytest.raises(TypeError, match="base"):
            StarRuleSet(ANC).infer(_graph(), base=5)

    def test_init_ns_resolves_a_prefix_for_each_call(self):
        rules = StarRuleSet(UNDECLARED)
        bare = _graph(bind=False)
        assert len(rules.infer(bare, initNs={"ex": EX})) == 1
        assert rules.plan(initNs={"ex": EX}).strata
        assert len(rules.materialize(bare, initNs={"ex": EX}).inferred) == 1
        assert len(list(rules.query("?x ex:anc ?y", bare, initNs={"ex": EX}))) == 1

    def test_plan_takes_a_graph_for_its_prefixes(self):
        rules = StarRuleSet(UNDECLARED)
        assert rules.plan(_graph()).strata
        assert StarRuleSet(UNDECLARED, data_graph=_graph()).plan().strata

    def test_plan_entailment_resolves_imports(self):
        rules = StarRuleSet(WITH_IMPORT)
        with pytest.raises(Exception, match="not resolved"):
            rules.plan()
        assert len([r for s in rules.plan(entailment=StarEntailment(imports_loader=lambda iri: ANC)).strata for r in s.general]) == 2

    def test_schema_stays_on_infer_only(self):
        rules = StarRuleSet(ANC)
        with pytest.raises(TypeError, match="schema"):
            rules.query("?x ex:anc ?y", _graph(), schema=StarGraph())


class TestHelp:
    def test_the_class_has_help_like_the_others(self):
        h = StarRuleSet.help()
        names = {m.name.rsplit(".", 1)[-1] for m in h.members}
        assert h.name == "StarRuleSet" and h.summary
        assert {"check", "infer", "query", "materialize", "plan", "copy", "to_dict", "text", "entailment"} <= names
        assert "normal_text" not in names
        assert [m.name for m in h.members if m.summary.startswith("(no description")] == []
        assert h.to_json()["name"] == "StarRuleSet" and "StarRuleSet" in h.text

    def test_one_group_can_be_asked_for(self):
        assert {m.name.rsplit(".", 1)[-1] for m in StarRuleSet.help("As data").members} >= {"to_dict", "to_json"}

    def test_the_index_lists_it(self):
        import starlayer

        assert "StarRuleSet" in {m.name for m in starlayer.help_index().members}


class TestToDict:
    def test_the_keys_are_those_of_star_query_that_a_rule_set_has(self):
        shown = StarRuleSet(ANC, base=EX, initNs={"ex": EX}, entailment=ENTAILMENT.RDFS, data_graph=_graph()).to_dict()
        assert list(shown) == ["text", "base", "initNs", "entailment", "data_graph"]
        assert shown["text"] == ANC and shown["base"] == EX and shown["initNs"] == {"ex": EX} and shown["data_graph"] == {"type": "StarGraph", "triples": 1}
        assert list(shown) == [k for k in StarQuery("ASK { ?s ?p ?o }").to_dict() if k in shown]
        assert json.loads(StarRuleSet(ANC).to_json()) == StarRuleSet(ANC).to_dict()

    def test_rules_imports_and_data_are_attributes_not_keys(self):
        rules = StarRuleSet(WITH_IMPORT + "\nDATA { ex:a ex:p ex:b . }")
        assert not {"rules", "imports", "data"} & set(rules.to_dict())
        assert len(rules.rules) == 1 and rules.imports == [ox.NamedNode(LIB)] and len(rules.data) == 1
