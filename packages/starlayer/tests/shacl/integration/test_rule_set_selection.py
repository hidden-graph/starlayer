"""sh:RuleSet / sh:hasRule / sh:includesRuleSet (SHACL 1.2 Inference Rules
section 4; first in SPARQL Extensions section 8.2.1, moved when the rules got their own document):
StarShaclProcessor.apply_rules(..., rule_set=<IRI>) restricts execution to
a named, caller-selected subset of a shapes graph's rules. The spec's own
default rule set ("the set of all rules in the graph") is exactly
apply_rules()'s pre-existing no-`rule_set` behavior, so that case is a pure
regression guard here, not new functionality.

Covers both kinds of rule the rule engine runs: global (shape-independent)
rules, and shape-attached sh:rule (sh:TripleRule/sh:SPARQLRule).
"""

from starlayer.graph import StarLayerGraph
import pytest
from starlayer.shacl import ShapeError, StarShaclProcessor
from tests.support.terms import RDF, Namespace

EX = Namespace("http://example.org/")

_GLOBAL_RULE_SHAPES = """
    @prefix ex: <http://example.org/> .
    @prefix sh: <http://www.w3.org/ns/shacl#> .

    ex:RuleSetA a sh:RuleSet ; sh:hasRule ex:RuleA .
    ex:RuleSetB a sh:RuleSet ; sh:hasRule ex:RuleB .

    ex:RuleA a sh:SPARQLRule ;
      sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { ?s ex:markedByA true } WHERE { ?s ex:knows ?o }" .
    ex:RuleB a sh:SPARQLRule ;
      sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { ?s ex:markedByB true } WHERE { ?s ex:knows ?o }" .
"""


def _data_with_knows() -> StarLayerGraph:
    data = StarLayerGraph()
    data.add((EX.alice, EX.knows, EX.bob))
    return data


class TestGlobalRulesPath:
    def test_no_rule_set_runs_every_rule(self) -> None:
        shapes = StarLayerGraph()
        shapes.parse(data=_GLOBAL_RULE_SHAPES, format="turtle")
        result = StarShaclProcessor(shacl_graph=shapes).apply_rules(data_graph=_data_with_knows(), meta_shacl=False)
        assert (EX.alice, EX.markedByA, None) in result.inferred_graph
        assert (EX.alice, EX.markedByB, None) in result.inferred_graph

    def test_rule_set_restricts_to_its_own_members(self) -> None:
        shapes = StarLayerGraph()
        shapes.parse(data=_GLOBAL_RULE_SHAPES, format="turtle")
        result = StarShaclProcessor(shacl_graph=shapes).apply_rules(
            data_graph=_data_with_knows(), meta_shacl=False, rule_set=EX.RuleSetA
        )
        assert (EX.alice, EX.markedByA, None) in result.inferred_graph
        assert (EX.alice, EX.markedByB, None) not in result.inferred_graph

    def test_different_rule_set_selects_different_rules(self) -> None:
        shapes = StarLayerGraph()
        shapes.parse(data=_GLOBAL_RULE_SHAPES, format="turtle")
        result = StarShaclProcessor(shacl_graph=shapes).apply_rules(
            data_graph=_data_with_knows(), meta_shacl=False, rule_set=EX.RuleSetB
        )
        assert (EX.alice, EX.markedByA, None) not in result.inferred_graph
        assert (EX.alice, EX.markedByB, None) in result.inferred_graph

    def test_transitive_includes_rule_set_with_cycle(self) -> None:
        # A includes B includes C includes A (cycle) - closure from A must
        # still reach all three rules exactly once, not infinite-loop or
        # give an order-dependent answer.
        shapes = StarLayerGraph()
        shapes.parse(
            data="""
                @prefix ex: <http://example.org/> .
                @prefix sh: <http://www.w3.org/ns/shacl#> .

                ex:RuleSetA a sh:RuleSet ; sh:hasRule ex:RuleA ; sh:includesRuleSet ex:RuleSetB .
                ex:RuleSetB a sh:RuleSet ; sh:hasRule ex:RuleB ; sh:includesRuleSet ex:RuleSetC .
                ex:RuleSetC a sh:RuleSet ; sh:hasRule ex:RuleC ; sh:includesRuleSet ex:RuleSetA .

                ex:RuleA a sh:SPARQLRule ;
                  sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { ?s ex:markedByA true } WHERE { ?s ex:knows ?o }" .
                ex:RuleB a sh:SPARQLRule ;
                  sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { ?s ex:markedByB true } WHERE { ?s ex:knows ?o }" .
                ex:RuleC a sh:SPARQLRule ;
                  sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { ?s ex:markedByC true } WHERE { ?s ex:knows ?o }" .
            """,
            format="turtle",
        )
        result = StarShaclProcessor(shacl_graph=shapes).apply_rules(
            data_graph=_data_with_knows(), meta_shacl=False, rule_set=EX.RuleSetA
        )
        assert (EX.alice, EX.markedByA, None) in result.inferred_graph
        assert (EX.alice, EX.markedByB, None) in result.inferred_graph
        assert (EX.alice, EX.markedByC, None) in result.inferred_graph

    def test_empty_rule_set_runs_nothing_and_does_not_error(self) -> None:
        shapes = StarLayerGraph()
        shapes.parse(
            data="""
                @prefix ex: <http://example.org/> .
                @prefix sh: <http://www.w3.org/ns/shacl#> .
                ex:EmptyRuleSet a sh:RuleSet .
                ex:RuleA a sh:SPARQLRule ;
                  sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { ?s ex:markedByA true } WHERE { ?s ex:knows ?o }" .
            """,
            format="turtle",
        )
        result = StarShaclProcessor(shacl_graph=shapes).apply_rules(
            data_graph=_data_with_knows(), meta_shacl=False, rule_set=EX.EmptyRuleSet
        )
        assert (EX.alice, EX.markedByA, None) not in result.inferred_graph


