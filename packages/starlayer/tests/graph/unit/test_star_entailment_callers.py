"""``query()``, ``infer()`` and ``StarQuery`` take their entailment settings as a ``StarEntailment`` (stage 2 of
``docs/working/star-entailment-object-design-2026-12-16.md``): shorthand and object agree, one object is one kept copy across callers,
a per-call object replaces the bound one as a whole, and the object's loader and cache setting are what the call uses."""

from __future__ import annotations

from tests.support.loaders import as_test_loader
import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import ENTAILMENT, StarEntailment, StarGraph
from starlayer.graph.entailment import cache
from starlayer.sparql import StarQuery
from tests.support.entailment import entail

EX = "http://example.org/"
OWL = "http://www.w3.org/2002/07/owl#"
TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
SUB = ox.NamedNode("http://www.w3.org/2000/01/rdf-schema#subClassOf")
Q = "SELECT ?x WHERE { ?x a <http://example.org/Animal> }"
RL = ENTAILMENT["OWL-RDF-Based"]


def n(local: str) -> ox.NamedNode:
    return ox.NamedNode(EX + local)


def graph() -> StarGraph:
    g = StarGraph()
    g.add((n("Dog"), SUB, n("Animal")))
    g.add((n("rex"), TYPE, n("Dog")))
    return g


def rows(result) -> set[str]:
    return {r.x.value for r in result}


@pytest.fixture
def builds(monkeypatch) -> list:
    out: list = []
    real = cache.build_entailed_copy

    def counting(*a, **kw):
        out.append(1)
        return real(*a, **kw)

    monkeypatch.setattr(cache, "build_entailed_copy", counting)
    return out


class TestShorthandAndObject:
    @pytest.mark.parametrize("regime", [ENTAILMENT.RDF, ENTAILMENT.RDFS, RL])
    def test_query_gives_the_same_answers(self, regime):
        g = graph()
        assert rows(entail(g, regime).query(Q)) == rows(entail(g, StarEntailment(regime)).query(Q))
        assert rows(entail(g, [regime]).query(Q)) == rows(entail(g, StarEntailment([regime])).query(Q))

    @pytest.mark.parametrize("regime", [ENTAILMENT.RDFS, RL])
    def test_infer_gives_the_same_triples(self, regime):
        g = graph()
        assert set(entail(g, regime).infer().triples()) == set(entail(g, StarEntailment(regime)).infer().triples())
        assert set(entail(g, [regime]).infer(mode="delta").triples()) == set(entail(g, StarEntailment([regime])).infer(mode="delta").triples())

    def test_the_shorthand_is_the_shared_default_object(self, builds):
        g = graph()
        list(entail(g, [RL]).query(Q))
        list(entail(g, RL).query(Q))
        assert len(builds) == 1  # one interned default for the regime set: one copy

    def test_the_interned_rdfs_default_takes_the_copy_path_for_a_graph_with_imports(self, builds):
        g = graph()
        g.imports_loader = as_test_loader(lambda iri: _ontology(iri))
        g.follow_imports = True  # #226: only a graph that follows its imports reads them
        g.add((n("root"), TYPE, ox.NamedNode(OWL + "Ontology")))
        g.add((n("root"), ox.NamedNode(OWL + "imports"), n("lib")))
        assert rows(entail(g, ENTAILMENT.RDFS).query(Q)) == {EX + "rex"}
        assert len(builds) == 1  # a graph with imports to read is not the rewrite


def _ontology(iri) -> StarGraph:
    lib = StarGraph()
    lib.add((iri, TYPE, ox.NamedNode(OWL + "Ontology")))
    return lib


class TestSharedCopies:
    def test_query_then_star_query_with_one_object_share_one_copy(self, builds):
        g = graph()
        obj = StarEntailment(RL)
        assert rows(entail(g, obj).query(Q)) == {EX + "rex"}
        assert rows(StarQuery(Q, entailment=obj).query(g)) == {EX + "rex"}
        assert len(builds) == 1

    def test_two_objects_hold_separate_copies(self, builds):
        g = graph()
        a, b = StarEntailment(RL), StarEntailment(RL)
        entail(g, a).query(Q)
        entail(g, b).query(Q)
        entail(g, a).query(Q)
        assert len(builds) == 2
        a.clear(g)
        entail(g, b).query(Q)  # b's copy is not a's to clear
        assert len(builds) == 2

    def test_infer_keeps_no_copy_and_reads_no_copy(self, builds):
        g = graph()
        obj = StarEntailment(RL)
        entail(g, obj).infer()
        assert builds == [] and not obj._kept
        entail(g, obj).query(Q)
        entail(g, obj).infer()
        assert len(builds) == 1


