"""
tests/unit/test_infer.py

Coverage for StarGraph.infer(), which formalizes the manual
owlrl.DeductiveClosure workflow shown in docs/guides/02.06-graph-inferencing-using-rdf-rdfs-and-owl-2-rl.ipynb
into real API. Per this project's own testing discipline (starlayer.sparql/CLAUDE.md:
"any new query/update shape needs an execution-comparison test, not just a
structural one"), every test here compares infer()'s output against owlrl
itself run directly - owlrl is the oracle, since plain rdflib has no
entailment of its own to compare against.

Requires the `reasoning` extra: pip install -e ".[reasoning]"
"""

import pyoxigraph as ox
import pytest
from pyoxigraph import NamedNode
from rdflib import Graph
from starlayer.errors import ExecutionError
from starlayer.graph import OWL, RDF, RDFS, Namespace, StarGraph
from starlayer.graph.entailment import ENTAILMENT

try:
    import owlrl
    _OWLRL_AVAILABLE = True
except ImportError:
    _OWLRL_AVAILABLE = False

owlrl_extra = pytest.mark.skipif(
    not _OWLRL_AVAILABLE,
    reason='owlrl not installed — install with: pip install -e ".[reasoning]"',
)

EX = Namespace("http://example.org/")
REIFIES = NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#reifies")



from starlayer.graph.rdflib_bridge import foreign_to_engine  # noqa: E402
from tests.support.entailment import entail


def _expand_to_fixpoint(semantics, graph):
    """owlrl to a fixpoint. One pass is not a closure (its axiomatic triples are typed rdfs:Resource only on the next
    pass), and infer() repeats it until nothing changes (GitHub issue #97)."""
    expanded = graph if isinstance(graph, Graph) else graph.to_rdflib()  # owlrl speaks rdflib; a StarGraph gets the closure copied back
    for _ in range(8):
        size = len(expanded)
        owlrl.DeductiveClosure(semantics).expand(expanded)
        if len(expanded) == size:
            break
    if expanded is not graph:
        graph.extend([tuple(foreign_to_engine(term) for term in triple) for triple in expanded])


def _rdfs_graph() -> StarGraph:
    g = StarGraph()
    g.bind("ex", EX)
    g.add((EX.Dog, RDFS.subClassOf, EX.Animal))
    g.add((EX.fido, RDF.type, EX.Dog))
    return g


@owlrl_extra
class TestInferRdfs:
    def test_matches_owlrl_run_directly(self) -> None:
        g = _rdfs_graph()

        closed = entail(g, ENTAILMENT.RDFS).infer()

        oracle = g
        _expand_to_fixpoint(owlrl.RDFS_Semantics, oracle)

        assert set(closed) == set(oracle)

    def test_entails_the_subclass_type(self) -> None:
        closed = entail(_rdfs_graph(), ENTAILMENT.RDFS).infer()
        assert (EX.fido, RDF.type, EX.Animal) in closed

    def test_returns_a_new_graph_original_untouched(self) -> None:
        g = _rdfs_graph()
        before = set(g)

        closed = entail(g, ENTAILMENT.RDFS).infer()

        assert set(g) == before
        assert closed is not g
        assert isinstance(closed, StarGraph)

    def test_target_graph_receives_entailed_triples_without_being_cleared(self) -> None:
        g = _rdfs_graph()
        target = StarGraph()
        target.bind("ex", EX)
        target.add((EX.someone, EX.marker, EX.value))

        result = entail(g, ENTAILMENT.RDFS).infer(target_graph=target)

        assert result is target
        assert (EX.someone, EX.marker, EX.value) in result
        assert (EX.fido, RDF.type, EX.Animal) in result

    def test_target_graph_must_be_a_starlayergraph(self) -> None:
        with pytest.raises(TypeError, match="StarGraph"):
            entail(_rdfs_graph(), ENTAILMENT.RDFS).infer(target_graph=Graph())

    def test_unsupported_entailment_raises(self) -> None:
        with pytest.raises(ExecutionError, match="bogus") as info:
            entail(_rdfs_graph(), "bogus").infer()
        assert info.value.kind == "unsupported"


