"""``apply_rules()`` runs the rules and validates nothing (decision 2026-11-24): it returns the graph of inferred triples itself, the options that
describe a validation are refused, and the check of a rule's outcome is ``validate(rules=True)`` or ``validate()`` over the data together
with the returned graph against any shapes."""

from __future__ import annotations

import pytest
from starlayer.graph import StarGraph
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.shacl import StarShacl, apply_shacl_rules, validate

PFX = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
    "@prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> .\n"
)

# a rule that gives every person the level 7, and a shape (in the same graph) that holds levels to at most 10
RULE = (
    "ex:R a sh:NodeShape ; sh:targetClass ex:Person ; "
    "sh:rule [ a sh:TripleRule ; sh:subject [ shnex:var 'focusNode' ] ; sh:predicate ex:level ; sh:object 7 ] ."
)
OWN_SHAPES = RULE + " ex:Limit a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:level ; sh:maxInclusive 10 ] ."
# the same rule where the shape in the same graph holds levels to at most 5, which the inferred level 7 breaks
TIGHT_SHAPES = RULE + " ex:Limit a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:level ; sh:maxInclusive 5 ] ."
# shapes of their own, apart from the rules
OTHER_SHAPES = "ex:Other a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:level ; sh:maxInclusive 5 ] ."
DATA = "ex:alice a ex:Person ; ex:name 'Alice' ."


def g(turtle: str) -> StarGraph:
    return StarGraph().parse(data=PFX + turtle, format="turtle")


def union(*graphs: StarGraph) -> StarGraph:
    out = StarGraph()
    for graph in graphs:
        out.extend(list(graph.triples((None, None, None))))
    return out


def test_the_result_is_the_inferred_graph_and_has_no_validation() -> None:
    for result in (apply_shacl_rules(data_graph=g(DATA), shacl_graph=g(OWN_SHAPES)), StarShacl(g(OWN_SHAPES)).apply_shacl_rules(g(DATA))):
        assert isinstance(result, StarGraph)
        assert not hasattr(result, "validation")
        assert len(result) == 1


REMOVED = {
    "allow_warnings": True,
    "allow_infos": True,
    "abort_on_first": True,
    "provenance": True,
    "data_graph_iri": "http://example.org/d",
    "inplace": True,
    "rules": True,
}


@pytest.mark.parametrize("option", REMOVED)
def test_an_option_that_describes_a_validation_is_refused(option: str) -> None:
    kwargs = {option: REMOVED[option]}
    with pytest.raises(TypeError, match="validate"):
        apply_shacl_rules(data_graph=g(DATA), shacl_graph=g(OWN_SHAPES), **kwargs)
    with pytest.raises(TypeError, match=option):  # a call takes no option: the processor holds it, and apply_rules() ignores one that only describes a validation
        StarShacl(g(OWN_SHAPES)).apply_shacl_rules(g(DATA), **kwargs)


def test_shapes_graph_resource_as_a_report_tag_is_refused_on_the_function() -> None:
    """On a processor ``shapes_graph_resource`` still picks a module of the bound shapes (test_extract_shapes_graph.py)."""
    with pytest.raises(TypeError, match="validate"):
        apply_shacl_rules(data_graph=g(DATA), shacl_graph=g(OWN_SHAPES), shapes_graph_resource="http://example.org/r")


def test_a_misspelt_option_is_still_unknown() -> None:
    with pytest.raises(TypeError, match="unknown option"):
        apply_shacl_rules(data_graph=g(DATA), shacl_graph=g(OWN_SHAPES), max_iteration=5)


def test_the_options_rule_execution_uses_are_accepted() -> None:
    from starlayer.graph import ENTAILMENT

    result = apply_shacl_rules(
        data_graph=g(DATA),
        shacl_graph=g(OWN_SHAPES),
        entailment=StarEntailment(ENTAILMENT.RDFS, follow_imports=True, imports_loader=None),
        subclass_of_in_shapes_graph=False,
        meta_shacl=False,
        meta_shapes_extra=(),
        max_iterations=10,
    )
    assert len(result) == 1


