"""``sh:TripleRule``: what its node expressions read is known for the forms that can be told, so a triple rule whose inputs did not change is not run again; the
expressions are read from the shapes graph once per run."""

from __future__ import annotations

import random
from types import SimpleNamespace

import pytest
from starlayer.graph import StarLayerGraph
from starlayer.shacl.engine import expressions as E
from starlayer.shacl.engine import rules as rules_module
from starlayer.shacl.engine.expressions import expression_reads
from starlayer.shacl.engine.rules import apply_rules

PFX = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> . "


def graph(ttl: str) -> StarLayerGraph:
    g = StarLayerGraph()
    g.parse(data=PFX + ttl, format="turtle12")
    return g


def reads_of(expression: str) -> frozenset | None:
    shapes = graph(f"ex:holder ex:expr {expression} .")
    return expression_reads(shapes, next(iter(shapes.objects(E.URIRef("http://example.org/holder"), E.URIRef("http://example.org/expr")))))


def names(reads: frozenset | None) -> set | None:
    return None if reads is None else {p.value.rsplit("/", 1)[-1] for p in reads}


READS = {
    "an IRI": ("ex:yes", set()),
    "a literal": ("true", set()),
    "a list of constants": ("( ex:a ex:b )", set()),
    "a variable": ('[ shnex:var "focusNode" ]', set()),
    "the values of a path": ("[ shnex:pathValues ex:p ]", {"p"}),
    "an inverse path": ("[ shnex:pathValues [ sh:inversePath ex:p ] ]", {"p"}),
    "a sequence": ("[ shnex:pathValues ( ex:p ex:q ) ]", {"p", "q"}),
    "an alternative": ("[ shnex:pathValues [ sh:alternativePath ( ex:p ex:q ) ] ]", {"p", "q"}),
    "one or more": ("[ shnex:pathValues [ sh:oneOrMorePath ex:p ] ]", {"p"}),
    "a path of a path": ("[ shnex:pathValues ex:q ; shnex:focusNode [ shnex:pathValues ex:p ] ]", {"p", "q"}),
}
NOT_TOLD = {
    "zero or more (it depends on the nodes)": "[ shnex:pathValues [ sh:zeroOrMorePath ex:p ] ]",
    "zero or one": "[ shnex:pathValues [ sh:zeroOrOnePath ex:p ] ]",
    "a count": "[ shnex:count [ shnex:pathValues ex:p ] ]",
    "a SPARQL expression": '[ sh:select "SELECT ?x WHERE { ?x ?p ?o }" ]',
    "a focus node that is not understood": "[ shnex:pathValues ex:p ; shnex:focusNode [ shnex:count [ shnex:pathValues ex:q ] ] ]",
    "a variable with more on it": '[ shnex:var "x" ; shnex:default ex:d ]',
}


@pytest.mark.parametrize("name", sorted(READS))
def test_what_an_expression_reads(name: str) -> None:
    expression, expected = READS[name]
    assert names(reads_of(expression)) == expected


@pytest.mark.parametrize("name", sorted(NOT_TOLD))
def test_an_expression_whose_reads_are_not_known_says_so(name: str) -> None:
    assert reads_of(NOT_TOLD[name]) is None


def triple_rule(name: str, subject: str | None, predicate: str, obj: str, target: str = "sh:targetClass ex:Node") -> str:
    parts = ["a sh:TripleRule"] + ([f"sh:subject {subject}"] if subject else []) + [f"sh:predicate {predicate}", f"sh:object {obj}"]
    return f"ex:{name} a sh:NodeShape ; {target} ; sh:rule [ {' ; '.join(parts)} ] . "


def chain(n: int = 8) -> StarLayerGraph:
    return graph(" ".join(f"ex:n{i} a ex:Node ; ex:next ex:n{i + 1} ; ex:tag ex:t{i % 3} ." for i in range(n)) + f" ex:n{n} a ex:Node .")


@pytest.fixture
def runs(monkeypatch) -> list:
    """The focus nodes of each triple rule evaluation (one entry for each node of each iteration it was run for)."""
    seen: list = []
    original = rules_module._Run._triple_rule
    monkeypatch.setattr(rules_module._Run, "_triple_rule", lambda self, ctx, rule, focus: seen.append(focus) or original(self, ctx, rule, focus))
    return seen


def without_skipping(monkeypatch) -> None:
    monkeypatch.setattr(rules_module._Run, "skip_unchanged", False)


def same(left, right) -> None:
    assert left.inferred == right.inferred and left.iterations == right.iterations and set(left.source_rules) == set(right.source_rules)


def test_a_triple_rule_of_constants_is_run_once_for_each_node(runs, monkeypatch) -> None:
    s = graph(triple_rule("S", None, "ex:seen", "ex:yes"))
    result = apply_rules(chain(), s)
    assert result.iterations == 2 and len(runs) == 9 and len(result.inferred) == 9
    without_skipping(monkeypatch)
    runs.clear()
    assert len(apply_rules(chain(), s).inferred) == 9 and len(runs) == 18  # (the second iteration runs them all again, to find nothing new)