class TestInferRdf:
    """ENTAILMENT.RDF is implemented natively (no owlrl dependency) - see
    _infer_rdf_before_and_delta()'s own docstring for the exact rules
    (rdfD2 + the finite RDF axiomatic triples actually relevant to the
    data) and the deliberately-deferred rdfD1/rdfD1a scope reduction.
    No owlrl oracle to compare against here (unlike every other class in
    this file) since this regime needs no reasoner at all - the oracle is
    the spec's own small, fixed rule set, applied by hand below.
    """

    def test_every_used_predicate_gets_property_typed(self) -> None:
        g = StarGraph()
        g.bind("ex", EX)
        g.add((EX.alice, EX.knows, EX.bob))

        closed = entail(g, ENTAILMENT.RDF).infer()

        assert (EX.knows, RDF.type, RDF.Property) in closed

    def test_does_not_duplicate_an_already_asserted_property_type(self) -> None:
        g = StarGraph()
        g.bind("ex", EX)
        g.add((EX.alice, EX.knows, EX.bob))
        g.add((EX.knows, RDF.type, RDF.Property))

        delta = set(entail(g, ENTAILMENT.RDF).infer(mode="delta"))

        # The already-asserted fact itself isn't re-derived as "new" -
        # but using rdf:type as a predicate here (to assert it) is itself
        # a distinct, genuinely new rdfD2 trigger: rdf:type is now also a
        # "predicate used in the graph", so rdf:type rdf:type rdf:Property
        # is correctly entailed too (also one of the fixed RDF axiomatic
        # triples, independently of rdfD2) - not a bug, a second real
        # entailment from the same added triple.
        assert (EX.knows, RDF.type, RDF.Property) not in delta
        assert delta == {(RDF.type, RDF.type, RDF.Property)}

    def test_axiomatic_triples_only_for_terms_actually_present(self) -> None:
        g = StarGraph()
        g.bind("ex", EX)
        g.add((EX.list1, RDF.first, EX.a))
        g.add((EX.list1, RDF.rest, RDF.nil))
        g.add((EX.x, RDF._1, EX.y))

        delta = set(entail(g, ENTAILMENT.RDF).infer(mode="delta"))

        assert delta == {
            (RDF.first, RDF.type, RDF.Property),
            (RDF.rest, RDF.type, RDF.Property),
            (RDF.nil, RDF.type, RDF.List),
            (RDF._1, RDF.type, RDF.Property),
            # The entailed triples use rdf:type as a predicate (closure, issue #83).
            (RDF.type, RDF.type, RDF.Property),
        }
        # None of the OTHER fixed axiomatic terms (subject/predicate/
        # object/reifies/value) appear, since none of them were actually
        # used in this graph's own data.
        assert (RDF.subject, RDF.type, RDF.Property) not in delta
        assert (REIFIES, RDF.type, RDF.Property) not in delta

    def test_returns_a_new_graph_original_untouched(self) -> None:
        g = StarGraph()
        g.bind("ex", EX)
        g.add((EX.alice, EX.knows, EX.bob))
        before = set(g)

        closed = entail(g, ENTAILMENT.RDF).infer()

        assert set(g) == before
        assert closed is not g

    def test_in_place_mutates_self(self) -> None:
        g = StarGraph()
        g.bind("ex", EX)
        g.add((EX.alice, EX.knows, EX.bob))

        view = entail(g, ENTAILMENT.RDF)
        result = view.infer(mode="in-place")

        assert result is view
        assert (EX.knows, RDF.type, RDF.Property) in g


