"""``sh:entailment`` naming rules (SHACL 1.2 Inference Rules, section 6).

``sh:RulesEntailment`` runs every rule of the shapes graph before validation; a rule set IRI runs only that set and the sets it
includes; several values run together as one set. The validated graph is the base graph plus the inferred triples, and the
caller's data is not changed. Both used to be refused as unsupported entailment regimes.
"""

import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import StarGraph
from starlayer.shacl import StarShacl
from starlayer.shacl.engine.terms import text
from tests.support.terms import Namespace

EX = Namespace("http://example.org/")
PREFIXES = """
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix ex: <http://example.org/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
"""

SHAPES = """
ex:Needs a sh:NodeShape ; sh:targetNode ex:n ;
  sh:property [ sh:path ex:p ; sh:minCount 1 ] ,
              [ sh:path ex:q ; sh:minCount 1 ] .
ex:SetP a sh:RuleSet ; sh:hasRule ex:GiveP .
ex:SetQ a sh:RuleSet ; sh:hasRule ex:GiveQ .
ex:SetBoth a sh:RuleSet ; sh:includesRuleSet ex:SetP, ex:SetQ .
ex:GiveP a sh:TripleRule ; sh:subject ex:n ; sh:predicate ex:p ; sh:object ex:a .
ex:GiveQ a sh:TripleRule ; sh:subject ex:n ; sh:predicate ex:q ; sh:object ex:b .
"""


def _validate(*entailment: str):
    declared = "".join(f"ex:Shapes sh:entailment {value} .\n" for value in entailment)
    shapes = StarGraph()
    shapes.parse(data=PREFIXES + "ex:Shapes a sh:ShapesGraph .\n" + declared + SHAPES, format="turtle")
    data = StarGraph()
    data.parse(data=PREFIXES + "ex:n ex:marker true .", format="turtle")
    before = set(data)
    result = StarShacl(source=shapes).validate(data_graph=data)
    assert set(data) == before, "the base graph is not changed"
    return result


def test_without_the_declaration_the_rules_are_not_run_before_validation() -> None:
    assert not _validate().conforms


def test_rules_entailment_runs_every_rule_before_validation() -> None:
    assert _validate("sh:RulesEntailment").conforms


def test_a_rule_set_runs_only_its_own_rules() -> None:
    result = _validate("ex:SetP")

    assert not result.conforms
    assert result.report_text.count("Constraint Violation") == 1, "p was inferred, q was not"


def test_a_rule_set_includes_the_sets_it_includes() -> None:
    assert _validate("ex:SetBoth").conforms


def test_several_rule_sets_run_together() -> None:
    assert _validate("ex:SetP", "ex:SetQ").conforms


def test_rules_entailment_among_other_values_runs_every_rule() -> None:
    assert _validate("sh:RulesEntailment", "ex:SetP").conforms


def test_rules_entailment_combines_with_an_entailment_regime() -> None:
    from starlayer.graph.entailment import ENTAILMENT

    shapes = StarGraph()
    shapes.parse(
        data=PREFIXES
        + """
        ex:Shapes a sh:ShapesGraph ; sh:entailment sh:RulesEntailment, <{entailment}> .
        ex:Needs a sh:NodeShape ; sh:targetClass ex:Animal ; sh:property [ sh:path ex:p ; sh:minCount 1 ] .
        ex:Give a sh:SPARQLRule ;
          sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { ?s ex:p ex:a . } WHERE { ?s a ex:Animal . }" .
        """.replace("{entailment}", ENTAILMENT.RDFS.value),
        format="turtle",
    )
    data = StarGraph()
    data.parse(data=PREFIXES + "ex:Dog rdfs:subClassOf ex:Animal . ex:rex a ex:Dog .", format="turtle")

    assert StarShacl(source=shapes).validate(data_graph=data).conforms


def test_an_iri_that_is_neither_a_regime_nor_a_rule_set_is_still_refused() -> None:
    with pytest.raises(ExecutionError, match="Unsupported entailment") as info:
        _validate("ex:NotARuleSet")
    assert (info.value.kind, info.value.context) == ("unsupported", "entailment regime")


