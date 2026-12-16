"""``ont_graph=`` of ``infer()`` and ``query(entailment=)``: an ontology kept apart from the data, read by the reasoner and not in the result."""

from __future__ import annotations

import pytest
from starlayer.graph import StarEntailment, StarLayerGraph
from starlayer.graph.entailment.infer import ENTAILMENT

EX = "http://example.org/"
PREFIXES = f"@prefix ex: <{EX}> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix owl: <http://www.w3.org/2002/07/owl#> . "
ONTOLOGY = PREFIXES + "ex:Manager rdfs:subClassOf ex:Employee . ex:Employee rdfs:subClassOf ex:Person ."
DATA = PREFIXES + "ex:alice a ex:Manager ."

ALICE_EMPLOYEE = (f"{EX}alice", "http://www.w3.org/1999/02/22-rdf-syntax-ns#type", f"{EX}Employee")


def graph(text):
    g = StarLayerGraph()
    g.parse(data=text, format="turtle")
    return g


def has(g, s, p, o):
    return any((a.value, b.value, c.value) == (s, p, o) for a, b, c in g.triples() if hasattr(c, "value"))


def holds_ontology(g):
    return has(g, f"{EX}Manager", "http://www.w3.org/2000/01/rdf-schema#subClassOf", f"{EX}Employee")


@pytest.mark.parametrize("regime", [ENTAILMENT.RDFS, ENTAILMENT["OWL-RDF-Based"]])
def test_infer_reads_the_ontology_graph_and_leaves_its_triples_out_of_the_result(regime):
    data, ontology = graph(DATA), graph(ONTOLOGY)
    closed = data.infer(entailment=StarEntailment(regime, ont_graph=ontology))
    assert has(closed, *ALICE_EMPLOYEE)
    assert not holds_ontology(closed)
    assert len(data) == 1 and len(ontology) == 2  # neither input is changed


def test_infer_without_the_ontology_graph_does_not_know_the_ontology():
    assert not has(graph(DATA).infer(entailment=ENTAILMENT.RDFS), *ALICE_EMPLOYEE)


def test_infer_delta_and_in_place_modes_take_the_ontology_graph_too():
    data = graph(DATA)
    delta = data.infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=graph(ONTOLOGY)), mode="delta")
    assert has(delta, *ALICE_EMPLOYEE) and not holds_ontology(delta)
    same = data.infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=graph(ONTOLOGY)), mode="in-place")
    assert same is data and has(data, *ALICE_EMPLOYEE) and not holds_ontology(data)


def test_infer_takes_an_iterable_of_triples_as_the_ontology():
    triples = list(graph(ONTOLOGY).triples())
    assert has(graph(DATA).infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=triples)), *ALICE_EMPLOYEE)


def test_infer_rejects_an_ontology_that_is_not_triples():
    with pytest.raises(TypeError, match="ont_graph"):
        graph(DATA).infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=5))
    with pytest.raises(TypeError, match="triples"):
        graph(DATA).infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=["not a triple"]))


ASK = f"ASK {{ <{EX}alice> a <{EX}Employee> }}"


def test_query_with_an_owl_regime_reads_the_ontology_graph():
    data = graph(DATA)
    assert not data.query(ASK, entailment=ENTAILMENT["OWL-RDF-Based"]).askAnswer
    assert data.query(ASK, entailment=StarEntailment(ENTAILMENT["OWL-RDF-Based"], ont_graph=graph(ONTOLOGY))).askAnswer
    assert len(data) == 1


def test_query_sees_a_change_to_the_ontology_graph_with_cache_auto():
    data, ontology = graph(DATA), graph(PREFIXES)
    assert not data.query(ASK, entailment=StarEntailment(ENTAILMENT["OWL-RDF-Based"], ont_graph=ontology)).askAnswer
    ontology.parse(data=ONTOLOGY, format="turtle")
    assert data.query(ASK, entailment=StarEntailment(ENTAILMENT["OWL-RDF-Based"], ont_graph=ontology)).askAnswer


@pytest.mark.parametrize("regime", [ENTAILMENT.RDF, ENTAILMENT.RDFS])
def test_query_with_rdf_or_rdfs_reads_the_ontology_graph_through_the_closed_copy(regime):
    data = graph(DATA)
    assert not data.query(ASK, entailment=regime).askAnswer
    answer = data.query(ASK, entailment=StarEntailment(regime, ont_graph=graph(ONTOLOGY))).askAnswer
    assert answer is (regime == ENTAILMENT.RDFS)
    assert len(data) == 1


def test_query_with_rdfs_reads_the_imported_ontology():
    data = graph(DATA + f" <{EX}data> owl:imports <{EX}ont> .")
    ontology = graph(ONTOLOGY + f" <{EX}ont> a owl:Ontology .")
    assert data.query(ASK, entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=lambda iri: ontology)).askAnswer
