"""
tests/unit/test_entailment.py

End-to-end coverage for StarLayerGraph.query(..., entailment=...) - a
per-query choice, not a graph-level setting (one graph can be queried with
different, or no, entailment on different calls). See
packages/sparql/tests/unit/test_entailment_rdf.py and test_entailment_rdfs.py
for the pure rewrite functions' own unit coverage; this file exercises all
three supported values through the real StarLayerGraph.query() path.

entailment=ENTAILMENT.RDF rewrites the query at query time (starlayer.sparql.entailment_rdf,
wired in via query_cache.py::prepare_query_cached) - no data copy. Covers
just rdfD2 (every predicate used anywhere is entailed rdf:type rdf:Property) -
see entailment_rdf.py's own module docstring for exactly what's covered and
why, and its scoping boundary (only triggers for the specific class
rdf:Property, not a variable class).
entailment=ENTAILMENT.RDFS rewrites the query at query time (starlayer.sparql.entailment_rdfs,
wired in via query_cache.py::prepare_query_cached) - no data copy. Covers the
full RDFS ruleset's "data" rules (subClassOf/subPropertyOf transitivity,
subclass/domain/range-driven type entailment, subproperty entailment) -
deliberately not the "vocabulary-level" rules (universal rdfs:Resource
typing, the fixed axiomatic triples) - see entailment_rdfs.py's own
module docstring for exactly what's covered and why.
entailment=ENTAILMENT["OWL-RDF-Based"] queries a materialized RDFS/OWL-RL closure (via infer()),
cached on the graph (self._owl_rl_cache) and reused across calls according to
the separate cache= kwarg ("auto" (default) recomputes only after a real
mutation, tracked via self._mutation_generation/_on_mutated(); "drop"
uses a current kept copy and then keeps none; "no-refresh" reuses whatever is cached no matter what,
computing only when nothing is cached yet - see TestEntailmentOwlRlCaching).

Per this project's own testing discipline (starlayer.sparql/CLAUDE.md: "any new
query/update shape needs an execution-comparison test, not just a
structural one"), several tests compare entailment=ENTAILMENT.RDFS results directly
against entailment=ENTAILMENT["OWL-RDF-Based"] (or StarLayerGraph.infer()'s materialized
closure) - a convenient, already-tested oracle for "what should RDFS
entailment produce over this data", without needing a live owlrl call in
every test.
"""

import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import StarEntailment, StarLayerGraph
from starlayer.graph.entailment import ENTAILMENT
from tests.support.terms import RDF, RDFS, Namespace

EX = Namespace("http://example.org/")

_DATA = """
    @prefix ex: <http://example.org/> .
    @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
    ex:Manager rdfs:subClassOf ex:Employee .
    ex:alice a ex:Manager .
"""

_QUERY = "PREFIX ex: <http://example.org/> SELECT ?x WHERE { ?x a ex:Employee }"


def _graph() -> StarLayerGraph:
    g = StarLayerGraph()
    g.bind("ex", EX)
    g.parse(data=_DATA, format="turtle")
    return g


class TestEntailmentIsPerQueryNotPerGraph:
    def test_unsupported_entailment_raises(self):
        with pytest.raises(ExecutionError, match="Unsupported entailment regime") as info:
            _graph().query(_QUERY, entailment="owl")
        assert info.value.kind == "unsupported" and info.value.context == "entailment regime"

    def test_a_value_that_is_not_text_or_an_iri_is_a_type_error(self):
        with pytest.raises(TypeError, match="entailment regime"):
            _graph().query(_QUERY, entailment=5)

    def test_a_near_miss_names_the_closest_regime(self):
        with pytest.raises(ExecutionError, match="did you mean 'http://www.w3.org/ns/entailment/RDFS'"):
            _graph().query(_QUERY, entailment="http://www.w3.org/ns/entailment/RDFs")





    def test_one_graph_answers_different_entailment_per_call(self):
        g = _graph()
        assert list(g.query(_QUERY)) == []
        assert [r.x.value for r in g.query(_QUERY, entailment=ENTAILMENT.RDFS)] == [EX.alice.value]
        assert [r.x.value for r in g.query(_QUERY, entailment=ENTAILMENT["OWL-RDF-Based"])] == [EX.alice.value]
        # plain again - not left in a rewritten/materialized state by the
        # earlier calls, since entailment is per-call, not sticky
        assert list(g.query(_QUERY)) == []


