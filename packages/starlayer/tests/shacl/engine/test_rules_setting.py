"""``rules`` means the same in every method that reads a data graph: ``"auto"`` runs the shapes graph's rules first only when it declares
``sh:entailment``, ``True`` always, ``False`` never; ``apply_shacl_rules()`` ignores it. The result of the rules is kept (like the entailed copy)."""

from __future__ import annotations

import pytest
from starlayer.graph import StarGraph
from starlayer.shacl import (
    StarShacl,
    apply_shacl_rules,
    build_form,
    extract_subgraph,
    select_widgets,
    target_nodes,
    target_shapes,
    validate,
)
from starlayer.shacl import evaluate as evaluate_function
from starlayer.shacl.engine import rules as rules_module
from starlayer.shacl.engine.entailment import clear_rules_cache
from starlayer.shacl.engine.terms import NS

EX = NS("http://example.org/")
PFX = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
SHAPES = """
ex:Infer a sh:NodeShape ; sh:targetClass ex:Emp ;
    sh:rule [ a sh:TripleRule ; sh:predicate rdf:type ; sh:object ex:Person ], [ a sh:TripleRule ; sh:predicate ex:tag ; sh:object "r" ] ;
    sh:property [ sh:path ex:tag ] .
ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:name ; sh:minCount 1 ] .
"""
DECLARED = "ex:G sh:entailment sh:RulesEntailment . "
BARE = 'ex:bob a ex:Emp ; ex:tag "s" .'
NAMED = 'ex:bob a ex:Emp ; ex:tag "s" ; ex:name "Bob" .'
SETTINGS = [(True, False, True), (False, False, False), ("auto", False, False), (True, True, True), (False, True, False), ("auto", True, True)]


def g(turtle: str) -> StarGraph:
    return StarGraph().parse(data=PFX + turtle, format="turtle")


def processor(rules, declared) -> StarShacl:
    return StarShacl(g(SHAPES + (DECLARED if declared else "")), rules=rules)


def sees(method: str, p: StarShacl) -> bool:
    """Whether the method read what the rules inferred (bob is a Person; bob has the tag "r")."""
    if method == "validate":
        return not p.validate(g(BARE)).conforms
    data = g(NAMED)
    if method == "target_nodes":
        return EX.bob in list(p.target_nodes(data_graph=data, shape=EX.PersonShape))
    if method == "target_shapes":
        return EX.PersonShape in list(p.target_shapes(node=EX.bob, data_graph=data))
    if method == "extract_subgraph":
        return len(p.extract_subgraph(data, shape=EX.PersonShape)) > 0
    if method == "evaluate":
        return any(o.value == "r" for o in p.evaluate(data, properties=[EX.tag]).objects(EX.bob, EX.tag))
    if method == "select_widgets":
        return bool(p.select_widgets(node_shape=EX.Infer, role="editor", focus_node=EX.bob, data_graph=data)[str(EX.tag)].multi)
    if method == "build_form":
        form = p.build_form(EX.Infer, data_graph=data)
        form.load_data(EX.bob)
        return ("r", "inferred") in [(v.term.value, v.source) for v in form.data.field(EX.tag).values]
    raise AssertionError(method)


METHODS = ["validate", "target_nodes", "target_shapes", "extract_subgraph", "evaluate", "select_widgets", "build_form"]


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize(("rules", "declared", "runs"), SETTINGS)
def test_every_method_reads_the_rules_by_the_same_setting(method, rules, declared, runs):
    assert sees(method, processor(rules, declared)) is runs


@pytest.mark.parametrize(("rules", "declared", "runs"), SETTINGS)
def test_the_module_functions_take_the_same_setting(rules, declared, runs):
    shapes, data = g(SHAPES + (DECLARED if declared else "")), g(NAMED)
    assert (EX.bob in list(target_nodes(data_graph=data, shacl_graph=shapes, shape=EX.PersonShape, rules=rules))) is runs
    assert (EX.PersonShape in list(target_shapes(data_graph=data, shacl_graph=shapes, node=EX.bob, rules=rules))) is runs
    assert (len(extract_subgraph(data_graph=data, shacl_graph=shapes, shape=EX.PersonShape, rules=rules)) > 0) is runs
    assert (not validate(data_graph=g(BARE), shacl_graph=shapes, rules=rules).conforms) is runs
    got = evaluate_function(data_graph=data, shacl_graph=shapes, rules=rules, properties=[EX.tag])
    assert any(o.value == "r" for o in got.objects(EX.bob, EX.tag)) is runs
    field = select_widgets(node_shape=EX.Infer, shacl_graph=shapes, role="editor", focus_node=EX.bob, data_graph=data, rules=rules)[str(EX.tag)]
    assert bool(field.multi) is runs
    form = build_form(node_shape=EX.Infer, shacl_graph=shapes, data_graph=data, rules=rules)
    form.load_data(EX.bob)
    assert (("r", "inferred") in [(v.term.value, v.source) for v in form.data.field(EX.tag).values]) is runs


