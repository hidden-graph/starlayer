"""A rule that is run again is given only the triples added since it ran, when its query allows it, and the fixpoint is the one the whole query reaches."""

from __future__ import annotations

import random

import pyoxigraph as ox
import pytest
from starlayer.graph import StarLayerGraph
from starlayer.shacl.engine import rules as rules_module
from starlayer.shacl.engine.delta import delta_plan, rows_for, variant_text
from starlayer.shacl.engine.rules import InferredView, apply_rules

PFX = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> . "
DECLARE = 'sh:declare [ sh:prefix "ex" ; sh:namespace "http://example.org/"^^xsd:anyURI ]'
Q = "PREFIX ex: <http://example.org/> "


def graph(ttl: str) -> StarLayerGraph:
    g = StarLayerGraph()
    g.parse(data=PFX + ttl, format="turtle")
    return g


def node(name: str) -> ox.NamedNode:
    return ox.NamedNode("http://example.org/" + name)


def without_delta(monkeypatch) -> None:
    monkeypatch.setattr(rules_module._Run, "semi_naive", False)


def same(left, right) -> None:
    assert left.inferred == right.inferred and left.iterations == right.iterations and set(left.source_rules) == set(right.source_rules)


# --- the plan ---------------------------------------------------------------------------------------------------------------------------

ELIGIBLE = {
    "a union with a branch that does not change": ("CONSTRUCT { $this ex:reach ?z } WHERE { { $this ex:next ?z } UNION { $this ex:reach ?y . ?y ex:next ?z } }", {"next", "reach"}),
    "two patterns on the same derived predicate": ("CONSTRUCT { ?a ex:anc ?c } WHERE { ?a ex:anc ?b . ?b ex:anc ?c }", {"anc"}),
    "a filter": ("CONSTRUCT { $this ex:big ?o } WHERE { $this ex:p ?o FILTER (?o > 5) }", {"p"}),
    "a constant in the pattern": ("CONSTRUCT { $this ex:q 1 } WHERE { $this ex:p ex:C . $this ex:r ?z }", {"p", "r"}),
    "a path over a predicate that has patterns too": ("CONSTRUCT { $this ex:q ?o } WHERE { $this ex:p+ ?o . ?o ex:r ?z }", {"r"}),
}
NOT_ELIGIBLE = {
    "OPTIONAL": "CONSTRUCT { $this ex:q ?o } WHERE { $this ex:p ?x OPTIONAL { $this ex:r ?o } }",
    "NOT EXISTS": "CONSTRUCT { $this ex:q 1 } WHERE { $this ex:p ?x FILTER NOT EXISTS { $this ex:r ?x } }",
    "MINUS": "CONSTRUCT { $this ex:q 1 } WHERE { $this ex:p ?x MINUS { $this ex:r ?x } }",
    "EXISTS": "CONSTRUCT { $this ex:q 1 } WHERE { $this ex:p ?x FILTER EXISTS { $this ex:r ?x } }",
    "a sub-select": "CONSTRUCT { $this ex:q ?o } WHERE { { SELECT ?o WHERE { ?x ex:u ?o } } $this ex:p ?o }",
    "an aggregate": "CONSTRUCT { $this ex:q ?n } WHERE { { SELECT $this (COUNT(?o) AS ?n) WHERE { $this ex:p ?o } GROUP BY $this } }",
    "a variable predicate": "CONSTRUCT { $this ex:q ?o } WHERE { $this ?p ?o }",
    "the short form (its template is its pattern)": "CONSTRUCT WHERE { $this ex:p ?o }",
    "a pattern with no variable": "CONSTRUCT { $this ex:q 1 } WHERE { ex:a ex:p ex:b . $this ex:r ?z }",
    "a blank node in a pattern": "CONSTRUCT { $this ex:q 1 } WHERE { $this ex:p _:b . _:b ex:r ?z }",
    "a function of the shapes graph": "CONSTRUCT { $this ex:q ?f } WHERE { $this ex:p ?o BIND(<http://example.org/fn>(?o) AS ?f) }",
    "a volatile function": "CONSTRUCT { $this ex:q ?b } WHERE { $this ex:p ?o BIND(RAND() AS ?b) }",
}


@pytest.mark.parametrize("name", sorted(ELIGIBLE))
def test_the_patterns_a_variant_can_be_made_for(name: str) -> None:
    text, predicates = ELIGIBLE[name]
    plan = delta_plan(Q + text)
    assert plan is not None and {p.value.rsplit("/", 1)[-1] for p in plan.predicates()} == predicates


@pytest.mark.parametrize("name", sorted(NOT_ELIGIBLE))
def test_a_query_that_can_lose_a_solution_when_a_triple_is_added_gets_no_variant(name: str) -> None:
    assert delta_plan(Q + NOT_ELIGIBLE[name]) is None