class TestQueryTimeRdfsRewrite:
    def test_plain_query_misses_the_subclass_fact(self):
        assert list(_graph().query(_QUERY)) == []

    def test_entailment_rdfs_finds_the_subclass_fact(self):
        rows = _graph().query(_QUERY, entailment=ENTAILMENT.RDFS)
        assert [r.x.value for r in rows] == [EX.alice.value]

    def test_no_data_is_copied_or_added(self):
        g = _graph()
        before = len(g)
        list(g.query(_QUERY, entailment=ENTAILMENT.RDFS))
        assert len(g) == before == 2

    def test_repeated_call_hits_the_prepared_query_cache_and_stays_correct(self):
        g = _graph()
        first = [r.x.value for r in g.query(_QUERY, entailment=ENTAILMENT.RDFS)]
        second = [r.x.value for r in g.query(_QUERY, entailment=ENTAILMENT.RDFS)]
        assert first == second == [EX.alice.value]

    def test_matches_infer_oracle_for_a_richer_hierarchy(self):
        g = _graph()
        g.add((EX.Employee, RDFS.subClassOf, EX.Person))
        q = "PREFIX ex: <http://example.org/> SELECT ?x WHERE { ?x a ex:Person }"

        rewritten = {r.x.value for r in g.query(q, entailment=ENTAILMENT.RDFS)}

        oracle = g.infer(entailment=ENTAILMENT.RDFS)
        materialized = {s.value for s in oracle.subjects(RDF.type, EX.Person)}

        assert rewritten == materialized == {EX.alice.value}

    def test_domain_entailment(self):
        g = StarLayerGraph()
        g.bind("ex", EX)
        g.parse(data="""
            @prefix ex: <http://example.org/> .
            @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
            ex:worksAt rdfs:domain ex:Person .
            ex:alice ex:worksAt ex:Acme .
        """, format="turtle")
        q = "PREFIX ex: <http://example.org/> SELECT ?x WHERE { ?x a ex:Person }"

        rewritten = {r.x.value for r in g.query(q, entailment=ENTAILMENT.RDFS)}

        oracle = g.infer(entailment=ENTAILMENT.RDFS)
        materialized = {s.value for s in oracle.subjects(RDF.type, EX.Person)}

        assert rewritten == materialized == {EX.alice.value}

    def test_range_entailment(self):
        g = StarLayerGraph()
        g.bind("ex", EX)
        g.parse(data="""
            @prefix ex: <http://example.org/> .
            @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
            ex:worksAt rdfs:range ex:Organization .
            ex:alice ex:worksAt ex:Acme .
        """, format="turtle")
        q = "PREFIX ex: <http://example.org/> SELECT ?x WHERE { ?x a ex:Organization }"

        rewritten = {r.x.value for r in g.query(q, entailment=ENTAILMENT.RDFS)}

        oracle = g.infer(entailment=ENTAILMENT.RDFS)
        materialized = {s.value for s in oracle.subjects(RDF.type, EX.Organization)}

        assert rewritten == materialized == {EX.Acme.value}

    def test_subproperty_entailment(self):
        g = StarLayerGraph()
        g.bind("ex", EX)
        g.parse(data="""
            @prefix ex: <http://example.org/> .
            @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
            ex:hasParent rdfs:subPropertyOf ex:hasRelative .
            ex:alice ex:hasParent ex:bob .
        """, format="turtle")
        q = "PREFIX ex: <http://example.org/> SELECT ?x WHERE { ex:alice ex:hasRelative ?x }"

        rewritten = {r.x.value for r in g.query(q, entailment=ENTAILMENT.RDFS)}

        oracle = g.infer(entailment=ENTAILMENT.RDFS)
        materialized = {o.value for o in oracle.objects(EX.alice, EX.hasRelative)}

        assert rewritten == materialized == {EX.bob.value}


