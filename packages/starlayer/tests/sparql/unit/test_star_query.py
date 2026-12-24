"""Tests for starlayer.sparql.StarQuery - binds a SPARQL query (syntax-checked
once) plus StarGraph.query()'s own per-call options, so the same
query can run against several different graphs without repeating them.
"""

import pytest
from tests.support.loaders import as_test_loader
from starlayer.graph import StarEntailment, StarGraph
from starlayer.graph.entailment import ENTAILMENT
from starlayer.sparql import StarQuery
from tests.support.terms import Namespace

EX = Namespace("http://example.org/")


def _graph(data: str) -> StarGraph:
    g = StarGraph()
    g.bind("ex", EX)
    g.parse(data=data, format="turtle")
    return g


class TestRunsAgainstDifferentGraphs:
    def test_same_query_runs_against_two_different_graphs(self):
        g1 = _graph("@prefix ex: <http://example.org/> . ex:alice ex:worksFor ex:Acme .")
        g2 = _graph("@prefix ex: <http://example.org/> . ex:bob ex:worksFor ex:Globex .")

        q = StarQuery("SELECT ?s WHERE { ?s ex:worksFor ?o }", prefixes={"ex": EX})
        assert {r.s.value for r in q.query(g1)} == {EX.alice.value}
        assert {r.s.value for r in q.query(g2)} == {EX.bob.value}

    def test_prepares_only_once(self):
        """The whole point - the query is parsed at construction, not on
        every query() call. Confirmed by swapping in a spy and counting."""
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
            q.query(_graph("@prefix ex: <http://example.org/> . ex:a ex:b ex:c ."))
            q.query(_graph("@prefix ex: <http://example.org/> . ex:x ex:y ex:z ."))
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
        q = StarQuery("SELECT ?s WHERE { ?s a ex:Employee }", prefixes={"ex": EX}, entailment=ENTAILMENT.RDFS)
        assert {r.s.value for r in q.query(g)} == {EX.carol.value}

    def test_the_entailment_is_the_objects_own_and_a_call_cannot_replace_it(self):
        g = self._graph_with_subclass()
        q = StarQuery("SELECT ?s WHERE { ?s a ex:Employee }", prefixes={"ex": EX}, entailment=ENTAILMENT.RDFS)
        with pytest.raises(TypeError, match="entailment"):
            q.query(g, entailment=None)
        assert {r.s.value for r in q.query(g)} == {EX.carol.value}  # the object is unchanged
        q.entailment = None  # to run without it, set the property
        assert list(q.query(g)) == []
        assert {r.s.value for r in q.copy(entailment=ENTAILMENT.RDFS).query(g)} == {EX.carol.value}  # or make a copy

    def test_repeated_calls_with_bound_entailment_stay_correct(self):
        """Regression guard for the real bug this class works around (see
        its own module docstring): entailment=RDF/RDFS only rewrites a
        query's algebra when given as text, never when given an already-
        prepared Query object. A naive "prepare once, reuse the prepared
        object" implementation would silently stop applying entailment -
        confirmed empirically to fail silently (empty results, no error)
        before this class's query() picked text vs. prepared object based on
        the effective entailment. Calling query() twice guards against a
        once-only accidental pass too."""
        g = self._graph_with_subclass()
        q = StarQuery("SELECT ?s WHERE { ?s a ex:Employee }", prefixes={"ex": EX}, entailment=ENTAILMENT.RDFS)
        assert {r.s.value for r in q.query(g)} == {EX.carol.value}
        assert {r.s.value for r in q.query(g)} == {EX.carol.value}

    def test_entailment_override_to_a_different_regime(self):
        g = self._graph_with_subclass()
        q = StarQuery("SELECT ?s WHERE { ?s a ex:Employee }", prefixes={"ex": EX}, entailment=ENTAILMENT.RDFS)
        q.entailment = ENTAILMENT["OWL-RDF-Based"]
        rows = q.query(g)
        assert {r.s.value for r in rows} == {EX.carol.value}


class TestRunsAgainstAnOxGraph:
    """The wrapper takes query text, not a prepared query object, so ``query`` sends the text."""

    def _ox(self, data: str):
        from starlayer.graph import StarGraph

        g = StarGraph()
        g.parse(data=data, format="turtle")
        return g

    def test_runs_the_bound_query_with_its_namespaces_and_bindings(self):
        g = self._ox("@prefix ex: <http://example.org/> . ex:alice ex:worksFor ex:Acme . ex:bob ex:worksFor ex:Globex .")
        q = StarQuery("SELECT ?o WHERE { ?s ex:worksFor ?o }", prefixes={"ex": "http://example.org/"}, initBindings={"s": EX.bob})
        assert {r.o.value for r in q.query(g)} == {EX.Globex.value}

    def test_entailment_is_applied_by_the_wrapper(self):
        g = self._ox("@prefix ex: <http://example.org/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . ex:M rdfs:subClassOf ex:E . ex:alice a ex:M .")
        q = StarQuery("SELECT ?s WHERE { ?s a ex:E }", prefixes={"ex": "http://example.org/"}, entailment=ENTAILMENT.RDFS)
        assert {r.s.value for r in q.query(g)} == {EX.alice.value}
        q.entailment = None
        assert list(q.query(g)) == []

    def test_a_timeout_is_ignored_for_a_regime_that_is_not_owl_direct(self):
        g = self._ox("@prefix ex: <http://example.org/> . ex:alice ex:worksFor ex:Acme .")
        text = "SELECT ?s WHERE { ?s ex:worksFor ?o }"
        prefixes = {"ex": "http://example.org/"}
        expected = list(StarQuery(text, prefixes=prefixes, entailment=ENTAILMENT.RDFS).query(g))
        assert expected and list(StarQuery(text, prefixes=prefixes, entailment=StarEntailment(ENTAILMENT.RDFS, timeout=5)).query(g)) == expected