def test_the_union_branches_that_do_not_hold_the_pattern_are_left_out_of_its_variant() -> None:
    plan = delta_plan(Q + ELIGIBLE["a union with a branch that does not change"][0])
    by_predicate = {p.predicate.value.rsplit("/", 1)[-1]: p for p in plan.patterns}
    assert "UNION" not in by_predicate["reach"].text and "ex:next" in by_predicate["reach"].text  # (the static branch is gone; the join with ex:next stays)


def test_the_rows_of_a_variant_are_those_the_pattern_allows() -> None:
    plan = delta_plan(Q + "CONSTRUCT { $this ex:q 1 } WHERE { $this ex:p ex:C . $this ex:r ?z }")
    pattern = next(p for p in plan.patterns if p.predicate == node("p"))
    new = [(node("a"), node("p"), node("C")), (node("b"), node("p"), node("D")), (node("c"), node("p"), node("C"))]
    assert [r[0] for r in rows_for(pattern, new)] == [node("a"), node("c")]
    assert variant_text(pattern, rows_for(pattern, new)).count("<http://example.org/a>") == 1
    subject_constant = next(p for p in delta_plan(Q + "CONSTRUCT { $this ex:q ?o } WHERE { ex:a ex:p ?o . $this ex:r ?z }").patterns if p.predicate == node("p"))
    assert rows_for(subject_constant, [(node("a"), node("p"), node("x")), (node("b"), node("p"), node("y"))]) == [(node("x"),)]
    same_variable = next(iter(delta_plan(Q + "CONSTRUCT { ?a ex:same 1 } WHERE { ?a ex:p ?a }").patterns))
    assert rows_for(same_variable, [(node("a"), node("p"), node("a")), (node("a"), node("p"), node("b"))]) == [(node("a"),)]


# --- the rules --------------------------------------------------------------------------------------------------------------------------


def shape(name: str, construct: str, target: str = "sh:targetClass ex:Node") -> str:
    return f'ex:{name} a sh:NodeShape ; {target} ; sh:rule [ a sh:SPARQLRule ; sh:prefixes ex:P ; sh:construct """{construct}""" ] . '


def shapes(*parts: str) -> StarLayerGraph:
    return graph(f"ex:P a sh:NodeShape ; {DECLARE} . " + "".join(parts))


CHAIN = "CONSTRUCT { $this ex:reach ?z } WHERE { { $this ex:next ?z } UNION { $this ex:reach ?y . ?y ex:next ?z } }"


def chain(n: int) -> StarLayerGraph:
    return graph(" ".join(f"ex:n{i} a ex:Node ; ex:next ex:n{i + 1} ." for i in range(n)) + f" ex:n{n} a ex:Node .")


@pytest.fixture
def texts(monkeypatch) -> list:
    """The text of each CONSTRUCT run, whole or batched."""
    seen: list = []
    single, batch = InferredView.construct, InferredView.construct_batch
    monkeypatch.setattr(InferredView, "construct", lambda self, text, b: seen.append(text) or single(self, text, b))
    monkeypatch.setattr(InferredView, "construct_batch", lambda self, text, name, nodes, *a, **k: seen.append(text) or batch(self, text, name, nodes, *a, **k))
    return seen


def test_a_recursive_rule_is_run_whole_once_and_then_for_what_was_added(texts) -> None:
    result = apply_rules(chain(10), shapes(shape("S", CHAIN)))
    assert len(result.inferred) == 55 and result.iterations == 11
    whole = [t for t in texts if "UNION" in t]
    assert len(whole) == 1 and len(texts) == 11 and all("VALUES (?this ?y)" in t for t in texts if "UNION" not in t)


def test_the_fixpoint_and_the_iterations_are_those_of_running_the_whole_query(monkeypatch) -> None:
    d, s = chain(25), shapes(shape("S", CHAIN))
    delta = apply_rules(d, s, source_rules=True)
    without_delta(monkeypatch)
    same(delta, apply_rules(d, s, source_rules=True))


def test_two_patterns_on_the_derived_predicate(monkeypatch, texts) -> None:
    anc = "CONSTRUCT { ?a ex:anc ?c } WHERE { ?a ex:anc ?b . ?b ex:anc ?c }"
    s = shapes(shape("Seed", "CONSTRUCT { $this ex:anc ?z } WHERE { $this ex:parent ?z }"), shape("Trans", anc, "sh:targetClass ex:Node"))
    d = graph(" ".join(f"ex:n{i} a ex:Node ; ex:parent ex:n{i + 1} ." for i in range(12)) + " ex:n12 a ex:Node .")
    delta = apply_rules(d, s)
    assert len(delta.inferred) == 78
    without_delta(monkeypatch)
    same(delta, apply_rules(d, s))