class TestQueryTimeRdfEntailment:
    """entailment=ENTAILMENT.RDF - the SPARQL spec's RDF Entailment regime (one step
    weaker than RDFS): rdfD2 only, "every predicate used anywhere is
    entailed rdf:type rdf:Property" - see starlayer.sparql.entailment_rdf's own
    module docstring for the full scope and why. Pure unit coverage of the
    rewrite itself lives in packages/sparql/tests/unit/test_entailment_rdf.py;
    this class exercises it through the real StarLayerGraph.query() path.
    """

    def test_plain_query_misses_the_fact(self):
        g = _graph()
        q = "PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> SELECT ?p WHERE { ?p a rdf:Property }"
        assert list(g.query(q)) == []

    def test_entailment_rdf_finds_predicates_used_in_the_graph(self):
        g = _graph()
        q = "PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> SELECT ?p WHERE { ?p a rdf:Property }"
        rows = {r.p.value for r in g.query(q, entailment=ENTAILMENT.RDF)}
        # _DATA uses rdfs:subClassOf and rdf:type (via "a") as predicates
        assert rows == {RDFS.subClassOf.value, RDF.type.value}

    def test_no_data_is_copied_or_added(self):
        g = _graph()
        before = len(g)
        q = "PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> SELECT ?p WHERE { ?p a rdf:Property }"
        list(g.query(q, entailment=ENTAILMENT.RDF))
        assert len(g) == before

    def test_variable_class_query_is_not_rewritten(self):
        # rdfD2 only fires for the specific, bound class rdf:Property - a
        # generic ?p a ?c query is untouched (see entailment_rdf.py's own
        # module docstring for why this boundary exists).
        g = _graph()
        q = "SELECT ?x ?c WHERE { ?x a ?c }"
        plain = {(r.x.value, r.c.value) for r in g.query(q)}
        rewritten = {(r.x.value, r.c.value) for r in g.query(q, entailment=ENTAILMENT.RDF)}
        assert plain == rewritten == {(EX.alice.value, EX.Manager.value)}


class TestEntailmentOwlRl:
    def test_no_data_is_copied_or_added_to_self(self):
        g = _graph()
        before = len(g)
        list(g.query(_QUERY, entailment=ENTAILMENT["OWL-RDF-Based"]))
        assert len(g) == before == 2

    def test_matches_rdfs_rewrite_for_the_subclass_case(self):
        g = _graph()
        via_rewrite = [r.x.value for r in g.query(_QUERY, entailment=ENTAILMENT.RDFS)]
        via_materialization = [r.x.value for r in g.query(_QUERY, entailment=ENTAILMENT["OWL-RDF-Based"])]
        assert via_rewrite == via_materialization == [EX.alice.value]

    def test_covers_owl_constructs_rdfs_rewrite_cannot(self):
        g = StarLayerGraph()
        g.bind("ex", EX)
        g.parse(data="""
            @prefix ex: <http://example.org/> .
            @prefix owl: <http://www.w3.org/2002/07/owl#> .
            ex:Manager owl:equivalentClass ex:TeamLead .
            ex:alice a ex:Manager .
        """, format="turtle")
        q = "PREFIX ex: <http://example.org/> SELECT ?x WHERE { ?x a ex:TeamLead }"

        assert list(g.query(q, entailment=ENTAILMENT.RDFS)) == []
        assert [r.x.value for r in g.query(q, entailment=ENTAILMENT["OWL-RDF-Based"])] == [EX.alice.value]

    def test_default_infer_changed_mode_reflects_a_mutation_in_between(self):
        # the default cache="auto" mode recomputes after a real mutation
        # - no explicit "re-run reasoning" step needed after a graph edit.
        g = _graph()
        assert [r.x.value for r in g.query(_QUERY, entailment=ENTAILMENT["OWL-RDF-Based"])] == [EX.alice.value]

        g.add((EX.bob, RDF.type, EX.Manager))
        rows = sorted(r.x.value for r in g.query(_QUERY, entailment=ENTAILMENT["OWL-RDF-Based"]))
        assert rows == [EX.alice.value, EX.bob.value]


