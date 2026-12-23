"""The one import rule for ``infer()`` and ``query(entailment=)`` (#226, stage 1; it reverses the reasoner-only loading of #224 and #225): a data
graph whose ``follow_imports`` is true must resolve its ``owl:imports`` with its own ``imports_loader`` or raise ``ExecutionError`` kind
``"import"``, for every regime; a graph that does not follow reads none and needs no loader; ``StarEntailment`` settings do not reach the data
graph. The rule itself is tested in ``test_import_resolution.py``."""

from __future__ import annotations

from tests.support.loaders import as_test_loader
import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import ENTAILMENT, StarEntailment, StarGraph
from tests.support.entailment import entail

EX = "http://example.org/"
OWL = "http://www.w3.org/2002/07/owl#"
RDF_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
IMPORTS = ox.NamedNode(OWL + "imports")
ONTOLOGY = ox.NamedNode(OWL + "Ontology")


def n(local: str) -> ox.NamedNode:
    return ox.NamedNode(EX + local)


def ontology(iri: ox.NamedNode, *more: tuple) -> StarGraph:
    g = StarGraph()
    g.add((iri, RDF_TYPE, ONTOLOGY))
    for t in more:
        g.add(t)
    return g


def importing(*iris: ox.NamedNode, **kw) -> StarGraph:
    g = StarGraph(**kw)
    g.add((n("root"), RDF_TYPE, ONTOLOGY))
    for iri in iris:
        g.add((n("root"), IMPORTS, iri))
    return g


class Loader:
    def __init__(self, graphs: dict) -> None:
        self.graphs = graphs
        self.calls: list = []

    def __call__(self, iri):
        self.calls.append(iri)
        return self.graphs.get(iri)


# ---- infer() and query(entailment=) -----------------------------------------------------------------------------------

OWL_RL = ENTAILMENT["OWL-RDF-Based"]
SUBCLASS = ox.NamedNode("http://www.w3.org/2000/01/rdf-schema#subClassOf")


@pytest.mark.parametrize("regime", [ENTAILMENT.RDF, ENTAILMENT.RDFS])
def test_rdf_and_rdfs_entailment_resolve_the_imports_of_a_following_graph(regime):
    g = importing(n("a"), follow_imports=True)
    g.add((n("x"), n("p"), n("y")))
    with pytest.raises(ExecutionError) as caught:
        entail(g, regime).infer()
    assert caught.value.kind == "import" and caught.value.unresolved == (n("a"),)
    g.follow_imports = False  # the graph's own flag skips them
    assert entail(g, StarEntailment(regime)).infer() is not None


@pytest.mark.parametrize("regime", [ENTAILMENT.RDF, ENTAILMENT.RDFS, OWL_RL])
def test_a_graph_that_does_not_follow_reads_no_import_and_needs_no_loader(regime):
    pytest.importorskip("owlrl")
    g = importing(n("a"))
    g.add((n("x"), n("p"), n("y")))
    assert entail(g, regime).infer() is not None
    assert entail(g, regime).query("ASK { ?s ?p ?o }").askAnswer is True


def test_rdfs_entailment_reads_the_imported_ontology_and_leaves_it_out_of_the_result():
    g = importing(n("a"), follow_imports=True)
    g.add((n("fido"), RDF_TYPE, n("Dog")))
    g.imports_loader = as_test_loader(Loader({n("a"): ontology(n("a"), (n("Dog"), SUBCLASS, n("Animal")))}))
    result = entail(g, ENTAILMENT.RDFS).infer()
    assert (n("fido"), RDF_TYPE, n("Animal")) in result
    assert (n("Dog"), SUBCLASS, n("Animal")) not in result