def test_a_rule_that_is_not_monotone_is_run_whole_each_time(texts, monkeypatch) -> None:
    s = shapes(
        shape("Seed", "CONSTRUCT { $this ex:r ?z } WHERE { $this ex:next ?z }"),
        shape("Opt", "CONSTRUCT { $this ex:u ?z } WHERE { $this ex:next ?x OPTIONAL { $this ex:r ?z } }", "sh:targetClass ex:Node"),
    )
    d = chain(8)
    delta = apply_rules(d, s)
    assert sum("OPTIONAL" in t for t in texts) == 2  # (it ran in the first iteration and again when ex:r was added, in full)
    without_delta(monkeypatch)
    same(delta, apply_rules(d, s))


def test_a_rule_whose_focus_nodes_grow_is_run_whole(monkeypatch) -> None:
    """Rule A types nodes as ex:Node, so rule B (over ex:Node) has focus nodes it did not have: what was added since B ran says nothing of them."""
    s = shapes(
        shape("Hire", "CONSTRUCT { $this a ex:Node } WHERE { $this ex:worksAt ?c }", "sh:targetClass ex:Employee"),
        shape("Reach", CHAIN),
    )
    d = graph(" ".join(f"ex:e{i} a ex:Employee ; ex:worksAt ex:acme ; ex:next ex:e{i + 1} ." for i in range(6)) + " ex:e6 a ex:Employee ; ex:worksAt ex:acme .")
    delta = apply_rules(d, s)
    assert sum(1 for t in delta.inferred if t[1] == node("reach")) == 21
    without_delta(monkeypatch)
    same(delta, apply_rules(d, s))


def test_a_rule_whose_query_names_the_predicate_its_focus_nodes_are_found_by_is_run_whole(monkeypatch) -> None:
    """Its query has a pattern on rdf:type, so a variant could be made for the new type triple; but the new triple also made a focus node it had not."""
    s = shapes(
        shape("Hire", "CONSTRUCT { $this a ex:Node } WHERE { $this ex:worksAt ?c }", "sh:targetClass ex:Employee"),
        shape("Flag", "CONSTRUCT { $this ex:flag true } WHERE { $this a ex:Marked . $this ex:next ?z }"),
    )
    d = graph("ex:x a ex:Employee , ex:Marked ; ex:worksAt ex:acme ; ex:next ex:y . ex:y a ex:Node .")
    delta = apply_rules(d, s)
    assert (node("x"), node("flag"), ox.Literal("true", datatype=ox.NamedNode("http://www.w3.org/2001/XMLSchema#boolean"))) in delta.inferred
    without_delta(monkeypatch)
    same(delta, apply_rules(d, s))


def test_a_predicate_read_both_by_a_path_and_by_a_pattern_is_run_whole(monkeypatch) -> None:
    both = "CONSTRUCT { $this ex:x ?z } WHERE { $this ex:r+ ?y . ?y ex:r ?z }"
    s = shapes(
        shape("Seed", "CONSTRUCT { $this ex:r ?z } WHERE { $this ex:next ?z }"),
        shape("Trans", "CONSTRUCT { $this ex:r ?z } WHERE { $this ex:r ?y . ?y ex:r ?z }"),  # (so that ex:r keeps growing, over several iterations)
        shape("Both", both),
    )
    d = chain(7)
    decisions: list = []
    original = rules_module._Run._delta_variants

    def spy(self, rule, since):
        found = original(self, rule, since)
        if since is not None:
            decisions.append(("r+" in self._sparql_text(rule)[0], "?y ex:r ?z" in self._sparql_text(rule)[0], found is None))
        return found

    monkeypatch.setattr(rules_module._Run, "_delta_variants", spy)
    delta = apply_rules(d, s)
    monkeypatch.undo()
    without_delta(monkeypatch)
    same(delta, apply_rules(d, s))
    assert delta.inferred
    # (each time it ran again it was run whole: a new triple of ex:r may be in the path, which a variant for the pattern does not see; the transitive rule was given variants)
    both = [whole for has_path, _pattern, whole in decisions if has_path]
    transitive = [whole for has_path, pattern, whole in decisions if pattern and not has_path]
    assert both and all(both) and transitive and not all(transitive)


def test_a_triple_with_a_blank_node_is_not_put_in_a_values_block(monkeypatch) -> None:
    s = shapes(
        shape("Copy", "CONSTRUCT { $this ex:r ?o } WHERE { $this ex:q ?o }", "sh:targetClass ex:Node"),
        shape("Use", "CONSTRUCT { $this ex:t true } WHERE { $this ex:r ?o }", "sh:targetClass ex:Node"),
    )
    d = graph("ex:a a ex:Node ; ex:q [ ex:z 1 ] . ex:b a ex:Node ; ex:q ex:a .")
    delta = apply_rules(d, s)
    assert sum(1 for t in delta.inferred if t[1] == node("t")) == 2
    without_delta(monkeypatch)
    same(delta, apply_rules(d, s))