def test_a_processor_with_validation_defaults_runs_apply_rules_and_validate_still_uses_them() -> None:
    shapes = "ex:W a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:nick ; sh:minCount 1 ; sh:severity sh:Warning ] ."
    processor = StarShacl(g(RULE + shapes), allow_warnings=False, allow_infos=False)
    assert len(processor.apply_shacl_rules(g(DATA))) == 1
    assert processor.validate(g(DATA)).conforms is False  # the Warning blocks
    assert StarShacl(g(RULE + shapes), allow_warnings=True).validate(g(DATA)).conforms is True


def test_the_data_graph_is_unchanged() -> None:
    data = g(DATA)
    before = set(data.triples((None, None, None)))
    apply_shacl_rules(data_graph=data, shacl_graph=g(OWN_SHAPES), include_source_rule_provenance=True)
    StarShacl(g(OWN_SHAPES)).apply_shacl_rules(data)
    assert set(data.triples((None, None, None))) == before
    assert len(data) == len(before)


def test_validate_with_rules_gives_the_old_combined_verdict() -> None:
    """The replacement of ``apply_rules(...).validation``: the rules, then one validation of data plus inferred triples, same shapes."""
    shapes, data = g(TIGHT_SHAPES), g(DATA)
    result = apply_shacl_rules(data_graph=data, shacl_graph=shapes)
    combined = validate(data_graph=union(data, result), shacl_graph=shapes, rules=False)  # what apply_rules(...).validation used to be
    assert combined.conforms is False  # the inferred level 7 breaks the shape that holds the rule
    by_rules = validate(data_graph=data, shacl_graph=shapes, rules=True)
    assert by_rules.conforms is combined.conforms
    assert by_rules.counts() == combined.counts()
    assert validate(data_graph=data, shacl_graph=shapes, rules=False).conforms is True  # without the rules there is nothing to break
    assert validate(data_graph=g(DATA), shacl_graph=g(OWN_SHAPES), rules=True).conforms is True  # a level of 7 is within 10


def test_the_union_of_data_and_inferred_triples_is_checked_against_different_shapes() -> None:
    """The motivating case: the shapes that check the outcome need not be the shapes that hold the rules."""
    rules_shapes, other_shapes, data = g(OWN_SHAPES), g(OTHER_SHAPES), g(DATA)
    result = apply_shacl_rules(data_graph=data, shacl_graph=rules_shapes)
    assert validate(data_graph=union(data, result), shacl_graph=rules_shapes, rules=False).conforms is True  # the rules' own shapes allow 7
    report = validate(data_graph=union(data, result), shacl_graph=other_shapes)
    assert report.conforms is False  # the other shapes allow at most 5
    assert [r.focus.value for r in report.results] == ["http://example.org/alice"]
    assert validate(data_graph=data, shacl_graph=other_shapes).conforms is True  # the data alone does not break them: it is the rule's triple


def test_shacl_and_srl_rules_return_the_same_kind_of_graph() -> None:
    """``apply_shacl_rules()`` and ``apply_srl_rules()`` (without ``shapes=``) both return the graph of inferred triples, and only that."""
    from starlayer.sparql.srl import StarRules

    srl = StarRules("PREFIX ex: <http://example.org/>\nRULE { ?x ex:flag ex:yes } WHERE { ?x a ex:Thing }")
    shacl_graph = apply_shacl_rules(data_graph=g(DATA), shacl_graph=g(OWN_SHAPES))
    srl_graph = srl.apply_srl_rules(g(DATA))
    assert type(shacl_graph) is type(srl_graph) is StarGraph
    assert not hasattr(shacl_graph, "inferred_graph") and not hasattr(srl_graph, "inferred_graph")
