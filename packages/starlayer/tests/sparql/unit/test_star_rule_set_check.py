"""``StarRuleSet`` as symmetrical with ``StarQuery``: ``check()``, a keyword-only ``base``, the ``**overrides`` of every call, ``help()`` and
the keys of ``to_dict()``."""

from __future__ import annotations

from tests.support.loaders import as_test_loader
import json

import pyoxigraph as ox
import pytest
from starlayer.errors import FormatError
from starlayer.graph import ENTAILMENT, StarGraph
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

    def test_the_rest_is_still_checked_when_the_rules_have_a_problem(self):
        result = StarRuleSet(ANC + "\nRULE { ?x ex:p ?z } WHERE { ?x ex:q ?y }").check()
        assert _kinds(result) == [("srl", "error")]

    def test_an_undeclared_prefix_is_refused_when_the_rule_set_is_made_not_when_it_is_checked(self):
        with pytest.raises(FormatError, match="undeclared prefix 'ex'"):
            StarRuleSet(UNDECLARED)
        with pytest.raises(FormatError, match="undeclared prefix 'ex'"):
            StarRuleSet(UNDECLARED, prefixes={"other": EX})

    def test_the_prefixes_of_the_graph_or_of_init_ns_declare_it_when_the_rule_set_is_made(self):
        assert StarRuleSet(UNDECLARED, data_graph=_graph()).check().problems == ()  # the graph it is made on counts
        assert StarRuleSet(UNDECLARED, prefixes={"ex": EX}).check().problems == ()
        assert StarRuleSet(UNDECLARED, prefixes={"ex": EX}).check().problems == ()  # a call's prefixes adds to the rule set's own prefixes

        assert StarRuleSet._of(StarRuleSet(ANC).rules).check().ok

    def test_the_result_is_data(self):
        result = StarRuleSet(ANC + "\nRULE { ?x ex:p ?z } WHERE { ?x ex:q ?y }").check()
        assert json.loads(result.to_json())["problems"][0]["kind"] == "srl" and result.to_dict()["form"] == "RULES"


class TestBaseIsKeywordOnly:
    def test_base_cannot_be_given_by_position(self):
        with pytest.raises(TypeError):
            StarRuleSet(ANC, EX)  # type: ignore[misc]

    def test_base_by_keyword_is_kept(self):
        assert StarRuleSet(ANC, base=EX).base == EX and StarQuery("ASK { ?s ?p ?o }", base=EX).base == EX


RELATIVE = "RULE { ?x <p> ?y } WHERE { ?x <q> ?y }"


