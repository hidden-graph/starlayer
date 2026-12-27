"""The fetched import documents are kept by the StarLoader, by IRI: every object that uses the same loader object shares them."""

from __future__ import annotations

import pickle
import threading
import time

import pyoxigraph as ox
import pytest

from starlayer.errors import ExecutionError
from starlayer.graph import StarEntailment, StarGraph, StarLoader
from starlayer.shacl import StarShacl
from starlayer.sparql import StarQuery, StarRuleSet
from tests.support.loaders import FakeLoader

RDF_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
OWL_ONT = ox.NamedNode("http://www.w3.org/2002/07/owl#Ontology")
IMPORTS = ox.NamedNode("http://www.w3.org/2002/07/owl#imports")
LIB = ox.NamedNode("http://e/lib")
LIB2 = ox.NamedNode("http://e/lib2")
ASK = StarQuery("ASK { ?s ?p ?o }")


def counting(delay: float = 0.0):
    calls: list = []

    def load(iri, kind="graph"):
        calls.append((iri, kind))
        if delay:
            time.sleep(delay)
        if kind == "rules":
            return "RULE { ?s a <http://e/D> } WHERE { ?s a <http://e/C> }"
        g = StarGraph()
        g.add((iri, RDF_TYPE, OWL_ONT))
        g.add((ox.NamedNode("http://e/in-" + iri.value[-4:]), ox.NamedNode("http://e/p"), ox.BlankNode("x")))
        return g

    return FakeLoader(load), calls


def importing(loader, *iris, **kw):
    g = StarGraph(imports_loader=loader, follow_imports=True, **kw)
    for iri in iris:
        g.add((ox.NamedNode("http://e/o"), IMPORTS, iri))
    g.add((ox.NamedNode("http://e/o"), RDF_TYPE, OWL_ONT))
    return g


def asked(calls):
    return [iri for iri, _kind in calls]


# ---- sharing -------------------------------------------------------------------------------------------------------------------

def test_two_graphs_with_one_loader_fetch_an_iri_once_and_two_loaders_fetch_it_twice():
    loader, calls = counting()
    ASK.query(importing(loader, LIB))
    ASK.query(importing(loader, LIB))
    assert asked(calls) == [LIB]
    other, other_calls = counting()
    ASK.query(importing(other, LIB))
    assert asked(other_calls) == [LIB]  # another loader object has its own documents


def test_a_loader_with_a_stricter_allow_list_is_not_served_from_another_loaders_documents(tmp_path):
    (tmp_path / "lib.ttl").write_text("@prefix owl: <http://www.w3.org/2002/07/owl#> . <http://e/lib> a owl:Ontology .")
    open_loader = StarLoader(base={"http://e/": tmp_path})
    strict = StarLoader(base={"http://e/": tmp_path}, allow=["http://other/"])
    ASK.query(importing(open_loader, LIB))
    assert ("graph", LIB) in open_loader._documents
    with pytest.raises(ExecutionError) as caught:
        ASK.query(importing(strict, LIB))
    assert caught.value.kind == "import" and not strict._documents


def test_a_rule_set_a_shapes_graph_and_an_ontology_share_through_one_loader():
    loader, calls = counting()
    rules = "IMPORTS <http://e/rules1>\nRULE { ?s a <http://e/E> } WHERE { ?s a <http://e/C> }"
    StarRuleSet(rules, imports_loader=loader)
    StarRuleSet(rules, imports_loader=loader)
    assert calls == [(ox.NamedNode("http://e/rules1"), "rules")]
    shapes = StarGraph().parse(data="@prefix owl: <http://www.w3.org/2002/07/owl#> . <http://e/o> a owl:Ontology ; owl:imports <http://e/lib> .", format="turtle")
    StarShacl(shapes, imports_loader=loader)
    StarShacl(shapes, imports_loader=loader)
    assert asked(calls).count(LIB) == 1
    ontology = StarGraph()
    ontology.add((ox.NamedNode("http://e/o2"), IMPORTS, LIB))
    ontology.add((ox.NamedNode("http://e/o2"), RDF_TYPE, OWL_ONT))
    data = StarGraph()
    data.add((ox.NamedNode("http://e/a"), RDF_TYPE, ox.NamedNode("http://e/C")))
    StarEntailment("http://www.w3.org/ns/entailment/RDFS", ont_graph=ontology, imports_loader=loader).view(data)
    assert asked(calls).count(LIB) == 1  # the same document served the graph, the shapes and the ontology


