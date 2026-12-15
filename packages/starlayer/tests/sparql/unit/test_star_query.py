"""Tests for starlayer.sparql.StarQuery - binds a SPARQL query (syntax-checked
once) plus StarLayerGraph.query()'s own per-call options, so the same
query can run against several different graphs without repeating them.
"""

from starlayer.graph import StarLayerGraph
from starlayer.graph.entailment import ENTAILMENT
from starlayer.sparql import StarQuery
from tests.support.terms import Namespace

EX = Namespace("http://example.org/")


def _graph(data: str) -> StarLayerGraph:
    g = StarLayerGraph()
    g.bind("ex", EX)
    g.parse(data=data, format="turtle")
    return g


class TestRunsAgainstDifferentGraphs:
    def test_same_query_runs_against_two_different_graphs(self):
        g1 = _graph("@prefix ex: <http://example.org/> . ex:alice ex:worksFor ex:Acme .")
        g2 = _graph("@prefix ex: <http://example.org/> . ex:bob ex:worksFor ex:Globex .")

        q = StarQuery("SELECT ?s WHERE { ?s ex:worksFor ?o }", initNs={"ex": EX})
        assert {r.s.value for r in q.run(g1)} == {EX.alice.value}
        assert {r.s.value for r in q.run(g2)} == {EX.bob.value}

    def test_prepares_only_once(self):
        """The whole point - the query is parsed at construction, not on
        every run() call. Confirmed by swapping in a spy and counting."""
        import starlayer.sparql.parse_sparql as parse_mod

        calls = []
        real = parse_mod.parse_sparql

        def spy(*args, **kwargs):
            calls.append(1)
            return real(*args, **kwargs)

        parse_mod.parse_sparql = spy
        try:
            q = StarQuery("SELECT ?s WHERE { ?s ?p ?o }")
            assert len(calls) == 1
            q.run(_graph("@prefix ex: <http://example.org/> . ex:a ex:b ex:c ."))
            q.run(_graph("@prefix ex: <http://example.org/> . ex:x ex:y ex:z ."))
            assert len(calls) == 1
        finally:
            parse_mod.parse_sparql = real


class TestEntailmentBinding:
    def _graph_with_subclass(self):
        return _graph(
            """
            @prefix ex: <http://example.org/> .
            @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
            ex:Manager rdfs:subClassOf ex:Employee .
            ex:carol a ex:Manager .
            """
        )

    def test_bound_entailment_used_by_default(self):
        g = self._graph_with_subclass()
        q = StarQuery("SELECT ?s WHERE { ?s a ex:Employee }", initNs={"ex": EX}, entailment=ENTAILMENT.RDFS)
        assert {r.s.value for r in q.run(g)} == {EX.carol.value}

    def test_per_call_override_does_not_disturb_the_bound_value(self):
        g = self._graph_with_subclass()
        q = StarQuery("SELECT ?s WHERE { ?s a ex:Employee }", initNs={"ex": EX}, entailment=ENTAILMENT.RDFS)
        assert list(q.run(g, entailment=None)) == []
        # bound value still intact for the next call with no override
        assert {r.s.value for r in q.run(g)} == {EX.carol.value}

    def test_repeated_calls_with_bound_entailment_stay_correct(self):
        """Regression guard for the real bug this class works around (see
        its own module docstring): entailment=RDF/RDFS only rewrites a
        query's algebra when given as text, never when given an already-
        prepared Query object. A naive "prepare once, reuse the prepared
        object" implementation would silently stop applying entailment -
        confirmed empirically to fail silently (empty results, no error)
        before this class's run() picked text vs. prepared object based on
        the effective entailment. Calling run() twice guards against a
        once-only accidental pass too."""
        g = self._graph_with_subclass()
        q = StarQuery("SELECT ?s WHERE { ?s a ex:Employee }", initNs={"ex": EX}, entailment=ENTAILMENT.RDFS)
        assert {r.s.value for r in q.run(g)} == {EX.carol.value}
        assert {r.s.value for r in q.run(g)} == {EX.carol.value}

    def test_entailment_override_to_a_different_regime(self):
        g = self._graph_with_subclass()
        q = StarQuery("SELECT ?s WHERE { ?s a ex:Employee }", initNs={"ex": EX}, entailment=ENTAILMENT.RDFS)
        rows = q.run(g, entailment=ENTAILMENT["OWL-RDF-Based"])
        assert {r.s.value for r in rows} == {EX.carol.value}