@owlrl_extra
class TestInferOwlRl:
    def test_owl_rl_entailment_entails_beyond_plain_rdfs(self) -> None:
        # owl:equivalentClass is an OWL construct with no RDFS-only analogue -
        # a plain "rdfs" entailment run should not entail fido's Animal
        # membership through it, but "owl-rl" should.
        g = StarGraph()
        g.bind("ex", EX)
        g.add((EX.Dog, OWL.equivalentClass, EX.Canine))
        g.add((EX.fido, RDF.type, EX.Canine))

        rdfs_only = entail(g, ENTAILMENT.RDFS).infer()
        owl_rl = entail(g, ENTAILMENT["OWL-RDF-Based"]).infer()

        assert (EX.fido, RDF.type, EX.Dog) not in rdfs_only
        assert (EX.fido, RDF.type, EX.Dog) in owl_rl

    def test_matches_owlrl_run_directly(self) -> None:
        g = StarGraph()
        g.bind("ex", EX)
        g.add((EX.Dog, OWL.equivalentClass, EX.Canine))
        g.add((EX.fido, RDF.type, EX.Canine))

        closed = entail(g, ENTAILMENT["OWL-RDF-Based"]).infer()

        oracle = g
        _expand_to_fixpoint(owlrl.OWLRL_Semantics, oracle)

        assert set(closed) == set(oracle)


@owlrl_extra
class TestInferDelta:
    def test_delta_excludes_originals_includes_new_facts(self) -> None:
        g = _rdfs_graph()

        delta = entail(g, ENTAILMENT.RDFS).infer(mode="delta")

        assert (EX.Dog, RDFS.subClassOf, EX.Animal) not in delta
        assert (EX.fido, RDF.type, EX.Dog) not in delta
        assert (EX.fido, RDF.type, EX.Animal) in delta

    def test_original_decomposed_union_delta_equals_closure(self) -> None:
        from starlayer.graph.rdflib_bridge import decompose as _decompose

        g = _rdfs_graph()

        closure = entail(g, ENTAILMENT.RDFS).infer(mode="full")
        delta = entail(g, ENTAILMENT.RDFS).infer(mode="delta")
        original_decomposed = _decompose(g)

        assert set(closure) == {tuple(foreign_to_engine(term) for term in t) for t in original_decomposed} | set(delta)

    def test_target_graph_receives_only_delta_without_being_cleared(self) -> None:
        g = _rdfs_graph()
        target = StarGraph()
        target.bind("ex", EX)
        target.add((EX.someone, EX.marker, EX.value))

        result = entail(g, ENTAILMENT.RDFS).infer(mode="delta", target_graph=target)

        assert result is target
        assert (EX.someone, EX.marker, EX.value) in result
        assert (EX.fido, RDF.type, EX.Animal) in result
        assert (EX.Dog, RDFS.subClassOf, EX.Animal) not in result

    def test_triple_term_case_still_correct(self) -> None:
        # Mirrors TestInferWithTripleTerms.test_matches_owlrl_run_on_the_same_decomposition -
        # isomorphic(), not raw equality, for the same _decompose()-mints-a-
        # fresh-BNode-per-call reason.
        from starlayer.graph.compare import isomorphic
        from starlayer.graph.rdflib_bridge import decompose as _decompose
        from starlayer.graph.rdflib_bridge import (
            decomposition_nodes,
            drop_decomposition,
        )

        g = _rdfs_graph()
        g.add((EX.claim, REIFIES, ox.Triple(EX.alice, EX.knows, EX.bob)))

        delta = entail(g, ENTAILMENT.RDFS).infer(mode="delta")

        oracle_before = _decompose(g)
        oracle_after = Graph()
        for t in oracle_before:
            oracle_after.add(t)
        _expand_to_fixpoint(owlrl.RDFS_Semantics, oracle_after)
        oracle_before_set = set(oracle_before)
        oracle_delta = StarGraph()
        # entailments about the synthetic triple-term placeholders are not entailments about the user's graph
        for t in drop_decomposition((t for t in oracle_after if t not in oracle_before_set), decomposition_nodes(oracle_before)):
            oracle_delta.add(tuple(foreign_to_engine(term) for term in t))

        assert isomorphic(delta, oracle_delta)
        assert len(delta) == len(oracle_delta)

    def test_unsupported_mode_raises(self) -> None:
        with pytest.raises(ValueError, match="bogus"):
            entail(_rdfs_graph(), ENTAILMENT.RDFS).infer(mode="bogus")