def test_infer_with_an_owl_regime_raises_for_an_unresolved_import_and_accepts_a_loader():
    pytest.importorskip("owlrl")
    g = importing(n("a"), follow_imports=True)
    g.add((n("Dog"), SUBCLASS, n("Animal")))
    with pytest.raises(ExecutionError) as caught:
        entail(g, OWL_RL).infer()
    assert caught.value.kind == "import" and caught.value.unresolved == (n("a"),)
    g.imports_loader = as_test_loader(Loader({n("a"): ontology(n("a"), (n("fido"), RDF_TYPE, n("Dog")))}))
    result = entail(g, OWL_RL).infer()
    assert (n("fido"), RDF_TYPE, n("Animal")) in result  # the imported fact took part in the reasoning
    assert (n("fido"), RDF_TYPE, n("Dog")) not in result  # and is not part of the result


def test_query_with_an_owl_regime_raises_for_an_unresolved_import():
    pytest.importorskip("owlrl")
    g = importing(n("a"), follow_imports=True)
    with pytest.raises(ExecutionError) as caught:
        entail(g, OWL_RL).query("ASK { ?s ?p ?o }")
    assert caught.value.kind == "import"


# ---- the graph's own settings (#226) ----------------------------------------------------------------------------------------


def _dog_world(**kw) -> tuple[StarGraph, Loader]:
    loader = Loader({n("a"): ontology(n("a"), (n("fido"), RDF_TYPE, n("Dog")))})
    g = importing(n("a"), follow_imports=True, **kw)
    g.add((n("Dog"), SUBCLASS, n("Animal")))
    return g, loader


def test_infer_and_query_use_the_loader_the_graph_carries():
    pytest.importorskip("owlrl")
    g, loader = _dog_world()
    g.imports_loader = as_test_loader(loader)
    assert (n("fido"), RDF_TYPE, n("Animal")) in entail(g, OWL_RL).infer()
    assert entail(g, OWL_RL).query("ASK { <http://example.org/fido> a <http://example.org/Animal> }").askAnswer is True
    assert loader.calls == [n("a")]  # one fetch served both, kept until the imports change


def test_the_entailment_object_cannot_change_the_graphs_imports():
    pytest.importorskip("owlrl")
    g, loader = _dog_world()
    g.imports_loader = as_test_loader(loader)
    other = Loader({n("a"): ontology(n("a"), (n("rex"), RDF_TYPE, n("Dog")))})
    result = entail(g, StarEntailment(OWL_RL, imports_loader=as_test_loader(other))).infer()  # the object's loader is the ontology's, not the data graph's
    assert (n("fido"), RDF_TYPE, n("Animal")) in result and (n("rex"), RDF_TYPE, n("Animal")) not in result
    assert other.calls == []
    entail(g, StarEntailment(OWL_RL, follow_imports=False)).infer()  # nor skip them
    assert loader.calls == [n("a")]
    unresolved, _ = _dog_world()
    with pytest.raises(ExecutionError):
        entail(unresolved, StarEntailment(OWL_RL, follow_imports=False, imports_loader=as_test_loader(loader))).infer()


def test_a_graph_that_does_not_follow_its_imports_skips_the_step():
    pytest.importorskip("owlrl")
    g, _ = _dog_world()
    g.follow_imports = False
    assert entail(g, OWL_RL).infer() is not None
    assert entail(g, OWL_RL).query("ASK { ?s ?p ?o }").askAnswer is True


def test_a_changed_loader_is_a_different_entailed_copy():
    pytest.importorskip("owlrl")
    g, loader = _dog_world()
    ask = "ASK { <http://example.org/rex> a <http://example.org/Animal> }"
    g.imports_loader = as_test_loader(loader)
    assert entail(g, OWL_RL).query(ask).askAnswer is False
    g.imports_loader = as_test_loader(Loader({n("a"): ontology(n("a"), (n("rex"), RDF_TYPE, n("Dog")))}))
    assert entail(g, OWL_RL).query(ask).askAnswer is True  # the same store, other imported triples: not the kept copy


def test_rdf_and_rdfs_ask_the_loader_like_the_owl_regimes():
    loader = Loader({n("a"): ontology(n("a"))})
    g = importing(n("a"), imports_loader=as_test_loader(loader), follow_imports=True)
    entail(g, ENTAILMENT.RDFS).infer()
    entail(g, ENTAILMENT.RDFS).query("ASK { ?s ?p ?o }")
    assert n("a") in loader.calls