class TestOntologyOptions:
    Q = "SELECT ?s WHERE { ?s a ex:Employee }"
    ONT = "@prefix ex: <http://example.org/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . ex:Manager rdfs:subClassOf ex:Employee ."
    DATA = "@prefix ex: <http://example.org/> . ex:alice a ex:Manager ."

    def _subjects(self, q, *a, **kw):
        return {r.s.value for r in q.query(*a, **kw)}

    def test_ont_graph_bound_once_is_read_by_every_run(self):
        ont, data = _graph(self.ONT), _graph(self.DATA)
        q = StarQuery(self.Q, prefixes={"ex": EX}, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont))
        assert self._subjects(q, data) == {EX.alice.value}
        assert self._subjects(StarQuery(self.Q, prefixes={"ex": EX}, entailment=ENTAILMENT.RDFS), data) == set()

    def test_ont_graph_override_in_run(self):
        ont, data = _graph(self.ONT), _graph(self.DATA)
        q = StarQuery(self.Q, prefixes={"ex": EX}, entailment=ENTAILMENT.RDFS)
        assert self._subjects(q, data) == set()
        assert self._subjects(q.copy(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)), data) == {EX.alice.value}
        assert self._subjects(q, data) == set()  # the original keeps its own

    def test_imports_loader_resolves_an_import_of_the_ontology_graph(self):
        org = _graph(self.ONT + " <http://example.org/org> a <http://www.w3.org/2002/07/owl#Ontology> .")
        data = _graph(self.DATA)
        holder = _graph("<http://example.org/staff> a <http://www.w3.org/2002/07/owl#Ontology> ; <http://www.w3.org/2002/07/owl#imports> <http://example.org/org> .")
        seen = []

        def loader(iri):
            seen.append(iri.value)
            return org

        q = StarQuery(self.Q, prefixes={"ex": EX}, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=holder, imports_loader=as_test_loader(loader)))
        assert self._subjects(q, data) == {EX.alice.value}
        assert seen == ["http://example.org/org"]

    def test_follow_imports_governs_the_ontology_graphs_imports_only(self):
        import pytest
        from starlayer.errors import ExecutionError

        data = _graph(self.DATA)
        holder = _graph("<http://example.org/staff> a <http://www.w3.org/2002/07/owl#Ontology> ; <http://www.w3.org/2002/07/owl#imports> <http://example.org/org> .")
        q = StarQuery(self.Q, prefixes={"ex": EX}, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=holder))
        with pytest.raises(ExecutionError) as caught:
            q.query(data)
        assert caught.value.kind == "import"
        assert self._subjects(StarQuery(self.Q, prefixes={"ex": EX}, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=holder, follow_imports=False)), data) == set()
        # the data graph's own import is not read at all unless the graph follows it
        importing = _graph(self.DATA + " <http://example.org/staff> a <http://www.w3.org/2002/07/owl#Ontology> ; <http://www.w3.org/2002/07/owl#imports> <http://example.org/org> .")
        assert self._subjects(StarQuery(self.Q, prefixes={"ex": EX}, entailment=ENTAILMENT.RDFS), importing) == set()


class TestBoundGraph:
    Q = "SELECT ?s WHERE { ?s a ex:Employee }"

    def _subjects(self, q, *a, **kw):
        return {r.s.value for r in q.query(*a, **kw)}

    def test_bound_graph_used_by_run(self):
        g = _graph("@prefix ex: <http://example.org/> . ex:a a ex:Employee .")
        assert self._subjects(StarQuery(self.Q, prefixes={"ex": EX}, data_graph=g)) == {EX.a.value}

    def test_run_other_overrides_for_one_call_only(self):
        g = _graph("@prefix ex: <http://example.org/> . ex:a a ex:Employee .")
        other = _graph("@prefix ex: <http://example.org/> . ex:b a ex:Employee .")
        q = StarQuery(self.Q, prefixes={"ex": EX}, data_graph=g)
        assert self._subjects(q, other) == {EX.b.value}
        assert self._subjects(q) == {EX.a.value}

    def test_no_graph_anywhere_raises(self):
        import pytest

        with pytest.raises(TypeError, match="needs a graph"):
            StarQuery(self.Q, prefixes={"ex": EX}).query()

    def test_changes_between_runs_are_seen(self):
        g = _graph("@prefix ex: <http://example.org/> . ex:a a ex:Employee .")
        q = StarQuery(self.Q, prefixes={"ex": EX}, data_graph=g)
        assert self._subjects(q) == {EX.a.value}
        g.parse(data="@prefix ex: <http://example.org/> . ex:b a ex:Employee .", format="turtle")
        assert self._subjects(q) == {EX.a.value, EX.b.value}
        g.remove((EX.a, None, None))
        assert self._subjects(q) == {EX.b.value}

    def test_changes_are_seen_with_rdfs_entailment(self):
        g = _graph("@prefix ex: <http://example.org/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . ex:Manager rdfs:subClassOf ex:Employee . ex:c a ex:Manager .")
        q = StarQuery(self.Q, prefixes={"ex": EX}, data_graph=g, entailment=ENTAILMENT.RDFS)
        assert self._subjects(q) == {EX.c.value}
        g.parse(data="@prefix ex: <http://example.org/> . ex:d a ex:Manager .", format="turtle")
        assert self._subjects(q) == {EX.c.value, EX.d.value}
        g.remove((EX.c, None, None))
        assert self._subjects(q) == {EX.d.value}

    def test_a_dataset_changes_between_runs(self):
        from starlayer.graph import StarDataset

        d = StarDataset(default_union=True)
        d.parse(data="<http://example.org/a> a <http://example.org/Employee> .", format="turtle")
        q = StarQuery(self.Q, prefixes={"ex": EX}, data_graph=d)
        assert self._subjects(q) == {EX.a.value}
        d.parse(data="<http://example.org/b> a <http://example.org/Employee> .", format="turtle")
        assert self._subjects(q) == {EX.a.value, EX.b.value}