@owlrl_extra
class TestInferWithTripleTerms:
    def test_does_not_crash_and_still_entails_plain_rdfs_facts(self) -> None:
        # owlrl's RDFS closure asserts "x rdf:type rdfs:Resource" for every
        # term seen anywhere in a triple, including subject position - a
        # triple term is never legal there under RDF 1.2, so infer() must
        # decompose it first (see infer()'s own docstring) rather than
        # handing owlrl a graph owlrl would otherwise crash on.
        g = _rdfs_graph()
        g.add((EX.claim, REIFIES, ox.Triple(EX.alice, EX.knows, EX.bob)))

        closed = entail(g, ENTAILMENT.RDFS).infer()

        assert (EX.fido, RDF.type, EX.Animal) in closed

    def test_original_triple_term_is_preserved_not_decomposed(self) -> None:
        # The whole point of decomposing before handing the graph to owlrl
        # is to avoid the crash - not to leak that internal representation
        # into the output. self's own triples (including the real
        # TripleTerm) are copied into the closure as-is; only the
        # newly-*entailed* portion can still be decomposed (see the next
        # test, and infer()'s own docstring for exactly why that part is
        # unavoidable).
        g = _rdfs_graph()
        tt = ox.Triple(EX.alice, EX.knows, EX.bob)
        g.add((EX.claim, REIFIES, tt))

        closed = entail(g, ENTAILMENT.RDFS).infer()

        assert (EX.claim, REIFIES, tt) in closed

    def test_delta_matches_owlrl_run_on_the_same_decomposition(self) -> None:
        # _decompose() mints a *fresh* BNode per call for the triple term's
        # synthetic identity (by design - see its own docstring), so calling
        # it a second time here for the oracle yields a structurally
        # identical but label-different graph from what infer() produced
        # internally - compare via isomorphic(), not raw set equality.
        # Comparing the *delta* specifically (not the whole closure, which
        # now preserves the real triple term for its own portion - see the
        # previous test) is the correct oracle comparison for the part that
        # genuinely still goes through decomposition.
        from starlayer.graph.compare import isomorphic
        from starlayer.graph.rdflib_bridge import decompose as _decompose
        from starlayer.graph.rdflib_bridge import (
            decomposition_nodes,
            drop_decomposition,
        )

        g = _rdfs_graph()
        g.add((EX.claim, REIFIES, ox.Triple(EX.alice, EX.knows, EX.bob)))

        delta = entail(g, ENTAILMENT.RDFS).infer(mode="delta")

        oracle_before = _decompose(g)
        oracle_after = Graph()
        for t in oracle_before:
            oracle_after.add(t)
        _expand_to_fixpoint(owlrl.RDFS_Semantics, oracle_after)
        oracle_before_set = set(oracle_before)
        oracle_delta = StarGraph()
        # entailments about the synthetic triple-term placeholders are not entailments about the user's graph
        for t in drop_decomposition((t for t in oracle_after if t not in oracle_before_set), decomposition_nodes(oracle_before)):
            oracle_delta.add(tuple(foreign_to_engine(term) for term in t))

        assert isomorphic(delta, oracle_delta)
        assert len(delta) == len(oracle_delta)

    def test_closure_equals_self_triples_union_delta(self) -> None:
        # Two separate infer() calls, each decomposing self independently -
        # the delta portion of each mints its own fresh BNode for the
        # triple term (same reason as the tests above), so compare via
        # isomorphic() rather than raw set equality.
        from starlayer.graph.compare import isomorphic

        g = _rdfs_graph()
        g.add((EX.claim, REIFIES, ox.Triple(EX.alice, EX.knows, EX.bob)))

        closure = entail(g, ENTAILMENT.RDFS).infer(mode="full")
        delta = entail(g, ENTAILMENT.RDFS).infer(mode="delta")

        union = StarGraph()
        for t in g:
            union.add(t)
        for t in delta:
            union.add(t)

        assert isomorphic(closure, union)
        assert len(closure) == len(union)