def test_apply_rules_on_such_a_shapes_graph_does_not_run_the_rules_twice_over() -> None:
    shapes = StarGraph()
    shapes.parse(data=PREFIXES + "ex:Shapes a sh:ShapesGraph ; sh:entailment sh:RulesEntailment .\n" + SHAPES, format="turtle")
    data = StarGraph()
    data.parse(data=PREFIXES + "ex:n ex:marker true .", format="turtle")

    result = StarShacl(source=shapes).apply_shacl_rules(data_graph=data)

    assert (EX.n, EX.p, EX.a) in result
    assert (EX.n, EX.q, EX.b) in result
    assert len(result) == 2  # each rule's triple once
    assert StarShacl(source=shapes).validate(data_graph=data).conforms  # rules, then validation, over the same shapes


class TestEvaluateWithRulesEntailment:
    """GitHub issue #177: ``evaluate()`` follows ``rules`` as ``validate()`` does: the rules ``sh:entailment`` names run first when it is ``True``, and when it is ``None`` (the default) and the shapes graph declares them."""

    @staticmethod
    def _evaluate(**kwargs):
        from starlayer.shacl import evaluate

        shapes = StarGraph()
        shapes.parse(
            data=PREFIXES
            + """
            @prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
            ex:Shapes a sh:ShapesGraph ; sh:entailment sh:RulesEntailment .
            ex:Needs a sh:NodeShape ; sh:targetClass ex:Special ; sh:property [ sh:path ex:name ] .
            ex:Mark a sh:TripleRule ; sh:subject ex:n ; sh:predicate rdf:type ; sh:object ex:Special .
            """,
            format="turtle",
        )
        data = StarGraph()
        data.parse(data=PREFIXES + 'ex:n ex:name "Nina" .', format="turtle")
        return evaluate(data_graph=data, shacl_graph=shapes, **kwargs)

    def test_off_when_false_the_rules_are_not_run(self) -> None:
        assert not list(self._evaluate(rules=False).triples((EX.n, EX.name, None)))

    def test_by_default_the_declared_rules_run(self) -> None:
        assert [text(o) for o in self._evaluate().objects(EX.n, EX.name)] == ["Nina"]

    def test_with_the_flag_a_target_that_depends_on_an_inferred_triple_is_seen(self) -> None:
        result = self._evaluate(rules=True)

        assert [text(o) for o in result.objects(EX.n, EX.name)] == ["Nina"]

    def test_the_schema_method_takes_the_flag_too(self) -> None:
        shapes = StarGraph()
        shapes.parse(
            data=PREFIXES
            + """
            @prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
            ex:Shapes a sh:ShapesGraph ; sh:entailment sh:RulesEntailment .
            ex:Needs a sh:NodeShape ; sh:targetClass ex:Special ; sh:property [ sh:path ex:name ] .
            ex:Mark a sh:TripleRule ; sh:subject ex:n ; sh:predicate rdf:type ; sh:object ex:Special .
            """,
            format="turtle",
        )
        data = StarGraph()
        data.parse(data=PREFIXES + 'ex:n ex:name "Nina" .', format="turtle")
        schema = StarShacl(source=shapes)

        assert list(schema.evaluate(data).triples((EX.n, EX.name, None)))  # None: declared
        schema.rules = False
        assert not list(schema.evaluate(data).triples((EX.n, EX.name, None)))
        schema.rules = True
        assert list(schema.evaluate(data).triples((EX.n, EX.name, None)))


def test_the_old_name_rules_entailment_is_gone() -> None:
    from starlayer.shacl import StarShacl, evaluate

    with pytest.raises(TypeError, match="rules_entailment"):
        evaluate(data_graph=StarGraph(), shacl_graph=StarGraph(), rules_entailment=True)
    with pytest.raises(TypeError, match="rules_entailment"):
        StarShacl(rules_entailment=True)