class TestPrefixResolution:
    """The prefixes of the text are settled when the object is made: its own PREFIX line, then prefixes, then, for a prefix it uses that neither
    declares, the bound graph and then the default prefixes. Only those used prefixes are kept, and they do not change afterwards."""

    Q = "SELECT ?s WHERE { ?s a ex:Employee }"
    DATA = "@prefix ex: <http://example.org/> . ex:a a ex:Employee ."

    def test_a_prefix_nothing_declares_is_an_error_when_the_query_is_made(self):
        import pytest

        from starlayer.errors import FormatError

        with pytest.raises(FormatError, match="undeclared prefix 'ex'"):
            StarQuery(self.Q)
        with pytest.raises(FormatError, match="undeclared prefix 'ex'"):
            StarQuery(self.Q, data_graph=StarGraph())
        with pytest.raises(FormatError, match="undeclared prefix 'ex'"):
            StarQuery("INSERT DATA { ex:a ex:p ex:b }")

    def test_the_bound_graph_supplies_the_prefix_at_creation(self):
        q = StarQuery(self.Q, data_graph=_graph(self.DATA))
        assert {r.s.value for r in q.query()} == {EX.a.value}
        assert q.found_prefixes == {"ex": "http://example.org/"}

    def test_only_the_prefixes_the_text_uses_are_kept(self):
        g = _graph(self.DATA)
        g.bind("other", "http://other.example/")
        assert StarQuery(self.Q, data_graph=g).found_prefixes == {"ex": "http://example.org/"}

    def test_the_prefixes_are_fixed_when_the_graph_changes_later(self):
        g = _graph(self.DATA)
        q = StarQuery(self.Q, data_graph=g)
        g.bind("ex", "http://changed.example/")
        assert {r.s.value for r in q.query()} == {EX.a.value}
        assert q.found_prefixes == {"ex": "http://example.org/"}

    def test_a_graph_given_to_a_run_supplies_data_and_no_prefixes(self):
        import pytest

        from starlayer.errors import FormatError

        with pytest.raises(FormatError, match="undeclared prefix"):
            StarQuery(self.Q).query(_graph(self.DATA))
        q = StarQuery(self.Q, prefixes={"ex": EX})
        other = StarGraph()
        other.parse(data="<http://example.org/a> a <http://example.org/Employee> .", format="turtle")
        other.bind("ex", "http://graph.example/")
        assert {r.s.value for r in q.query(other)} == {EX.a.value}

    def test_initns_and_the_per_call_value(self):
        g = StarGraph()
        g.parse(data="<http://example.org/a> a <http://example.org/Employee> .", format="turtle")
        q = StarQuery(self.Q, prefixes={"ex": EX})
        assert {r.s.value for r in q.query(g)} == {EX.a.value}
        q.prefixes = {"ex": "http://other.example/"}
        assert list(q.query(g)) == []  # the assigned set replaces the bound one

    def test_precedence_text_then_initns_then_graph(self):
        g = StarGraph()
        g.parse(data="<http://example.org/a> a <http://example.org/C> .", format="turtle")
        g.bind("ex", "http://graph.example/")
        assert list(StarQuery("SELECT ?s WHERE { ?s a ex:C }", data_graph=g).query()) == []  # the graph's own binding, a namespace with no data
        via_init = StarQuery("SELECT ?s WHERE { ?s a ex:C }", prefixes={"ex": EX}, data_graph=g)
        assert {r.s.value for r in via_init.query()} == {EX.a.value}
        via_text = StarQuery(
            "PREFIX ex: <http://example.org/> SELECT ?s WHERE { ?s a ex:C }", prefixes={"ex": "http://other.example/"}, data_graph=g
        )
        assert {r.s.value for r in via_text.query()} == {EX.a.value}

    def test_the_default_prefixes_come_last(self):
        from starlayer.graph import DEFAULT_PREFIX_SET

        DEFAULT_PREFIX_SET.bind("ex", "http://example.org/")
        try:
            q = StarQuery(self.Q)
            assert q.found_prefixes == {"ex": "http://example.org/"}
            assert StarQuery(self.Q, data_graph=_graph("")).found_prefixes == {"ex": "http://example.org/"}
            g = StarGraph()
            g.bind("ex", "http://graph.example/")
            assert StarQuery(self.Q, data_graph=g).found_prefixes == {"ex": "http://graph.example/"}  # the graph before the defaults
        finally:
            DEFAULT_PREFIX_SET.clear()
        assert q.found_prefixes == {"ex": "http://example.org/"}  # fixed

    def test_a_dataset(self):
        from starlayer.graph import StarDataset

        ds = StarDataset()
        ds.bind("ex", EX)
        ds.parse(data=self.DATA, format="turtle")
        assert {r.s.value for r in StarQuery(self.Q, data_graph=ds).query()} == {EX.a.value}

    def test_prefixes_are_resolved_when_a_custom_aggregate_is_bound_too(self):
        import pytest

        from starlayer.errors import FormatError

        class Agg:
            def accumulate(self, term):
                pass

            def finish(self):
                pass

        text = 'SELECT (<urn:agg>(?o) AS ?x) WHERE { ?s ex:p ?o . FILTER(?o != "zz:in a string") } GROUP BY ?s'
        q = StarQuery(text, custom_aggregate_functions={"urn:agg": Agg}, data_graph=_graph(""))
        assert q.found_prefixes == {"ex": "http://example.org/"}
        with pytest.raises(FormatError, match="undeclared prefix 'ex'"):
            StarQuery(text, custom_aggregate_functions={"urn:agg": Agg})
        declared = "PREFIX ex: <http://example.org/> " + text
        assert StarQuery(declared, custom_aggregate_functions={"urn:agg": Agg}).found_prefixes == {}

    def test_a_copy_keeps_what_the_original_found(self):
        g = _graph(self.DATA)
        q = StarQuery(self.Q, data_graph=g)
        g.bind("ex", "http://changed.example/")
        assert q.copy().prefixes == {"ex": "http://example.org/"}  # the copy holds what the original wrote, so it looks nothing up

    def test_other_errors_still_raise_at_creation(self):
        import pytest

        from starlayer.errors import FormatError

        with pytest.raises(FormatError):
            StarQuery("SELECT ?s WHERE { ?s a ex:Employee ")  # a syntax error beside an undeclared prefix
        with pytest.raises(FormatError):
            StarQuery("SELECT ?s WHERE { ?s ?p }")
        with pytest.raises(TypeError):
            StarQuery("INSERT DATA { <http://e/a> <http://e/p> <http://e/b> }", entailment="rdfs")  # the form check

    def test_to_dict_shows_the_prefixes_found_in_the_graph_but_not_the_defaults(self):
        assert StarQuery(self.Q, data_graph=_graph(self.DATA)).to_dict()["prefixes"] == {"ex": "http://example.org/"}