# ---- dropping ------------------------------------------------------------------------------------------------------------------

def test_refresh_imports_clear_cache_and_the_loaders_clear_cache_each_make_the_next_use_ask_again():
    loader, calls = counting()
    g = importing(loader, LIB)
    ASK.query(g)
    assert asked(calls) == [LIB]
    assert g.refresh_imports() is g
    ASK.query(g)
    assert asked(calls) == [LIB, LIB]
    assert g.clear_cache() is g
    ASK.query(g)
    assert asked(calls) == [LIB, LIB, LIB]
    assert loader.clear_cache() is loader and not loader._documents
    ASK.query(g)  # the merged copy the graph kept is stale too
    assert asked(calls) == [LIB] * 4


def test_refresh_imports_drops_only_the_documents_of_that_objects_imports():
    loader, calls = counting()
    one, two = importing(loader, LIB), importing(loader, LIB2)
    ASK.query(one)
    ASK.query(two)
    one.refresh_imports()
    assert ("graph", LIB) not in loader._documents and ("graph", LIB2) in loader._documents
    ASK.query(two)
    assert asked(calls) == [LIB, LIB2]  # the other graph's document stayed, and its merged copy is still valid


def test_a_write_asks_the_loader_only_for_a_new_import():
    loader, calls = counting()
    g = importing(loader, LIB)
    ASK.query(g)
    g.add((ox.NamedNode("http://e/o"), IMPORTS, LIB2))
    ASK.query(g)
    assert asked(calls) == [LIB, LIB2]


def test_a_rule_sets_refresh_imports_and_clear_cache_drop_its_rule_documents():
    loader, calls = counting()
    rules = StarRuleSet("IMPORTS <http://e/rules1>\nRULE { ?s a <http://e/E> } WHERE { ?s a <http://e/C> }", imports_loader=loader)
    rules.refresh_imports()
    assert len(calls) == 2
    rules.clear_cache()
    assert len(calls) == 3


def test_a_change_of_a_setting_drops_the_documents_that_passed_the_old_rules():
    loader, _calls = counting()
    ASK.query(importing(loader, LIB))
    assert loader._documents
    loader.timeout = 5
    assert not loader._documents


def test_a_consumer_does_not_change_the_document_it_received():
    loader, _calls = counting()
    g = importing(loader, LIB)
    ASK.query(g)
    document = loader._documents[("graph", LIB)]
    before = list(document.triples())
    from starlayer.graph.followed import followed

    merged = followed(g)
    merged.add((ox.NamedNode("http://e/x"), ox.NamedNode("http://e/p"), ox.NamedNode("http://e/y")))
    ASK.query(g)
    assert list(document.triples()) == before and loader._documents[("graph", LIB)] is document


# ---- what it is not ------------------------------------------------------------------------------------------------------------

def test_the_registry_is_not_a_setting_and_a_copy_a_pickle_and_from_dict_make_an_empty_one():
    loader = StarLoader(timeout=7)
    loader._documents[("graph", LIB)] = object()
    assert "_documents" not in loader.to_dict() and "_documents" not in repr(loader) and not any("document" in n for n in StarLoader.SETTINGS)
    assert loader == StarLoader(timeout=7)  # equal whatever the loaders hold
    assert loader.copy() == loader and not loader.copy()._documents and loader._documents
    pickled = StarLoader(timeout=7)
    pickled._documents[("graph", LIB)] = ("x",)
    again = pickle.loads(pickle.dumps(pickled))
    assert again == loader and not again._documents
    assert not StarLoader.from_dict(loader.to_dict())._documents
    import copy as copy_module

    assert not copy_module.copy(loader)._documents and not copy_module.deepcopy(loader)._documents


def test_loaders_compare_by_settings_whatever_they_hold_and_stay_unhashable():
    one, two = StarLoader(), StarLoader()
    one._documents[("graph", LIB)] = 1
    assert one == two
    with pytest.raises(TypeError):
        hash(one)


# ---- threads -------------------------------------------------------------------------------------------------------------------

def test_threads_asking_for_one_import_through_one_loader_fetch_it_once():
    loader, calls = counting(delay=0.2)
    graphs = [importing(loader, LIB) for _ in range(4)]
    errors: list = []

    def run(g):
        try:
            ASK.query(g)
        except Exception as exc:  # noqa: BLE001  (the test reports it)
            errors.append(exc)

    threads = [threading.Thread(target=run, args=(g,)) for g in graphs]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors and asked(calls) == [LIB]