class TestShapeAttachedRulesPath:
    _SHAPES = """
        @prefix ex: <http://example.org/> .
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> .

        ex:RuleSetA a sh:RuleSet ; sh:hasRule ex:TripleRuleA .

        ex:S a sh:NodeShape ; sh:targetClass ex:Person ;
          sh:rule ex:TripleRuleA , ex:TripleRuleB .

        ex:TripleRuleA a sh:TripleRule ;
          sh:subject [ shnex:var "focusNode" ] ; sh:predicate ex:taggedByA ; sh:object true .
        ex:TripleRuleB a sh:TripleRule ;
          sh:subject [ shnex:var "focusNode" ] ; sh:predicate ex:taggedByB ; sh:object true .
    """

    def _data_person(self) -> StarLayerGraph:
        data = StarLayerGraph()
        data.add((EX.alice, RDF.type, EX.Person))
        return data

    def test_no_rule_set_runs_every_shape_attached_rule(self) -> None:
        shapes = StarLayerGraph()
        shapes.parse(data=self._SHAPES, format="turtle")
        result = StarShaclProcessor(shacl_graph=shapes).apply_rules(data_graph=self._data_person(), meta_shacl=False)
        assert (EX.alice, EX.taggedByA, None) in result.inferred_graph
        assert (EX.alice, EX.taggedByB, None) in result.inferred_graph

    def test_rule_set_restricts_shape_attached_rules_too(self) -> None:
        shapes = StarLayerGraph()
        shapes.parse(data=self._SHAPES, format="turtle")
        result = StarShaclProcessor(shacl_graph=shapes).apply_rules(
            data_graph=self._data_person(), meta_shacl=False, rule_set=EX.RuleSetA
        )
        assert (EX.alice, EX.taggedByA, None) in result.inferred_graph
        assert (EX.alice, EX.taggedByB, None) not in result.inferred_graph

    def test_rule_set_and_source_rule_provenance_compose(self) -> None:
        # Rule-set selection and sh:sourceRule provenance must compose: one must not silently override the other.
        shapes = StarLayerGraph()
        shapes.parse(data=self._SHAPES, format="turtle")
        result = StarShaclProcessor(shacl_graph=shapes).apply_rules(
            data_graph=self._data_person(),
            meta_shacl=False,
            rule_set=EX.RuleSetA,
            include_source_rule_provenance=True,
        )
        assert (EX.alice, EX.taggedByA, None) in result.inferred_graph
        assert (EX.alice, EX.taggedByB, None) not in result.inferred_graph
        # Only RuleA actually ran, so only RuleA should have provenance.
        from tests.support.terms import Namespace as _NS

        SH = _NS("http://www.w3.org/ns/shacl#")
        source_rules = {o for _, _, o in result.inferred_graph.triples((None, SH.sourceRule, None))}
        assert EX.TripleRuleA in source_rules
        assert EX.TripleRuleB not in source_rules


class TestUndeclaredRuleSet:
    def _apply(self, rule_set):
        shapes = StarLayerGraph()
        shapes.parse(data=_GLOBAL_RULE_SHAPES + "ex:Empty a sh:RuleSet .", format="turtle")
        return StarShaclProcessor(shacl_graph=shapes).apply_rules(data_graph=_data_with_knows(), meta_shacl=False, rule_set=rule_set)

    def test_an_iri_that_is_no_declared_rule_set_is_refused(self) -> None:
        with pytest.raises(ShapeError, match="no sh:RuleSet with this IRI") as caught:
            self._apply(EX.Typo)

        assert caught.value.kind == "compile"
        assert caught.value.context == "rule_set"
        assert str(caught.value) == "rule_set http://example.org/Typo: no sh:RuleSet with this IRI in the shapes graph"

    def test_a_string_and_a_list_are_checked_too(self) -> None:
        with pytest.raises(ShapeError, match="Typo"):
            self._apply("http://example.org/Typo")
        with pytest.raises(ShapeError, match="Typo"):
            self._apply([EX.RuleSetA, EX.Typo])

    def test_a_declared_rule_set_without_rules_runs_nothing_without_error(self) -> None:
        result = self._apply(EX.Empty)

        assert not list(result.inferred_graph)