@owlrl_extra
class TestInferCombinedRegime:
    def _domain_graph(self) -> StarGraph:
        g = StarGraph()
        g.bind("ex", EX)
        g.add((EX.a, EX.p, EX.b))
        g.add((EX.p, RDFS.domain, EX.C))
        return g

    def test_combined_is_a_real_superset_of_owl_rl_alone(self) -> None:
        # OWLRL_Semantics.rules() never calls RDFS_Semantics.rules() -
        # confirmed live - so universal rdfs:Resource typing only shows up
        # once RDFS's own rules run alongside OWL-RL's.
        owl_rl_only = entail(self._domain_graph(), ENTAILMENT["OWL-RDF-Based"]).infer()
        combined = entail(self._domain_graph(), {ENTAILMENT.RDFS, ENTAILMENT["OWL-RDF-Based"]}).infer()

        assert (EX.a, RDF.type, RDFS.Resource) not in owl_rl_only
        assert (EX.a, RDF.type, RDFS.Resource) in combined

    def test_matches_owlrl_run_directly(self) -> None:
        g = self._domain_graph()

        closed = entail(g, {ENTAILMENT.RDFS, ENTAILMENT["OWL-RDF-Based"]}).infer()

        oracle = g
        _expand_to_fixpoint(owlrl.RDFS_OWLRL_Semantics, oracle)

        assert set(closed) == set(oracle)