def test_a_triple_rule_that_reads_a_path_is_run_again_when_that_path_changes(runs, monkeypatch) -> None:
    s = graph(
        triple_rule("Copy", None, "ex:r", "[ shnex:pathValues ex:next ]")
        + triple_rule("Over", None, "ex:s", "[ shnex:pathValues ex:r ]")
    )
    d = chain()
    skipped = apply_rules(d, s, source_rules=True)
    assert len(skipped.inferred) == 16
    assert len(runs) == 9 + 9 + 9  # (Copy once; Over when it starts and again when ex:r was added)
    without_skipping(monkeypatch)
    same(skipped, apply_rules(d, s, source_rules=True))


def test_a_triple_rule_whose_focus_nodes_grow_is_run_again(monkeypatch) -> None:
    s = graph(
        "ex:Hire a sh:NodeShape ; sh:targetClass ex:Employee ; sh:rule [ a sh:TripleRule ; sh:predicate sh:x ; sh:object ex:y ] . "
        + triple_rule("Tag", None, "ex:marked", "ex:yes")
        + "ex:Type a sh:NodeShape ; sh:targetClass ex:Employee ; sh:rule [ a sh:TripleRule ; sh:predicate <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> ; sh:object ex:Node ] . "
    )
    d = graph("ex:e1 a ex:Employee . ex:e2 a ex:Employee .")
    skipped = apply_rules(d, s)
    assert sum(1 for t in skipped.inferred if t[1].value.endswith("marked")) == 2  # (the Tag rule is over ex:Node, which the Type rule makes of them)
    without_skipping(monkeypatch)
    same(skipped, apply_rules(d, s))


def test_a_triple_rule_with_an_expression_that_cannot_be_told_is_run_every_iteration(runs) -> None:
    s = graph(triple_rule("Count", None, "ex:n", "[ shnex:count [ shnex:pathValues ex:next ] ]"))
    result = apply_rules(chain(4), s)
    assert result.iterations == 2 and len(runs) == 10  # (5 nodes, 2 iterations)


def test_the_expressions_of_a_rule_are_read_once_not_for_every_node(monkeypatch) -> None:
    s = graph(triple_rule("S", None, "ex:r", "[ shnex:pathValues ex:next ]"))
    d = chain(30)
    reads = []
    original = type(s).objects
    monkeypatch.setattr(type(s), "objects", lambda self, *a, **k: reads.append(a[:2]) or original(self, *a, **k))
    apply_rules(d, s)
    on_the_rule = [r for r in reads if r[1] is not None and getattr(r[1], "value", "").endswith(("subject", "predicate", "object", "pathValues", "focusNode"))]
    assert len(on_the_rule) < 20  # (a handful, not three or four for each of the 31 nodes in each of the two iterations)


def test_the_cached_structure_of_an_expression_is_what_the_graph_says() -> None:
    shapes = graph("ex:e shnex:pathValues ex:p ; shnex:focusNode ex:f .")
    e = E.URIRef("http://example.org/e")
    ctx = SimpleNamespace(cache={}, shapes=shapes)
    assert sorted(E._values(ctx, e, E._n("pathValues"))) == [E.URIRef("http://example.org/p")]
    assert E._expression_predicates(ctx, e) is E._expression_predicates(ctx, e)
    assert {p.value.rsplit("#", 1)[-1] for p in E._expression_predicates(ctx, e)} == {"pathValues", "focusNode"}


# --- random rule sets -------------------------------------------------------------------------------------------------------------------

FORMS = [  # (subject, predicate, object) expressions
    (None, "ex:seen", "ex:yes"),
    (None, "ex:r", "[ shnex:pathValues ex:a ]"),
    (None, "ex:s", "[ shnex:pathValues ex:r ]"),
    (None, "ex:t", "[ shnex:pathValues ( ex:a ex:b ) ]"),
    ("[ shnex:pathValues ex:a ]", "ex:back", "sh:this"),
    (None, "ex:u", "[ shnex:pathValues [ sh:inversePath ex:s ] ]"),
    (None, "ex:w", "[ shnex:count [ shnex:pathValues ex:r ] ]"),
    (None, "ex:x", "[ shnex:pathValues ex:b ; shnex:focusNode [ shnex:pathValues ex:r ] ]"),
]


def random_case(seed: int) -> tuple[StarLayerGraph, StarLayerGraph]:
    rnd = random.Random(seed)
    n = rnd.randint(4, 10)
    d = graph(" ".join(f"ex:n{i} a ex:Node" + "".join(f" ; ex:{p} ex:n{rnd.randrange(n)}" for p in ("a", "b") for _ in range(rnd.choice((0, 1, 2)))) + " ." for i in range(n)))
    parts = [triple_rule(f"R{k}", *FORMS[k]) for k in rnd.sample(range(len(FORMS)), rnd.randint(2, 5))]
    return d, graph("".join(parts))


def test_random_triple_rule_sets_reach_the_same_fixpoint_with_and_without_skipping(monkeypatch) -> None:
    """Also the same error, when a generated rule fails (a focus node expression with several nodes does)."""

    def run(d, s):
        try:
            return apply_rules(d, s, source_rules=True, max_iterations=40), None
        except Exception as error:  # noqa: BLE001
            return None, error

    failed = 0
    for seed in range(100):
        d, s = random_case(seed)
        skipped, error = run(d, s)
        with monkeypatch.context() as m:
            m.setattr(rules_module._Run, "skip_unchanged", False)
            plain, plain_error = run(d, s)
        assert type(error) is type(plain_error) and str(error) == str(plain_error)
        if error is None:
            same(skipped, plain)
        else:
            failed += 1
    assert failed < 60  # (most of the generated rule sets are well formed and were compared)