class TestToDictAndToJson:
    KEYS = {"text", "base", "prefixes", "initBindings", "entailment", "custom_functions", "custom_aggregate_functions", "data_graph"}

    def test_every_option_appears_and_unset_ones_are_null(self):
        shown = StarQuery("SELECT * WHERE { ?s ?p ?o }").to_dict()
        assert set(shown) == self.KEYS
        assert shown["text"] == "SELECT * WHERE { ?s ?p ?o }"
        assert {k: v for k, v in shown.items() if k != "text"} == {**dict.fromkeys(self.KEYS - {"text"}), "prefixes": {}}  # the set is always there

    def test_functions_entailment_namespaces_and_a_bound_graph(self):
        import json

        def shout(term):
            return term

        g = _graph("@prefix ex: <http://example.org/> . ex:a ex:p ex:b . ex:c ex:p ex:d .")
        q = StarQuery(
            "SELECT * WHERE { ?s ?p ?o }",
            prefixes={"ex": "http://example.org/"},
            entailment=StarEntailment(ENTAILMENT["OWL-Direct"], timeout=5, imports_loader=as_test_loader(shout)),
            custom_functions={"urn:fn:shout": shout, "urn:fn:lam": lambda t: t},
            custom_aggregate_functions={"urn:fn:join": TestCustomFunctions._Join},
            data_graph=g,
        )
        shown = q.to_dict()
        assert shown["prefixes"] == {"ex": "http://example.org/"}
        assert shown["entailment"] == q.entailment.to_dict()  # the object, nested: its settings are visible
        assert shown["entailment"]["regimes"] == ["http://www.w3.org/ns/entailment/OWL-Direct"]
        assert shown["entailment"]["timeout"] == 5 and shown["entailment"]["imports_loader"] == "FakeLoader"
        assert shown["custom_functions"]["urn:fn:shout"].endswith("shout")
        assert "<lambda>" in shown["custom_functions"]["urn:fn:lam"]
        assert shown["custom_aggregate_functions"] == {"urn:fn:join": "TestCustomFunctions._Join"}
        assert shown["data_graph"] == {"type": "StarGraph", "triples": 2}
        assert StarQuery("ASK {}", entailment=[ENTAILMENT.RDFS]).to_dict()["entailment"] == ["http://www.w3.org/ns/entailment/RDFS"]  # a shorthand lists its regimes
        assert json.loads(q.to_json(typed=True, iris="full")) == shown

    def test_a_dataset_is_described_by_its_quads_and_to_json_reads_back(self):
        import json

        from starlayer.graph import StarDataset

        d = StarDataset(default_union=True)
        d.parse(data="<urn:a> <urn:p> <urn:b> .", format="turtle")
        q = StarQuery("SELECT * WHERE { ?s ?p ?o }", data_graph=d)
        assert q.to_dict()["data_graph"] == {"type": "StarDataset", "quads": 1}
        assert json.loads(q.to_json())["data_graph"] == q.to_dict()["data_graph"]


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
        rows = self._q(custom_functions={self.SHOUT: self._shout}).query(_graph(self.DATA))
        assert sorted(r.u.value for r in rows) == ["X", "Y"]

    def test_same_query_against_two_graphs(self):
        q = self._q(custom_functions={self.SHOUT: self._shout})
        g2 = _graph('<urn:a> <urn:p> "q" .')
        assert sorted(r.u.value for r in q.query(_graph(self.DATA))) == ["X", "Y"]
        assert [r.u.value for r in q.query(g2)] == ["Q"]

    def test_override_in_run_keeps_the_bound_value(self):
        q = self._q(custom_functions={self.SHOUT: self._shout})
        g = _graph(self.DATA)
        assert sorted(r.u.value for r in q.copy(custom_functions={self.SHOUT: self._other}).query(g)) == ["x!", "y!"]
        assert sorted(r.u.value for r in q.query(g)) == ["X", "Y"]  # the copy left the original alone
        with pytest.raises(TypeError, match="custom_functions"):
            q.query(g, custom_functions={self.SHOUT: self._other})

    def test_aggregate_bound_at_construction(self):
        q = StarQuery(
            f"SELECT ?s (<{self.JOIN}>(?o) AS ?all) WHERE {{ ?s <urn:p> ?o }} GROUP BY ?s",
            custom_aggregate_functions={self.JOIN: self._Join},
        )
        assert {r.s.value: r.all.value for r in q.query(_graph(self.DATA))} == {"urn:a": "x|y", "urn:b": "z"}

    def test_unbound_function_iri_raises_query_error(self):
        from tests.support.errors import raises_kind

        q = self._q()  # constructs fine
        with raises_kind("query", match="not supported"):
            q.query(_graph(self.DATA))

    def test_unknown_run_option_still_raises_type_error(self):
        import pytest

        with pytest.raises(TypeError):
            self._q().query(_graph(self.DATA), custom_function={})