def test_a_constant_and_a_repeated_variable_in_the_pattern(monkeypatch) -> None:
    s = shapes(
        shape("Seed", "CONSTRUCT { $this ex:r ?z } WHERE { $this ex:next ?z }"),
        shape("Trans", "CONSTRUCT { $this ex:r ?z } WHERE { $this ex:r ?y . ?y ex:r ?z }", "sh:targetClass ex:Node"),
        shape("Const", "CONSTRUCT { $this ex:hit ?z } WHERE { $this ex:r ex:n3 . $this ex:next ?z }", "sh:targetClass ex:Node"),
        shape("Loop", "CONSTRUCT { $this ex:loop true } WHERE { $this ex:r $this }", "sh:targetClass ex:Node"),
    )
    d = graph(" ".join(f"ex:n{i} a ex:Node ; ex:next ex:n{(i + 1) % 6} ." for i in range(6)))
    delta = apply_rules(d, s)
    assert sum(1 for t in delta.inferred if t[1] == node("loop")) == 6
    without_delta(monkeypatch)
    same(delta, apply_rules(d, s))


# --- random rule sets --------------------------------------------------------------------------------------------------------------------

RULES = [  # (construct, target class), over the static ex:a and ex:b and the derived ex:r, ex:s, ex:t
    "CONSTRUCT { $this ex:r ?z } WHERE { $this ex:a ?z }",
    "CONSTRUCT { $this ex:r ?z } WHERE { $this ex:r ?y . ?y ex:r ?z }",
    "CONSTRUCT { $this ex:s ?z } WHERE { { $this ex:r ?z } UNION { $this ex:s ?y . ?y ex:b ?z } }",
    "CONSTRUCT { $this ex:r ?z } WHERE { $this ex:b ?y . ?y ex:s ?z }",
    "CONSTRUCT { $this ex:t true } WHERE { $this ex:r ?y FILTER (?y != $this) }",
    "CONSTRUCT { $this ex:loop true } WHERE { $this ex:r $this }",
    "CONSTRUCT { $this ex:q ?z } WHERE { $this ex:r ex:n0 . $this ex:a ?z }",
    "CONSTRUCT { ?x ex:s ?z } WHERE { ?x ex:r ?y . ?y ex:s ?z }",
    "CONSTRUCT { $this ex:u ?z } WHERE { $this ex:a ?x OPTIONAL { $this ex:r ?z } }",
    "CONSTRUCT { $this ex:v true } WHERE { $this ex:a ?x FILTER NOT EXISTS { $this ex:r ?x } }",
    "CONSTRUCT { $this ex:w ?z } WHERE { $this ex:r+ ?z }",
    "CONSTRUCT { $this ex:r ?z } WHERE { ?z ex:s $this }",
    "CONSTRUCT { $this ex:x ?z } WHERE { $this ex:r+ ?y . ?y ex:r ?z }",
    "CONSTRUCT { $this ex:y ?z } WHERE { ex:n1 ex:a ?z . $this ex:r ?w }",
]


def random_case(seed: int) -> tuple[StarLayerGraph, StarLayerGraph]:
    rnd = random.Random(seed)
    n = rnd.randint(5, 12)
    statements = []
    for i in range(n):
        classes = "ex:Node" + (" , ex:Odd" if i % 2 else "")
        edges = "".join(f" ; ex:{p} ex:n{rnd.randrange(n)}" for p in ("a", "b") for _ in range(rnd.choice((0, 1, 1, 2))))
        statements.append(f"ex:n{i} a {classes}{edges} .")
    parts = [shape(f"R{k}", RULES[k], rnd.choice(("sh:targetClass ex:Node", "sh:targetClass ex:Node", "sh:targetClass ex:Odd"))) for k in rnd.sample(range(len(RULES)), rnd.randint(2, 5))]
    return graph(" ".join(statements)), shapes(*parts)


def test_random_rule_sets_reach_the_same_fixpoint_with_and_without_the_variants(monkeypatch) -> None:
    used = []
    original = rules_module._Run._delta_variants

    def count(self, rule, since):
        found = original(self, rule, since)
        if found is not None:
            used.append(len(found))
        return found

    monkeypatch.setattr(rules_module._Run, "_delta_variants", count)
    compared = 0
    for seed in range(120):
        d, s = random_case(seed)
        delta = apply_rules(d, s, source_rules=True, max_iterations=60)
        with monkeypatch.context() as m:
            m.setattr(rules_module._Run, "semi_naive", False)
            plain = apply_rules(d, s, source_rules=True, max_iterations=60)
        same(delta, plain)
        compared += 1
    assert compared == 120 and len(used) > 100  # (the variants were used, often, in the cases)