class TestTheObjectsEntailmentIsItsOwn:
    def test_another_object_replaces_the_bound_one_as_a_whole_and_a_call_cannot(self):
        ont = StarGraph()
        ont.add((n("Dog"), SUB, n("Animal")))
        data = StarGraph()
        data.add((n("rex"), TYPE, n("Dog")))
        q = StarQuery(Q, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont))
        assert rows(q.query(data)) == {EX + "rex"}
        assert rows(q.copy(entailment=StarEntailment(ENTAILMENT.RDFS)).query(data)) == set()  # the bound ont_graph does not fall through
        assert rows(q.copy(entailment=ENTAILMENT.RDFS).query(data)) == set()
        assert rows(q.query(data)) == {EX + "rex"}  # and the bound one is unchanged
        with pytest.raises(TypeError, match="entailment"):
            q.query(data, entailment=ENTAILMENT.RDFS)

    def test_the_bound_loader_does_not_fall_through_either(self):
        data = StarGraph()
        ont = StarGraph()
        ont.add((n("root"), TYPE, ox.NamedNode(OWL + "Ontology")))
        ont.add((n("root"), ox.NamedNode(OWL + "imports"), n("lib")))
        q = StarQuery("ASK {}", entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, imports_loader=as_test_loader(_ontology)))
        q.query(data)
        with pytest.raises(ExecutionError) as caught:
            q.copy(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)).query(data)
        assert caught.value.kind == "import"
        data.imports_loader = as_test_loader(_ontology)  # the data graph's loader is not the ontology's (#226: the loaders never fall back to each other)
        ont.imports_loader = as_test_loader(_ontology)
        with pytest.raises(ExecutionError):
            q.copy(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)).query(data)


class TestImports:
    def _importing(self) -> StarGraph:
        """The ontology graph that imports ``lib`` (the data graph's own imports are the graph's: ``follow_imports``)."""
        g = StarGraph()
        g.add((n("root"), TYPE, ox.NamedNode(OWL + "Ontology")))
        g.add((n("root"), ox.NamedNode(OWL + "imports"), n("lib")))
        return g

    def test_an_object_with_a_loader_resolves_the_imports(self):
        seen: list = []

        def loader(iri):
            seen.append(iri)
            return _ontology(iri)

        ont, g = self._importing(), graph()
        assert rows(entail(g, StarEntailment(RL, ont_graph=ont, imports_loader=as_test_loader(loader))).query(Q)) == {EX + "rex"}
        assert seen == [n("lib")]
        entail(g, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, imports_loader=as_test_loader(loader))).infer()

    def test_an_object_without_one_raises_the_all_or_nothing_error(self):
        ont, g = self._importing(), graph()
        for call in (
            lambda: entail(g, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)).query(Q),
            lambda: entail(g, StarEntailment(RL, ont_graph=ont)).query(Q),
            lambda: entail(g, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)).infer(),
        ):
            with pytest.raises(ExecutionError) as caught:
                call()
            assert caught.value.kind == "import" and caught.value.unresolved == (n("lib"),)

    def test_follow_imports_false_on_the_object_skips_them(self):
        ont, g = self._importing(), graph()
        assert rows(entail(g, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, follow_imports=False)).query(Q)) == {EX + "rex"}


class TestCacheSetting:
    def test_changing_the_setting_between_calls_takes_effect(self, builds):
        g = graph()
        obj = StarEntailment(RL)
        entail(g, obj).query(Q)
        entail(g, obj).query(Q)
        assert len(builds) == 1
        obj.cache = "drop"  # discards what was made under "auto", and keeps nothing from now on
        entail(g, obj).query(Q)
        entail(g, obj).query(Q)
        assert len(builds) == 3 and not obj._kept.get(next(iter(obj._kept), None))
        obj.cache = "no-refresh"
        entail(g, obj).query(Q)
        g.add((n("tom"), TYPE, n("Dog")))
        assert rows(entail(g, obj).query(Q)) == {EX + "rex"}  # the kept copy is served though the data changed
        assert len(builds) == 4
        obj.cache = "auto"
        assert rows(entail(g, obj).query(Q)) == {EX + "rex", EX + "tom"}

    def test_a_bad_value_is_refused_where_it_is_set(self):
        with pytest.raises(ValueError, match="cache must be one of"):
            StarEntailment(RL, cache="sometimes")
        obj = StarEntailment(RL)
        with pytest.raises(ValueError, match="cache must be one of"):
            obj.cache = "sometimes"