class TestUpdateText:
    """``StarQuery`` holds SPARQL Update text as well: ``update()`` runs it, ``query()`` refuses it."""

    INSERT = "PREFIX ex: <http://example.org/> INSERT DATA { ex:a ex:p ex:b }"

    def test_is_update_tells_the_form(self):
        assert StarQuery(self.INSERT).is_update is True
        assert StarQuery("SELECT * WHERE { ?s ?p ?o }").is_update is False

    def test_update_on_a_stargraph_returns_none(self):
        g = StarGraph()
        assert StarQuery(self.INSERT).update(g) is None
        assert len(g) == 1

    def test_same_update_on_two_graphs(self):
        q = StarQuery(self.INSERT)
        g1, g2 = StarGraph(), StarGraph()
        q.update(g1)
        q.update(g2)
        assert len(g1) == len(g2) == 1

    def test_dataset_named_graph_clear_and_drop(self):
        from starlayer.graph import StarDataset

        ds = StarDataset()
        StarQuery("INSERT DATA { GRAPH <urn:g1> { <urn:a> <urn:p> <urn:b> } GRAPH <urn:g2> { <urn:c> <urn:p> <urn:d> } }").update(ds)
        assert len(ds) == 2
        StarQuery("CLEAR GRAPH <urn:g1>").update(ds)
        assert len(ds) == 1
        StarQuery("DROP GRAPH <urn:g2>").update(ds)
        assert len(ds) == 0

    def test_several_operations_separated_by_semicolons(self):
        g = StarGraph()
        StarQuery("INSERT DATA { <urn:a> <urn:p> <urn:b> } ; INSERT DATA { <urn:c> <urn:p> <urn:d> } ; DELETE DATA { <urn:a> <urn:p> <urn:b> }").update(g)
        assert len(g) == 1

    def test_bound_graph_is_the_default_and_a_per_call_graph_does_not_bind(self):
        bound, other = StarGraph(), StarGraph()
        q = StarQuery(self.INSERT, data_graph=bound)
        q.update()
        assert (len(bound), len(other)) == (1, 0)
        q.update(other)
        assert len(other) == 1 and q.data_graph is bound

    def test_no_graph_is_a_type_error(self):
        import pytest

        with pytest.raises(TypeError, match="needs a graph"):
            StarQuery(self.INSERT).update()

    def test_a_bare_store_is_taken_as_a_dataset(self):
        import pyoxigraph as ox

        store = ox.Store()
        StarQuery("INSERT DATA { <urn:a> <urn:p> <urn:b> }").update(store)
        assert len(store) == 1

    def test_prefix_sources(self):
        g = StarGraph()
        g.bind("ex", EX)
        StarQuery("INSERT DATA { ex:a ex:p ex:b }", data_graph=g).update()  # the bound graph's prefix, taken at creation
        StarQuery("INSERT DATA { ex:c ex:p ex:d }", prefixes={"ex": EX}).update(g)  # prefixes
        StarQuery("PREFIX ex: <http://example.org/> INSERT DATA { ex:e ex:p ex:f }").update(g)  # the text's own
        assert len(g) == 3

    def test_update_with_an_undeclared_prefix_is_refused_when_made(self):
        import pytest

        from starlayer.errors import FormatError

        with pytest.raises(FormatError, match="undeclared prefix 'ex'"):
            StarQuery("INSERT DATA { ex:a ex:p ex:b }")

    def test_a_graph_given_to_update_supplies_no_prefixes_but_graph_update_uses_its_own(self):
        g = StarGraph()
        g.bind("ex", EX)
        g.update("INSERT DATA { ex:a ex:p ex:b }")  # created on g, so g's prefixes
        StarQuery("INSERT DATA { ex:c ex:p ex:d }", data_graph=g).update(g)  # bound at creation
        assert len(g) == 2

    def test_syntax_error_raises_when_made(self):
        import pytest

        from starlayer.errors import FormatError

        with pytest.raises(FormatError):
            StarQuery("INSERT DATA { <urn:a> <urn:p> }")
        with pytest.raises(FormatError):
            StarQuery("")

    def test_custom_function_in_an_insert_where(self):
        import pyoxigraph as ox

        def shout(term):
            return ox.Literal(term.value.upper())

        q = StarQuery(
            "INSERT { ?s <urn:loud> ?u } WHERE { ?s <urn:p> ?n . BIND(<urn:fn:shout>(?n) AS ?u) }",
            custom_functions={"urn:fn:shout": shout},
        )
        g = _graph('<urn:a> <urn:p> "x" .')
        q.update(g)
        assert [r.u.value for r in g.query("SELECT ?u WHERE { <urn:a> <urn:loud> ?u }")] == ["X"]
        h = _graph('<urn:a> <urn:p> "y" .')
        q.copy(custom_functions={"urn:fn:shout": lambda t: ox.Literal("!")}).update(h)  # another function: a copy
        assert [r.u.value for r in h.query("SELECT ?u WHERE { <urn:a> <urn:loud> ?u }")] == ["!"]

    def test_misuse_names_the_other_method(self):
        import pytest

        from starlayer.errors import ExecutionError

        with pytest.raises(ExecutionError, match=r"call update\(\) instead") as e:
            StarQuery(self.INSERT).query(StarGraph())
        assert e.value.kind == "unsupported"
        with pytest.raises(ExecutionError, match=r"call query\(\) instead") as e:
            StarQuery("SELECT * WHERE { ?s ?p ?o }").update(StarGraph())
        assert e.value.kind == "unsupported"

    DELETE = "PREFIX ex: <http://example.org/> DELETE { ?s ex:p ?o } WHERE { ?s ex:p ?o }"

    def _two(self):
        g = StarGraph()
        g.add((EX.a, EX.p, EX.x))
        g.add((EX.b, EX.p, EX.y))
        return g

    def test_update_takes_init_bindings_bound(self):
        g = self._two()
        StarQuery(self.DELETE, initBindings={"s": EX.a}).update(g)
        assert set(g) == {(EX.b, EX.p, EX.y)}

    def test_update_init_bindings_per_call_replaces_the_bound_value(self):
        g = self._two()
        StarQuery(self.DELETE, initBindings={"s": EX.a}).copy(initBindings={"s": EX.b}).update(g)
        assert set(g) == {(EX.a, EX.p, EX.x)}

    def test_update_init_bindings_by_assignment_and_copy(self):
        g = self._two()
        q = StarQuery(self.DELETE)
        q.initBindings = {"s": EX.a}
        q.update(g)
        assert len(g) == 1
        c = q.copy(initBindings={"s": EX.b})
        c.update(g)
        assert len(g) == 0
        assert q.initBindings == {"s": EX.a}

    def test_update_init_bindings_bad_value_and_blank_node(self):
        import pyoxigraph as ox
        import pytest

        with pytest.raises(TypeError, match="initBindings"):
            StarQuery(self.DELETE, initBindings=["s"])
        with pytest.raises(NotImplementedError, match="blank node"):
            StarQuery(self.DELETE, initBindings={"s": ox.BlankNode("b")}).update(self._two())
        with pytest.raises(TypeError, match="bogus"):
            StarQuery(self.INSERT).update(StarGraph(), bogus=1)

    def test_update_refuses_entailment(self):
        import pytest

        with pytest.raises(TypeError, match="entailment"):
            StarQuery(self.INSERT, entailment=ENTAILMENT.RDFS)
        with pytest.raises(TypeError, match="entailment"):
            StarQuery(self.INSERT).update(StarGraph(), entailment=ENTAILMENT.RDFS)

    def test_to_dict_and_to_json_are_unchanged_in_shape(self):
        import json

        q = StarQuery(self.INSERT, data_graph=StarGraph())
        shown = q.to_dict()
        assert set(shown) == TestToDictAndToJson.KEYS
        assert shown["text"] == self.INSERT and shown["data_graph"] == {"type": "StarGraph", "triples": 0}
        assert json.loads(q.to_json()) == shown


