"""``clear_cache()``: one name for "drop what this object has kept". It never changes the settings or the data; the next use rebuilds, and a loader is asked again."""

from __future__ import annotations

import pyoxigraph as ox
import pytest

from starlayer.graph import StarDataset, StarEntailment, StarGraph, StarLoader, StarPrefixSet
from starlayer.shacl import StarShacl
from starlayer.sparql import StarQuery, StarRuleSet
from tests.support.loaders import FakeLoader

RDFS = "http://www.w3.org/ns/entailment/RDFS"
OWL_ONT = ox.NamedNode("http://www.w3.org/2002/07/owl#Ontology")
IMPORTS = ox.NamedNode("http://www.w3.org/2002/07/owl#imports")
LIB = ox.NamedNode("http://e/lib")
SH = "@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . @prefix owl: <http://www.w3.org/2002/07/owl#> . "


def counting():
    calls: list = []

    def load(iri, kind="graph"):
        calls.append(iri)
        g = StarGraph()
        g.add((iri, ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"), OWL_ONT))
        return g

    return FakeLoader(load), calls


def importing_graph(loader, **kw):
    g = StarGraph(imports_loader=loader, follow_imports=True, **kw)
    g.add((ox.NamedNode("http://e/o"), ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"), OWL_ONT))
    g.add((ox.NamedNode("http://e/o"), IMPORTS, LIB))
    g.add((ox.NamedNode("http://e/a"), ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"), ox.NamedNode("http://e/C")))
    return g


# ---- the graph objects ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("cls", [StarGraph, StarDataset])
def test_a_graph_or_dataset_clears_both_kinds_with_one_name_and_the_old_names_are_gone(cls):
    g = cls()
    assert g.clear_cache() is g
    for old in ("clear_entailment_cache", "clear_imports_cache"):
        assert not hasattr(g, old)
        with pytest.raises(AttributeError):
            getattr(g, old)


def test_clear_cache_never_changes_a_graphs_settings_or_data():
    loader, _ = counting()
    g = importing_graph(loader, entailment=RDFS)
    before = (g.to_dict(), set(g.triples()), g.imports_loader, g.follow_imports, g.entailment, dict(g.prefixes))
    g.clear_cache()
    assert (g.to_dict(), set(g.triples()), g.imports_loader, g.follow_imports, g.entailment, dict(g.prefixes)) == before


def test_after_clear_cache_the_next_use_rebuilds_and_gives_the_same_answers_and_the_loader_is_asked_again():
    loader, calls = counting()
    g = importing_graph(loader, entailment=RDFS)
    query = StarQuery("SELECT ?c WHERE { <http://e/a> a ?c }")
    first = sorted(map(str, query.query(g)))
    assert calls == [LIB]
    query.query(g)
    assert calls == [LIB]  # kept
    held = g.entailment.view(g)
    g.clear_cache()
    assert g.entailment.view(g) is not held  # the entailed copy is made again
    assert sorted(map(str, query.query(g))) == first
    assert calls == [LIB, LIB]  # the loader is asked again


def test_a_dataset_is_cleared_the_same_way():
    loader, calls = counting()
    d = StarDataset(imports_loader=loader, follow_imports=True)
    d.add((ox.NamedNode("http://e/o"), IMPORTS, LIB, None))
    StarQuery("ASK { ?s ?p ?o }").query(d)
    d.clear_cache()
    StarQuery("ASK { ?s ?p ?o }").query(d)
    assert calls == [LIB, LIB]


def test_refresh_imports_reloads_only_the_imports_and_not_the_entailed_copies():
    loader, calls = counting()
    g = importing_graph(loader, entailment=RDFS)
    StarQuery("ASK { ?s ?p ?o }").query(g)
    g.refresh_imports()
    StarQuery("ASK { ?s ?p ?o }").query(g)
    assert calls == [LIB, LIB]


# ---- the entailment ------------------------------------------------------------------------------------------------------------

def test_an_entailment_clear_cache_keeps_its_optional_graph_argument_and_the_old_name_is_gone():
    a, b = StarGraph(), StarGraph()
    for g in (a, b):
        g.add((ox.NamedNode("http://e/rex"), ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"), ox.NamedNode("http://e/Dog")))
    e = StarEntailment(RDFS)
    va, vb = e.view(a), e.view(b)
    assert e.clear_cache(a) is e
    assert e.view(b) is vb and e.view(a) is not va  # only that graph's copy
    vb = e.view(b)
    e.clear_cache()
    assert e.view(b) is not vb
    with pytest.raises(AttributeError):
        e.clear  # noqa: B018
    assert e.regimes == StarEntailment(RDFS).regimes  # the settings are never changed


def test_an_entailment_asks_the_loader_of_its_ontology_again():
    loader, calls = counting()
    ontology = StarGraph()
    ontology.add((ox.NamedNode("http://e/o"), IMPORTS, LIB))
    ontology.add((ox.NamedNode("http://e/o"), ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"), OWL_ONT))
    e = StarEntailment(RDFS, ont_graph=ontology, imports_loader=loader)
    data = StarGraph()
    data.add((ox.NamedNode("http://e/rex"), ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"), ox.NamedNode("http://e/Dog")))
    e.view(data)
    e.view(data)
    assert calls == [LIB]
    settings = e.to_dict()
    e.clear_cache()
    e.view(data)
    assert calls == [LIB, LIB] and e.to_dict() == settings


# ---- the processor -------------------------------------------------------------------------------------------------------------

def test_a_processor_drops_its_plan_and_asks_its_loader_again():
    loader, calls = counting()
    shapes = StarGraph().parse(data=SH + "<http://e/o> a owl:Ontology ; owl:imports <http://e/lib> . ex:S a sh:NodeShape ; sh:targetClass ex:C .", format="turtle")
    p = StarShacl(shapes, imports_loader=loader)
    assert calls == [LIB]
    settings = p.to_dict()
    data = StarGraph().parse(data="@prefix ex: <http://e/> . ex:a a ex:C .", format="turtle")
    first = p.validate(data).conforms
    assert calls == [LIB]
    assert p.clear_cache() is p
    assert p.validate(data).conforms is first
    assert calls == [LIB, LIB] and p.to_dict() == settings


def test_a_processor_refresh_imports_is_the_same_reload():
    loader, calls = counting()
    shapes = StarGraph().parse(data=SH + "<http://e/o> a owl:Ontology ; owl:imports <http://e/lib> . ex:S a sh:NodeShape .", format="turtle")
    p = StarShacl(shapes, imports_loader=loader)
    assert p.refresh_imports() is p
    p.validate(StarGraph())
    assert calls == [LIB, LIB]


# ---- the rule set --------------------------------------------------------------------------------------------------------------

def test_a_rule_set_clear_cache_reads_its_imports_again_and_keeps_its_settings():
    asked: list = []

    def load(iri, kind="graph"):
        asked.append((iri, kind))
        return "RULE { ?s a <http://e/D> } WHERE { ?s a <http://e/C> }"

    rules = StarRuleSet("IMPORTS <http://e/lib>", imports_loader=FakeLoader(load))
    assert [i for i, _ in asked] == [LIB] or len(asked) == 1
    before = (rules.to_dict(), rules.source)
    assert rules.clear_cache() is rules
    assert len(asked) == 2 and (rules.to_dict(), rules.source) == before


def test_a_rule_set_without_imports_is_cleared_without_a_loader():
    rules = StarRuleSet("RULE { ?s a <http://e/D> } WHERE { ?s a <http://e/C> }")
    assert rules.clear_cache() is rules


# ---- the objects that keep nothing ---------------------------------------------------------------------------------------------

def test_a_query_and_a_prefix_set_keep_nothing_and_have_no_clear_cache():
    for obj in (StarQuery("ASK {}"), StarPrefixSet({"ex": "http://e/"})):
        assert not hasattr(obj, "clear_cache")
    assert StarLoader().clear_cache() is not None  # a loader keeps the documents it fetched (tests/graph/unit/test_loader_registry.py)


def test_a_prefix_sets_clear_still_removes_prefixes():
    p = StarPrefixSet({"ex": "http://e/"})
    p.clear()
    assert dict(p) == {}


def test_a_graphs_clear_still_removes_triples():
    g = StarGraph()
    g.add((ox.NamedNode("http://e/a"), ox.NamedNode("http://e/p"), ox.NamedNode("http://e/b")))
    g.clear()
    assert len(g) == 0
