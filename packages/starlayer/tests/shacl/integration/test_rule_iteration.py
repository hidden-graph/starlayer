import pyoxigraph as ox
from starlayer.graph import StarGraph
from starlayer.shacl import StarShacl
from starlayer.shacl.engine.terms import to_engine
from tests.support.terms import Namespace

from ._shape_loader import load_shape

EX = Namespace("http://example.org/")


def _build_reach_graph() -> StarGraph:
    g = StarGraph()
    g.add((EX.a, EX.reach, EX.b))
    g.add((EX.b, EX.reach, EX.c))
    g.add((EX.c, EX.reach, EX.d))
    return g


def _build_reach_shapes() -> StarGraph:
    shapes = StarGraph()
    shapes.parse(data=load_shape("rules_reach_sparql.ttl"), format="turtle")
    return shapes


def test_rule_iteration_reaches_fixed_point() -> None:
    shapes = _build_reach_shapes()

    validator = StarShacl(source=shapes)

    # The draft's rule iteration runs the rules to a fixpoint: a -> d needs a
    # second round (a-b-c, b-c-d first give a-c and b-d, then a-d).
    data_iterative = _build_reach_graph()
    before = set(data_iterative)
    inferred = validator.apply_shacl_rules(data_graph=data_iterative)

    assert (EX.a, EX.reach, EX.d) in inferred
    assert set(data_iterative) == before  # the data graph is never changed


def test_rule_iteration_converges_with_cyclic_triple_term_identity() -> None:
    # A cyclic reach graph (4-node cycle) where each derived reach fact is also
    # reified as a triple term. This exercises both fixed-point convergence on
    # a cycle (which could loop unboundedly if identity weren't stable) and
    # triple-term identity (the same (s, ex:reach, o) fact re-derived across
    # iterations must collapse to the same content-addressed value, not
    # duplicate or grow without bound).
    data = StarGraph()
    data.add((EX.a, EX.reach, EX.b))
    data.add((EX.b, EX.reach, EX.c))
    data.add((EX.c, EX.reach, EX.d))
    data.add((EX.d, EX.reach, EX.a))

    shapes = StarGraph()
    shapes.parse(data=load_shape("rules_reach_witness_triple_term.ttl"), format="turtle")

    validator = StarShacl(source=shapes)
    validator.meta_shacl = False
    result = validator.apply_shacl_rules(data_graph=data)

    validator.meta_shacl = False
    validator.rules = True
    assert validator.validate(data_graph=data).conforms is True  # rules, then validation

    # Full transitive closure of a 4-node cycle is all 16 ordered pairs
    # (including self-loops), each reified exactly once - no duplicates.
    witnesses = list(result.triples((None, EX.reachWitness, None)))
    assert len(witnesses) == 16
    distinct = {o for _, _, o in witnesses}
    assert len(distinct) == 16
    assert all(isinstance(o, ox.Triple) and o.predicate == to_engine(EX.reach) for o in distinct)


def test_rule_iteration_converges_on_non_cyclic_multi_branch_diamond() -> None:
    # A diamond DAG (a -> b, a -> c, b -> d, c -> d): two independent paths
    # from a to d. Confirms the fixed-point convergence already proven for a
    # cycle also holds for ordinary branching/merging structure with no
    # cycle at all, and that a-reaches-d (derivable via two distinct paths)
    # appears exactly once, not duplicated per path.
    data = StarGraph()
    data.add((EX.a, EX.reach, EX.b))
    data.add((EX.a, EX.reach, EX.c))
    data.add((EX.b, EX.reach, EX.d))
    data.add((EX.c, EX.reach, EX.d))

    shapes = _build_reach_shapes()

    validator = StarShacl(source=shapes)
    validator.meta_shacl = False
    inferred = validator.apply_shacl_rules(data_graph=data)

    a_reaches = {o for _, _, o in data.triples((EX.a, EX.reach, None))} | {o for _, _, o in inferred.triples((EX.a, EX.reach, None))}
    assert a_reaches == {EX.b, EX.c, EX.d}
    assert len(list(inferred.triples((EX.a, EX.reach, EX.d)))) == 1


def _build_linear_chain(length: int) -> StarGraph:
    g = StarGraph()
    for i in range(length):
        g.add((EX[f"n{i}"], EX.base, EX[f"n{i + 1}"]))
        g.add((EX[f"n{i}"], EX.reach, EX[f"n{i + 1}"]))
    return g


# rules_reach_linear_sparql.ttl's immutable-base-relation join grows ex:reach
# by exactly one hop per rule iteration, so "iterations needed" == "chain
# length". The iteration cap (max_iterations, default 1000) is not an option of
# validate(); the tests use the engine's apply_rules directly with a small cap. The triple cap (max_triples, default 5,000,000) is
# a public apply_rules() option too (tests/shacl/unit/test_internal_engine_limits.py); here the engine default is overridden with None.
def _linear_rules(data, max_iterations=1000, max_triples=None):
    from starlayer.shacl.engine.rules import apply_rules

    shapes = StarGraph()
    shapes.parse(data=load_shape("rules_reach_linear_sparql.ttl"), format="turtle")
    return apply_rules(data, shapes, max_iterations=max_iterations, max_triples=max_triples)


def test_rule_iteration_converges_within_iteration_limit() -> None:
    length = 3
    data = _build_linear_chain(length)
    result = _linear_rules(data, max_iterations=length + 2)
    assert tuple(to_engine(t) for t in (EX.n0, EX.reach, EX[f"n{length}"])) in result.inferred


def test_rule_iteration_raises_when_exceeding_iteration_limit() -> None:
    from tests.support.errors import raises_kind

    data = _build_linear_chain(10)
    with raises_kind("limit", match="fixpoint"):
        _linear_rules(data, max_iterations=3)


def test_engine_triple_cap_raises_rule_error_and_no_cap_is_the_default() -> None:
    from tests.support.errors import raises_kind

    data = _build_linear_chain(10)
    with raises_kind("limit", match="triples inferred"):
        _linear_rules(data, max_triples=5)
    assert len(_linear_rules(data).inferred) > 5  # no cap by default
    assert len(_linear_rules(data, max_triples=1000).inferred) > 5
