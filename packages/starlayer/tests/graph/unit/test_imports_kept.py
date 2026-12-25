"""The imports of an ontology and of a shapes graph are fetched once and kept, as a data graph's are: a write to the graph merges what was fetched
again and asks the loader only for an import that is new; ``refresh_imports()`` loads them again (decided 2026-12-21)."""

from __future__ import annotations

import pyoxigraph as ox
from starlayer.graph import ENTAILMENT, StarEntailment, StarGraph
from starlayer.shacl import StarShaclProcessor
from tests.support.loaders import FakeLoader
from tests.support.entailment import entail

OWL = "http://www.w3.org/2002/07/owl#"
EX = "http://example.org/"
TRIPLE = (ox.NamedNode(EX + "z"), ox.NamedNode(EX + "p"), ox.NamedNode(EX + "q"))


def _doc(iri: str, extra: str = "") -> StarGraph:
    g = StarGraph()
    g.parse(data=f"<{iri}> a <{OWL}Ontology> . {extra}", format="turtle")
    return g


def _loader():
    calls: list[str] = []

    def load(iri):
        calls.append(iri.value.rsplit("/", 1)[-1])
        if iri.value.endswith("common"):
            return _doc(iri.value, f"<{EX}CommonShape> a <http://www.w3.org/ns/shacl#NodeShape> .")
        if iri.value.endswith("onto"):
            return _doc(iri.value, f"<{EX}Manager> <http://www.w3.org/2000/01/rdf-schema#subClassOf> <{EX}Employee> .")
        return None

    return FakeLoader(load), calls


def test_a_shapes_graph_keeps_its_imports_across_writes_until_refresh_imports():
    loader, calls = _loader()
    shapes = StarGraph()
    shapes.parse(data=f"<{EX}main> a <{OWL}Ontology> ; <{OWL}imports> <{EX}common> . <{EX}S> a <http://www.w3.org/ns/shacl#NodeShape> ; <http://www.w3.org/ns/shacl#targetClass> <{EX}P> .", format="turtle")
    data = StarGraph()
    data.parse(data=f"<{EX}a> a <{EX}P> .", format="turtle")
    processor = StarShaclProcessor(shacl_graph=shapes, imports_loader=loader)
    assert calls == ["common"]
    shapes.add(TRIPLE)
    processor.validate(data_graph=data)
    assert calls == ["common"]  # a write to the shapes graph: merged again, not fetched again
    assert processor.refresh_imports() is processor
    processor.validate(data_graph=data)
    assert calls == ["common", "common"]


def test_an_ontology_keeps_its_imports_across_writes_until_refresh_imports():
    loader, calls = _loader()
    ontology = StarGraph()
    ontology.parse(data=f"<{EX}o> <{OWL}imports> <{EX}onto> .", format="turtle")
    data = StarGraph()
    data.parse(data=f"<{EX}x> a <{EX}Manager> .", format="turtle")
    entailment = StarEntailment(ENTAILMENT.RDFS, ont_graph=ontology, imports_loader=loader)
    ask = f"ASK {{ ?s a <{EX}Employee> }}"
    assert entail(data, entailment).query(ask).askAnswer
    assert calls == ["onto"]
    ontology.add(TRIPLE)
    assert entail(data, entailment).query(ask).askAnswer  # the imported document is still part of it
    assert calls == ["onto"]
    assert entailment.refresh_imports() is entailment
    entail(data, entailment).query(ask)
    assert calls == ["onto", "onto"]


def test_a_rule_set_resolves_once_and_refresh_imports_reads_its_imports_again():
    from starlayer.sparql import StarRuleSet

    calls: list[int] = []

    def rules_text(iri, kind="graph"):
        calls.append(len(calls))
        return f"PREFIX ex: <{EX}>\nRULE {{ ?x ex:c ?y }} WHERE {{ ?x ex:d{len(calls)} ?y }}"

    rules = StarRuleSet(f"IMPORTS <{EX}rules>\nPREFIX ex: <{EX}>\nRULE {{ ?x ex:a ?y }} WHERE {{ ?x ex:b ?y }}", imports_loader=FakeLoader(rules_text))
    assert len(calls) == 1 and len(rules.rules) == 2 and rules.is_resolved
    data = StarGraph()
    data.parse(data=f"<{EX}x> <{EX}b> <{EX}y> .", format="turtle")
    rules.apply_srl_rules(data)
    rules.apply_srl_rules(data)
    assert len(calls) == 1  # runs never call the loader again
    assert rules.refresh_imports() is rules  # the same object, with the imports read again
    assert len(calls) == 2 and len(rules.rules) == 2 and rules.is_resolved
    from starlayer.sparql import srl

    assert f"ex:d{len(calls)}" in srl.ruleset_to_text(rules).replace(f"<{EX}d", "ex:d")  # the imported rule is the new one
    untouched = StarRuleSet("PREFIX ex: <http://example.org/>\nRULE { ?x ex:a ?y } WHERE { ?x ex:b ?y }")
    assert untouched.refresh_imports() is untouched  # nothing to read
    assert len(calls) == 2