class TestOverrides:
    def test_no_call_takes_an_override(self):
        rules = StarRuleSet(ANC, data_graph=_graph())
        for call in (
            lambda **o: rules.apply_rules(**o),
            lambda **o: rules.query("?x ex:anc ?y", **o),
            lambda **o: rules.materialize(**o),
            lambda **o: rules.plan(**o),
            lambda **o: rules.check(**o),
        ):
            with pytest.raises(TypeError, match="unexpected option.*custom_functions"):
                call(custom_functions={})
            with pytest.raises(TypeError, match="unexpected option.*initBindings"):
                call(initBindings={})
            for name in ("prefixes", "base", "entailment", "imports_loader", "follow_imports"):  # the settings are the rule set's own
                with pytest.raises(TypeError, match=f"unexpected option.*{name}"):
                    call(**{name: None})

    def test_the_message_names_the_call(self):
        with pytest.raises(TypeError, match=r"StarRuleSet\.plan\(\)"):
            StarRuleSet(ANC).plan(nope=1)

    def test_a_copy_with_another_base_resolves_the_relative_iris_with_it(self):
        rules = StarRuleSet(RELATIVE, base=EX + "one/")
        assert {t[1].value for t in rules.apply_rules(_graph(EX + "one/", predicate="q", bind=False))} == {EX + "one/p"}
        # the data is in another namespace: the relative IRIs of the rules are resolved with the copy's base
        two = _graph(EX + "two/", predicate="q", bind=False)
        assert {t[1].value for t in rules.copy(base=EX + "two/").apply_rules(two)} == {EX + "two/p"}
        assert rules.base == EX + "one/" and len(rules.apply_rules(two)) == 0

    def test_the_prefixes_of_the_rule_set_resolve_the_prefixes_of_a_goal(self):
        rules = StarRuleSet(ANC)
        bare = _graph(bind=False)
        rules.prefixes = {"zz": EX}
        assert len(rules.apply_rules(bare)) == 1
        rules.prefixes = {"zz": EX}
        assert rules.plan().strata
        rules.prefixes = {"zz": EX}
        assert len(rules.materialize(bare).inferred) == 1
        rules.prefixes = {"zz": EX}
        assert len(list(rules.query("?x zz:anc ?y", bare))) == 1

    def test_a_graph_given_at_creation_supplies_the_prefixes_plan_and_every_run_use(self):
        assert StarRuleSet(UNDECLARED, data_graph=_graph()).plan().strata
        with pytest.raises(FormatError):
            StarRuleSet(UNDECLARED).plan(_graph())  # a graph given to a run supplies data only

    def test_plan_entailment_resolves_imports(self):
        rules = StarRuleSet(WITH_IMPORT)
        with pytest.raises(Exception, match="not resolved"):
            rules.plan()
        rules.imports_loader = as_test_loader(lambda iri: ANC)
        assert len([r for s in rules.plan().strata for r in s.general]) == 2

    def test_shapes_stays_on_apply_rules_only(self):
        rules = StarRuleSet(ANC)
        with pytest.raises(TypeError, match="shapes"):
            rules.query("?x ex:anc ?y", _graph(), shapes=StarGraph())


class TestHelp:
    def test_the_class_has_help_like_the_others(self):
        h = StarRuleSet.help()
        names = {m.name.rsplit(".", 1)[-1] for m in h.members}
        assert h.name == "StarRuleSet" and h.summary
        assert {"check", "apply_rules", "query", "materialize", "plan", "copy", "to_dict", "text", "entailment"} <= names
        assert "normal_text" not in names
        assert [m.name for m in h.members if m.summary.startswith("(no description")] == []
        assert h.to_dict()["name"] == "StarRuleSet" and "StarRuleSet" in h.text

    def test_one_group_can_be_asked_for(self):
        assert {m.name.rsplit(".", 1)[-1] for m in StarRuleSet.help("As data").members} >= {"to_dict", "to_json"}

    def test_the_index_lists_it(self):
        import starlayer

        assert "StarRuleSet" in {m.name for m in starlayer.help_index().members}


class TestToDict:
    def test_the_keys_are_those_of_star_query_that_a_rule_set_has(self):
        shown = StarRuleSet(ANC, base=EX, prefixes={"ex": EX}, entailment=ENTAILMENT.RDFS, data_graph=_graph()).to_dict()
        assert list(shown) == ["text", "base", "prefixes", "entailment", "data_graph", "follow_imports", "imports_loader"]  # the last two are the rule set's own (#226)
        assert shown["text"] == ANC and shown["base"] == EX and shown["prefixes"] == {"ex": EX} and shown["data_graph"] == {"type": "StarGraph", "triples": 1}
        assert [k for k in shown if k not in ("follow_imports", "imports_loader")] == [k for k in StarQuery("ASK { ?s ?p ?o }").to_dict() if k in shown]
        assert json.loads(StarRuleSet(ANC).to_json()) == StarRuleSet(ANC).to_dict()

    def test_rules_imports_and_data_are_attributes_not_keys(self):
        rules = StarRuleSet(WITH_IMPORT + "\nDATA { ex:a ex:p ex:b . }")
        assert not {"rules", "imports", "data"} & set(rules.to_dict())
        assert len(rules.rules) == 1 and rules.imports == [ox.NamedNode(LIB)] and len(rules.data) == 1