class TestReadableAndChecked:
    SELECT = "PREFIX ex: <http://example.org/> SELECT ?s WHERE { ?s ex:worksFor ?o }"
    INSERT = "INSERT DATA { <http://example.org/a> <http://example.org/p> <http://example.org/b> }"

    def test_text_and_base_read_as_given(self):
        q = StarQuery(self.SELECT, base="http://example.org/")
        assert q.text == self.SELECT and q.base == "http://example.org/"
        assert StarQuery(self.SELECT).base is None

    def test_read_only_names_raise_attribute_error(self):
        import pytest

        q = StarQuery(self.SELECT)
        for name, value in (("text", "SELECT * WHERE {}"), ("base", "http://x/"), ("is_update", True)):
            with pytest.raises(AttributeError, match="read-only"):
                setattr(q, name, value)
        assert q.text == self.SELECT and q.is_update is False

    def test_unknown_name_assignment_raises(self):
        import pytest

        q = StarQuery(self.SELECT)
        with pytest.raises(AttributeError, match="no parameter 'txet'"):
            q.txet = "x"
        with pytest.raises(AttributeError):
            q._text = "x"
        assert not hasattr(q, "txet")

    def test_valid_assignment_is_used_by_the_run(self):
        g = _graph("@prefix ex: <http://example.org/> . ex:a ex:worksFor ex:Acme .")
        q = StarQuery("SELECT ?s WHERE { ?s ex:worksFor ?o }", prefixes={"ex": EX})
        q.prefixes = {"ex": EX}
        q.data_graph = g
        q.initBindings = {"o": EX.Acme}
        q.entailment = ENTAILMENT.RDFS
        q.custom_functions = {}
        q.custom_aggregate_functions = None
        assert {r.s.value for r in q.query()} == {EX.a.value}
        q.initBindings = None
        q.entailment = None
        assert q.to_dict()["initBindings"] is None and q.to_dict()["entailment"] is None

    def test_invalid_assignment_raises_what_the_constructor_raises(self):
        import pytest

        cases = [
            ("prefixes", "ex"),
            ("prefixes", {1: "http://x/"}),
            ("prefixes", {"ex": 5}),
            ("initBindings", ["x"]),
            ("initBindings", {1: EX.a}),
            ("custom_functions", {"urn:f": 3}),
            ("custom_aggregate_functions", [1]),
            ("data_graph", object()),
        ]
        for name, value in cases:
            with pytest.raises(TypeError) as by_assignment:
                setattr(StarQuery(self.SELECT), name, value)
            with pytest.raises(TypeError) as by_constructor:
                StarQuery(self.SELECT, **{name: value})
            assert str(by_assignment.value) == str(by_constructor.value), name
        with pytest.raises(Exception) as by_assignment:
            StarQuery(self.SELECT).entailment = "http://example.org/not-a-regime"
        with pytest.raises(Exception) as by_constructor:
            StarQuery(self.SELECT, entailment="http://example.org/not-a-regime")
        assert type(by_assignment.value) is type(by_constructor.value) and str(by_assignment.value) == str(by_constructor.value)

    def test_failed_assignment_leaves_the_old_value(self):
        import pytest

        q = StarQuery(self.SELECT, prefixes={"ex": EX})
        with pytest.raises(TypeError):
            q.prefixes = "nope"
        assert q.prefixes == {"ex": str(EX)}

    def test_update_text_refuses_entailment_on_assignment(self):
        import pytest

        q = StarQuery(self.INSERT)
        q.initBindings = {"x": EX.a}  # an update takes initBindings
        q.initBindings = None
        for name, value in (("entailment", ENTAILMENT.RDFS),):
            with pytest.raises(TypeError, match=name) as by_assignment:
                setattr(q, name, value)
            with pytest.raises(TypeError, match=name) as by_constructor:
                StarQuery(self.INSERT, **{name: value})
            assert str(by_assignment.value) == str(by_constructor.value)
            setattr(q, name, None)  # None is always fine
        q.prefixes = {"ex": EX}
        q.data_graph = StarGraph()

    def test_constructor_checks_the_graph(self):
        import pytest

        with pytest.raises(TypeError, match="data_graph"):
            StarQuery(self.SELECT, data_graph=object())