def test_a_form_value_from_a_rule_is_inferred_and_a_stored_value_stays_stored_and_editable():
    form = processor(True, False).build_form(EX.Infer, data_graph=g(NAMED))
    form.load_data(EX.bob)
    seen = {v.term.value: (v.source, v.editable) for v in form.data.field(EX.tag).values}
    assert seen == {"s": ("stored", True), "r": ("inferred", False)}


def test_apply_shacl_rules_ignores_rules_in_the_function_and_the_method():
    shapes, data = g(SHAPES), g(BARE)
    reference = set(apply_shacl_rules(data_graph=data, shacl_graph=shapes).triples((None, None, None)))
    assert reference
    for value in (True, False, "auto"):
        assert set(apply_shacl_rules(data_graph=data, shacl_graph=shapes, rules=value).triples((None, None, None))) == reference
        assert set(StarShacl(shapes, rules=value).apply_shacl_rules(data).triples((None, None, None))) == reference


def test_the_other_validation_only_options_still_raise():
    with pytest.raises(TypeError, match="allow_warnings"):
        apply_shacl_rules(data_graph=g(BARE), shacl_graph=g(SHAPES), allow_warnings=True)


@pytest.fixture
def runs(monkeypatch) -> list:
    seen: list = []
    original = rules_module.apply_rules

    def counting(*args, **kwargs):
        seen.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(rules_module, "apply_rules", counting)
    clear_rules_cache()
    return seen


def test_a_second_call_on_unchanged_data_does_not_run_the_rules_again(runs):
    p, data = processor(True, False), g(NAMED)
    p.target_nodes(data_graph=data, shape=EX.PersonShape)
    p.target_nodes(data_graph=data, shape=EX.PersonShape)
    p.validate(data)
    p.extract_subgraph(data, shape=EX.PersonShape)
    assert len(runs) == 1


def test_a_changed_data_graph_runs_the_rules_again_and_so_does_clear_cache(runs):
    p, data = processor(True, False), g(NAMED)
    p.validate(data)
    data.add((EX.bob, EX.nick, g("ex:z ex:p ex:q .").objects(EX.z, EX.p).__next__()))
    assert EX.bob in list(p.target_nodes(data_graph=data, shape=EX.PersonShape))
    assert len(runs) == 2
    p.clear_cache()
    p.validate(data)
    assert len(runs) == 3


def test_a_changed_shapes_graph_runs_the_rules_again(runs):
    shapes, data = g(SHAPES), g(NAMED)
    target_nodes(data_graph=data, shacl_graph=shapes, shape=EX.PersonShape, rules=True)
    shapes.add((EX.G, EX.p, EX.q))
    target_nodes(data_graph=data, shacl_graph=shapes, shape=EX.PersonShape, rules=True)
    assert len(runs) == 2


def test_no_rule_runs_when_the_setting_is_off(runs):
    for rules, declared in ((False, True), ("auto", False)):
        p = processor(rules, declared)
        for method in METHODS:
            sees(method, p)
    assert runs == []


def test_validate_applies_max_iterations_and_max_triples_to_the_rules_it_runs():
    import pytest

    from starlayer.errors import ExecutionError
    from starlayer.graph import StarGraph
    from starlayer.shacl import StarShacl, validate

    shapes = StarGraph().parse(
        data="@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . ex:S a sh:NodeShape ; sh:targetNode ex:a ; "
        "sh:rule [ a sh:TripleRule ; sh:subject sh:this ; sh:predicate ex:b ; sh:object 1 ] .", format="turtle")
    data = StarGraph().parse(data="@prefix ex: <http://e/> . ex:a ex:z 1 .", format="turtle")
    with pytest.raises(ExecutionError) as caught:
        StarShacl(shapes, rules=True, max_iterations=1).validate(data)
    assert caught.value.kind == "limit"
    assert StarShacl(shapes, rules=True, max_iterations=1000).validate(data).conforms
    with pytest.raises(ExecutionError):
        validate(data_graph=StarGraph().parse(data="@prefix ex: <http://e/> . ex:a ex:y 1 .", format="turtle"), shacl_graph=shapes, rules=True, max_triples=0)


def test_rules_is_true_false_or_auto_and_none_is_refused():
    import pytest

    from starlayer.shacl import StarShacl

    p = processor("auto", False)
    assert p.rules == "auto"
    for bad in (None, "yes", 1):
        with pytest.raises(TypeError, match="auto"):
            StarShacl(p.source, rules=bad)
        with pytest.raises(TypeError, match="auto"):
            p.rules = bad
    p.rules = True
    p.rules = "auto"
    assert p.rules == "auto"