class TestEntailmentOwlRlCaching:





    def test_unsupported_infer_mode_raises(self):
        g = _graph()
        with pytest.raises(ValueError, match="bogus"):
            g.query(_QUERY, entailment=StarEntailment(ENTAILMENT["OWL-RDF-Based"], cache="bogus"))

    def test_a_bad_cache_raises_without_entailment_too(self):
        # the cache value is checked on every path, also when there is no regime and so no copy to keep
        g = _graph()
        with pytest.raises(ValueError, match="cache must be one of"):
            list(g.query(_QUERY, entailment=StarEntailment(cache="bogus")))


class TestEntailmentOwlRlUnionDesign:
    """Phase D: entailment=ENTAILMENT["OWL-RDF-Based"] queries the live union of self and a
    small cached delta, instead of caching a full closure copy - see
    _UnionForQuery and query()'s owl-rl branch."""

    def test_property_path_query_has_no_duplicate_rows(self):
        # Regression test for a real, deterministic bug in plain rdflib's
        # ReadOnlyGraphAggregate: it evaluates a property-path predicate by
        # calling p.eval() once per *member* graph rather than once against
        # the union as a whole, doubling every path-matched result for a
        # 2-member aggregate (see _UnionForQuery's own docstring). Compare
        # against a flattened oracle (self ∪ delta merged into one plain
        # Graph, same query run normally) so this pins row-for-row parity,
        # not just the result set.

        g = StarLayerGraph()
        g.bind("ex", EX)
        g.parse(data="""
            @prefix ex: <http://example.org/> .
            @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
            ex:A rdfs:subClassOf ex:B .
            ex:B rdfs:subClassOf ex:C .
        """, format="turtle")
        q = "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> SELECT ?x ?y WHERE { ?x rdfs:subClassOf+ ?y }"

        via_union = sorted((r.x.value, r.y.value) for r in g.query(q, entailment=ENTAILMENT["OWL-RDF-Based"]))

        closure = g.infer(entailment=ENTAILMENT["OWL-RDF-Based"])
        oracle = closure
        via_flattened = sorted(
            (x.value, y.value) for x, y in oracle.query(q)
        )

        assert via_union == via_flattened
        assert len(via_union) == len(set(via_union))




class TestEntailmentOwlRlCorrectness:
    def test_matches_owlrl_semantics_directly(self):
        # owlrl itself as the oracle, not just infer() (which wraps it) -
        # confirms the whole query()->infer()->query() path agrees with
        # owlrl.DeductiveClosure run directly on the same data.
        owlrl = pytest.importorskip("owlrl")

        g = StarLayerGraph()
        g.bind("ex", EX)
        g.parse(data="""
            @prefix ex: <http://example.org/> .
            @prefix owl: <http://www.w3.org/2002/07/owl#> .
            ex:partOf a owl:TransitiveProperty .
            ex:SalesTeam ex:partOf ex:SalesDept .
            ex:SalesDept ex:partOf ex:AcmeCorp .
        """, format="turtle")
        q = "PREFIX ex: <http://example.org/> SELECT ?x WHERE { ex:SalesTeam ex:partOf ?x }"

        via_query = {r.x.value for r in g.query(q, entailment=ENTAILMENT["OWL-RDF-Based"])}

        import rdflib

        oracle = g.to_rdflib()  # owlrl runs on rdflib graphs
        owlrl.DeductiveClosure(owlrl.OWLRL_Semantics).expand(oracle)
        expected = {str(o) for o in oracle.objects(rdflib.URIRef(EX.SalesTeam.value), rdflib.URIRef(EX.partOf.value))}

        assert via_query == expected == {EX.SalesDept.value, EX.AcmeCorp.value}