class TestCopy:
    SELECT = "PREFIX ex: <http://example.org/> SELECT ?s WHERE { ?s ex:worksFor ?o }"

    def test_copy_has_the_same_parameters(self):
        g = StarGraph()
        e = StarEntailment(ENTAILMENT.RDFS)
        q = StarQuery(self.SELECT, base="http://example.org/", prefixes={"ex": EX}, initBindings={"o": EX.Acme}, entailment=e, data_graph=g)
        c = q.copy()
        assert c is not q and c.text == q.text and c.base == q.base
        assert c.to_dict() == q.to_dict()
        assert c.entailment is e and c.data_graph is g

    def test_copy_replaces_a_parameter_by_keyword(self):
        q = StarQuery(self.SELECT, prefixes={"ex": EX})
        c = q.copy(base="http://other.example/", prefixes={"zz": "http://other.example/"}, initBindings={"o": EX.Acme})
        assert c.base == "http://other.example/" and c.prefixes == {"zz": "http://other.example/", "ex": str(EX)} and c.initBindings == {"o": EX.Acme}  # the text's own line joins
        assert q.base is None and q.initBindings is None and q.prefixes == {"ex": str(EX)}
        assert q.copy(prefixes=None).prefixes == {"ex": str(EX)}  # what the text declares

    def test_copy_with_new_text_is_checked_and_separate(self):
        import pytest

        from starlayer.errors import FormatError

        q = StarQuery(self.SELECT, prefixes={"ex": EX})
        c = q.copy("SELECT ?x WHERE { ?x ex:p ?y }")
        assert c.text != q.text and q.text == self.SELECT and c.prefixes == q.prefixes
        assert c.copy(text="ASK { ?s ?p ?o }").text == "ASK { ?s ?p ?o }"
        with pytest.raises(FormatError):
            q.copy("SELECT WHERE {{{")

    def test_copy_may_switch_between_query_and_update(self):
        import pytest

        insert = "INSERT DATA { <http://example.org/a> <http://example.org/p> <http://example.org/b> }"
        q = StarQuery(self.SELECT, prefixes={"ex": EX})
        u = q.copy(insert)
        assert u.is_update and not q.is_update
        assert u.copy(self.SELECT).is_update is False
        # what update text cannot take is refused, never dropped silently
        with pytest.raises(TypeError, match="entailment"):
            StarQuery(self.SELECT, entailment=ENTAILMENT.RDFS).copy(insert)
        assert StarQuery(self.SELECT, entailment=ENTAILMENT.RDFS).copy(insert, entailment=None).is_update
        assert StarQuery(self.SELECT, initBindings={"x": EX.a}).copy(insert).initBindings == {"x": EX.a}

    def test_copy_does_not_share_the_mappings(self):
        def fn(x):
            return x

        q = StarQuery(
            self.SELECT, prefixes={"ex": EX}, initBindings={"o": EX.Acme}, custom_functions={"urn:f": fn}, custom_aggregate_functions={"urn:a": fn}
        )
        c = q.copy()
        for name in ("prefixes", "initBindings", "custom_functions", "custom_aggregate_functions"):
            assert getattr(c, name) == getattr(q, name) and getattr(c, name) is not getattr(q, name)
        c.prefixes["new"] = "http://new/"
        assert "new" not in q.prefixes
        replaced = {"ex": EX}
        assert q.copy(prefixes=replaced).prefixes is not replaced

    def test_bound_graph_is_kept_by_reference(self):
        g = _graph("@prefix ex: <http://example.org/> . ex:a ex:worksFor ex:Acme .")
        q = StarQuery(self.SELECT, prefixes={"ex": EX}, data_graph=g)
        c = q.copy()
        assert c.data_graph is g
        g.parse(data="@prefix ex: <http://example.org/> . ex:b ex:worksFor ex:Acme .", format="turtle")
        assert {r.s.value for r in c.query()} == {EX.a.value, EX.b.value}

    def test_unknown_parameter_raises(self):
        import pytest

        with pytest.raises(TypeError, match="no parameter 'txet'"):
            StarQuery(self.SELECT).copy(txet="x")

    def test_copy_module_function_works(self):
        import copy

        q = StarQuery(self.SELECT, prefixes={"ex": EX})
        assert copy.copy(q).to_dict() == q.to_dict()