class TestRunsAgainstAnOxGraph:
    """The wrapper takes query text, not a prepared query object, so ``run`` sends the text."""

    def _ox(self, data: str):
        from starlayer.graph import StarLayerGraph

        g = StarLayerGraph()
        g.parse(data=data, format="turtle")
        return g

    def test_runs_the_bound_query_with_its_namespaces_and_bindings(self):
        g = self._ox("@prefix ex: <http://example.org/> . ex:alice ex:worksFor ex:Acme . ex:bob ex:worksFor ex:Globex .")
        q = StarQuery("SELECT ?o WHERE { ?s ex:worksFor ?o }", initNs={"ex": str(EX)}, initBindings={"s": EX.bob})
        assert {r.o.value for r in q.run(g)} == {EX.Globex.value}

    def test_entailment_is_applied_by_the_wrapper(self):
        g = self._ox("@prefix ex: <http://example.org/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . ex:M rdfs:subClassOf ex:E . ex:alice a ex:M .")
        q = StarQuery("SELECT ?s WHERE { ?s a ex:E }", initNs={"ex": str(EX)}, entailment=ENTAILMENT.RDFS)
        assert {r.s.value for r in q.run(g)} == {EX.alice.value}
        assert list(q.run(g, entailment=None)) == []

    def test_a_timeout_is_only_meaningful_for_owl_direct(self):
        import pytest

        g = self._ox("@prefix ex: <http://example.org/> . ex:alice ex:worksFor ex:Acme .")
        with pytest.raises(ValueError, match="only meaningful"):
            StarQuery("SELECT ?s WHERE { ?s ?p ?o }", timeout=5).run(g)


class TestCustomFunctions:
    SHOUT = "urn:fn:shout"
    JOIN = "urn:fn:join"
    DATA = '<urn:a> <urn:p> "x", "y" . <urn:b> <urn:p> "z" .'

    @staticmethod
    def _shout(term):
        import pyoxigraph as ox

        return ox.Literal(term.value.upper())

    @staticmethod
    def _other(term):
        import pyoxigraph as ox

        return ox.Literal(term.value + "!")

    class _Join:
        def __init__(self):
            self.parts = []

        def accumulate(self, term):
            self.parts.append(term.value)

        def finish(self):
            import pyoxigraph as ox

            return ox.Literal("|".join(sorted(self.parts)))

    def _q(self, **kw):
        return StarQuery(f"SELECT ?n (<{self.SHOUT}>(?n) AS ?u) WHERE {{ <urn:a> <urn:p> ?n }}", **kw)

    def test_function_bound_at_construction(self):
        rows = self._q(custom_functions={self.SHOUT: self._shout}).run(_graph(self.DATA))
        assert sorted(r.u.value for r in rows) == ["X", "Y"]

    def test_same_query_against_two_graphs(self):
        q = self._q(custom_functions={self.SHOUT: self._shout})
        g2 = _graph('<urn:a> <urn:p> "q" .')
        assert sorted(r.u.value for r in q.run(_graph(self.DATA))) == ["X", "Y"]
        assert [r.u.value for r in q.run(g2)] == ["Q"]

    def test_override_in_run_keeps_the_bound_value(self):
        q = self._q(custom_functions={self.SHOUT: self._shout})
        g = _graph(self.DATA)
        assert sorted(r.u.value for r in q.run(g, custom_functions={self.SHOUT: self._other})) == ["x!", "y!"]
        assert sorted(r.u.value for r in q.run(g)) == ["X", "Y"]

    def test_aggregate_bound_at_construction(self):
        q = StarQuery(
            f"SELECT ?s (<{self.JOIN}>(?o) AS ?all) WHERE {{ ?s <urn:p> ?o }} GROUP BY ?s",
            custom_aggregate_functions={self.JOIN: self._Join},
        )
        assert {r.s.value: r.all.value for r in q.run(_graph(self.DATA))} == {"urn:a": "x|y", "urn:b": "z"}

    def test_unbound_function_iri_raises_query_error(self):
        from tests.support.errors import raises_kind

        q = self._q()  # constructs fine
        with raises_kind("query", match="not supported"):
            q.run(_graph(self.DATA))

    def test_unknown_run_option_still_raises_type_error(self):
        import pytest

        with pytest.raises(TypeError):
            self._q().run(_graph(self.DATA), custom_function={})