@owlrl_extra
class TestInferCombinedWithRdf:
    """ENTAILMENT.RDF combines freely with RDFS/OWL-RDF-Based (any subset,
    including all three at once) - the native RDF delta is unioned with
    whatever the owlrl-backed regime(s) entail. Uses rdf:first/rdf:rest/
    rdf:nil data specifically: RDFS alone does NOT entail
    ``rdf:nil rdf:type rdf:List`` (confirmed empirically - it has no rule
    touching rdf:List at all), unlike rdfD2's own property-typing effect
    which RDFS's rdfs6 reflexivity already happens to subsume for any
    predicate - so this is a real case where the union adds something the
    owlrl side alone would not, not a trivially-already-equal result.
    """

    def _list_and_subclass_graph(self) -> StarGraph:
        g = StarGraph()
        g.bind("ex", EX)
        g.add((EX.list1, RDF.first, EX.a))
        g.add((EX.list1, RDF.rest, RDF.nil))
        g.add((EX.Dog, RDFS.subClassOf, EX.Animal))
        g.add((EX.fido, RDF.type, EX.Dog))
        return g

    def test_rdf_plus_rdfs_unions_both_deltas(self) -> None:
        g = self._list_and_subclass_graph()

        combined = set(entail(g, {ENTAILMENT.RDF, ENTAILMENT.RDFS}).infer(mode="delta"))

        # Present only via the native RDF side:
        assert (RDF.nil, RDF.type, RDF.List) in combined
        # Present only via the RDFS side:
        assert (EX.fido, RDF.type, EX.Animal) in combined

    def test_rdf_plus_owl_rl_unions_both_deltas(self) -> None:
        g = self._list_and_subclass_graph()
        g.add((EX.Dog, OWL.disjointWith, EX.Cat))

        combined = set(entail(g, {ENTAILMENT.RDF, ENTAILMENT["OWL-RDF-Based"]}).infer(mode="delta"))

        assert (RDF.nil, RDF.type, RDF.List) in combined
        # OWL-RL-only entailment (owl:sameAs reflexivity over named
        # individuals actually in the data) confirms the owlrl side
        # really ran, not just the native RDF side alone. Note: universal
        # owl:Thing typing is NOT produced by OWL-RL alone - confirmed
        # empirically - only by RDFS+OWL-RL combined (see
        # test_all_three_combined below), so it can't be used here.
        assert (EX.Dog, OWL.sameAs, EX.Dog) in combined

    def test_all_three_combined(self) -> None:
        g = self._list_and_subclass_graph()
        g.add((EX.Dog, OWL.disjointWith, EX.Cat))

        combined = set(entail(g, {ENTAILMENT.RDF, ENTAILMENT.RDFS, ENTAILMENT["OWL-RDF-Based"]}).infer(mode="delta"))

        assert (RDF.nil, RDF.type, RDF.List) in combined
        assert (EX.fido, RDF.type, EX.Animal) in combined
        assert (EX.fido, RDF.type, OWL.Thing) in combined

    def test_rdf_alone_in_a_set_is_unchanged(self) -> None:
        # regimes == {ENTAILMENT.RDF} alone must still behave exactly as
        # it did before this combining logic was added - no owlrl import,
        # no merge step.
        g = StarGraph()
        g.bind("ex", EX)
        g.add((EX.alice, EX.knows, EX.bob))

        delta = set(entail(g, {ENTAILMENT.RDF}).infer(mode="delta"))

        # rdf:type, the predicate of the entailed triple, is typed too (closure, issue #83).
        assert delta == {(EX.knows, RDF.type, RDF.Property), (RDF.type, RDF.type, RDF.Property)}

    def test_owl_direct_combined_with_rdf_still_raises(self) -> None:
        g = self._list_and_subclass_graph()

        with pytest.raises(ValueError, match="Unsupported entailment regime combination"):
            entail(g, {ENTAILMENT.RDF, ENTAILMENT["OWL-Direct"]}).infer()


@owlrl_extra
class TestInferInPlace:
    def test_mutates_and_returns_self(self) -> None:
        g = _rdfs_graph()
        before = len(g)

        view = entail(g, ENTAILMENT.RDFS)
        result = view.infer(mode="in-place")

        assert result is view
        assert len(g) > before
        assert (EX.fido, RDF.type, EX.Animal) in g

    def test_target_graph_with_in_place_raises(self) -> None:
        g = _rdfs_graph()
        target = StarGraph()
        with pytest.raises(ValueError, match="target_graph"):
            entail(g, ENTAILMENT.RDFS).infer(mode="in-place", target_graph=target)


    def test_triple_term_bearing_self_preserves_the_real_triple_term(self) -> None:
        g = _rdfs_graph()
        tt = ox.Triple(EX.alice, EX.knows, EX.bob)
        g.add((EX.claim, REIFIES, tt))

        view = entail(g, ENTAILMENT.RDFS)
        result = view.infer(mode="in-place")

        assert result is view
        assert (EX.claim, REIFIES, tt) in g
        assert (EX.fido, RDF.type, EX.Animal) in g

    def test_matches_mode_delta_merged_into_self(self) -> None:
        g_in_place = _rdfs_graph()
        g_delta_source = _rdfs_graph()
        original = set(g_delta_source)
        delta = entail(g_delta_source, ENTAILMENT.RDFS).infer(mode="delta")

        entail(g_in_place, ENTAILMENT.RDFS).infer(mode="in-place")

        assert set(g_in_place) == original | set(delta)

    def test_unsupported_entailment_still_raises(self) -> None:
        with pytest.raises(ExecutionError, match="bogus"):
            entail(_rdfs_graph(), "bogus").infer(mode="in-place")