class TestRepr:
    def test_short_text_and_set_parameters(self):
        q = StarQuery("SELECT ?s WHERE { ?s ex:p ?o }", prefixes={"ex": EX}, data_graph=StarGraph())
        assert repr(q) == "StarQuery('SELECT ?s WHERE { ?s ex:p ?o }', prefixes, data_graph)"

    def test_whitespace_collapsed_and_cut_at_sixty(self):
        q = StarQuery("SELECT   ?s\n  WHERE {\n ?s ?p ?o .\n ?s ?p2 ?o2 .\n ?s ?p3 ?o3 . ?s ?p4 ?o4 }", base="http://example.org/")
        text = repr(q)
        assert "\n" not in text and "  " not in text
        assert text.startswith("StarQuery('SELECT ?s WHERE { ?s ?p ?o . ?s ?p2 ?o2 . ?s ?p3 ?o3 . ?s ?p...")
        assert "...'" in text and text.endswith(", base)")
        assert repr(StarQuery("ASK { ?s ?p ?o }")) == "StarQuery('ASK { ?s ?p ?o }')"

    def test_no_graph_content(self):
        g = _graph("@prefix ex: <http://example.org/> . ex:secret ex:p ex:o .")
        assert "secret" not in repr(StarQuery("ASK { ?s ?p ?o }", data_graph=g))


class TestCheck:
    """``StarQuery.check()``: ``check_query`` on the object's own text and parameters."""

    SELECT = "SELECT ?s WHERE { ?s ex:p ?o }"
    SHOUT = "urn:fn:shout"

    @staticmethod
    def _shout(term):
        import pyoxigraph as ox

        return ox.Literal(term.value + "!")

    def test_clean_query_is_ok(self):
        result = StarQuery("SELECT ?s WHERE { ?s <urn:p> ?o }").check()
        assert result.ok and result.form == "SELECT" and not result.problems

    def test_same_result_as_check_query(self):
        from starlayer.sparql import check_query

        text = "SELECT ?s WHERE { ?s ex:p ?o . FILTER(?z) }"
        assert StarQuery(text, prefixes={"ex": EX}).check() == check_query(text, {"ex": "http://example.org/"})

    def test_syntax_problem(self):
        # construction refuses bad syntax unless custom aggregates are bound (that skips the construction check)
        q = StarQuery("SELECT ?s WHERE { ?s ?p }", custom_aggregate_functions={"urn:agg": object})
        result = q.check()
        assert not result.ok and [p.kind for p in result.errors] == ["syntax"]

    def test_unbound_variable_is_a_warning(self):
        result = StarQuery("SELECT ?s ?unbound WHERE { ?s <urn:p> ?o }").check()
        assert result.ok and [p.kind for p in result.warnings] == ["shape"]

    def test_the_prefixes_that_count_are_the_ones_the_object_was_made_with(self):
        assert not StarQuery(self.SELECT, prefixes={"ex": EX}).check().problems
        assert not StarQuery(self.SELECT, data_graph=_graph("")).check().problems  # taken from the bound graph when it was made
        assert not StarQuery(self.SELECT, prefixes={"ex": "urn:other:"}).copy(prefixes={"ex": EX}).check().problems  # another set: a copy

    def test_a_graph_checks_text_against_its_own_prefixes(self):
        g = StarGraph()
        assert not g.check_query(self.SELECT).ok
        g.bind("ex", EX)
        assert g.check_query(self.SELECT).ok

    def test_the_text_prefix_line_wins(self):
        text = "PREFIX ex: <urn:text:>\nSELECT ?s WHERE { ?s ex:p ?o }"
        assert not StarQuery(text, prefixes={"ex": EX}).check().problems

    def test_custom_function_unknown_then_on_the_object_then_per_call(self):
        text = f"SELECT (<{self.SHOUT}>(?o) AS ?u) WHERE {{ ?s <urn:p> ?o }}"
        assert [p.kind for p in StarQuery(text).check().errors] == ["engine"]
        assert StarQuery(text, custom_functions={self.SHOUT: self._shout}).check().ok
        assert StarQuery(text, custom_functions={self.SHOUT: self._shout}).check().ok

    def test_update_text(self):
        q = StarQuery("INSERT DATA { <urn:s> <urn:p> <urn:o> }")
        assert q.check().form == "UPDATE" and q.check().ok

    def test_base_resolves_a_relative_iri(self):
        text = "SELECT ?s WHERE { ?s <p> <o> }"
        assert StarQuery(text, base="http://example.org/").check().ok
        assert StarQuery(text, base="http://example.org/").check().ok
        assert StarQuery("INSERT DATA { <s> <p> <o> }", base="http://example.org/").check().ok

    def test_version_mismatch(self):
        result = StarQuery('VERSION "1.1"\nSELECT * WHERE { ?s ?p << ?a ?b ?c >> }').check()
        assert [p.kind for p in result.errors] == ["version"]

    def test_unknown_option_raises(self):
        import pytest

        with pytest.raises(TypeError, match="entailment"):
            StarQuery(self.SELECT, prefixes={"ex": EX}).check(entailment="RDFS")
        for name in ("prefixes", "base", "custom_functions"):
            with pytest.raises(TypeError, match=name):
                StarQuery(self.SELECT, prefixes={"ex": EX}).check(**{name: None})
        with pytest.raises(TypeError, match="initBindings"):
            StarQuery(self.SELECT, prefixes={"ex": EX}).check(initBindings={})

    def test_does_not_change_the_object_or_the_data(self):
        g = _graph("@prefix ex: <http://example.org/> . ex:a ex:p ex:b .")
        q = StarQuery(self.SELECT, data_graph=g)
        before = (q.prefixes, q.base, q.custom_functions, q.data_graph, repr(q), len(g))
        q.check()
        assert (q.prefixes, q.base, q.custom_functions, q.data_graph, repr(q), len(g)) == before
