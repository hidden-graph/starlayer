"""Pickling is complete: StarGraph, StarDataset, StarQuery, StarRuleSet, StarEntailment, StarPrefixSet, StarLoader and StarShacl all round-trip by their
settings, and a graph or dataset keeps its ``imports_loader``, its ``follow_imports`` and its held ``entailment``."""

from __future__ import annotations

import pickle

import pytest

from starlayer.graph import StarDataset, StarEntailment, StarGraph, StarLoader, StarPrefixSet
from starlayer.shacl import StarShacl
from starlayer.sparql import StarQuery, StarRuleSet
from starlayer.starontology import local_loader
from tests.support.loaders import FakeLoader

RDFS = "http://www.w3.org/ns/entailment/RDFS"
SHAPES = """@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> .
ex:S a sh:NodeShape ; sh:targetClass ex:C ; sh:property [ sh:path ex:p ; sh:minCount 1 ] ."""
DATA = "@prefix ex: <http://e/> . ex:a a ex:C . ex:b a ex:C ; ex:p 1 ."


def roundtrip(x):
    return pickle.loads(pickle.dumps(x))


def double(x):  # module level, so Python can pickle it by name
    return x


def graph(text):
    return StarGraph().parse(data=text, format="turtle")


def test_a_loader_round_trips_by_its_settings_and_so_does_the_bundled_one():
    loader = StarLoader(allow=["http://x/"], timeout=5, max_bytes=100, base={"http://x/": "/data"}, formats={"ttl": "turtle"}, max_depth=3)
    again = roundtrip(loader)
    assert type(again) is StarLoader and again.to_dict() == loader.to_dict() and again is not loader
    bundled = roundtrip(local_loader)
    assert type(bundled) is type(local_loader) and bundled.to_dict() == local_loader.to_dict()
    assert roundtrip(FakeLoader(double)).function is double


@pytest.mark.parametrize("cls", [StarGraph, StarDataset])
def test_a_graph_or_dataset_keeps_its_loader_its_flag_and_its_entailment(cls):
    loader = StarLoader(timeout=7)
    held = StarEntailment(RDFS)
    g = cls(imports_loader=loader, follow_imports=True, entailment=held)
    again = roundtrip(g)
    assert again.imports_loader.to_dict() == loader.to_dict() and again.follow_imports is True
    assert again.entailment == held and again.entailment is not held
    plain = roundtrip(cls())
    assert plain.imports_loader is None and plain.follow_imports is False and plain.entailment.regimes == frozenset()


def test_a_graph_keeps_its_triples_with_its_settings():
    g = graph(DATA)
    g.entailment = RDFS
    g.imports_loader = StarLoader(timeout=3)
    again = roundtrip(g)
    assert len(again) == len(g) and again.entailment.regimes == g.entailment.regimes


def test_a_loader_that_python_cannot_pickle_makes_the_graph_unpicklable():
    g = StarGraph(imports_loader=FakeLoader(lambda iri: None))
    with pytest.raises((pickle.PicklingError, AttributeError, TypeError)):
        pickle.dumps(g)


def test_a_query_a_rule_set_an_entailment_and_a_prefix_set_round_trip():
    q = StarQuery("SELECT * WHERE { ?s a ex:C }", prefixes={"ex": "http://e/"}, entailment=RDFS, custom_functions={"http://e/f": double})
    q2 = roundtrip(q)
    assert q2 == q and q2 is not q and q2.custom_functions == q.custom_functions
    rules = StarRuleSet("PREFIX ex: <http://e/> RULE { ?s a ex:D } WHERE { ?s a ex:C }", entailment=RDFS)
    r2 = roundtrip(rules)
    assert r2 == rules and r2 is not rules
    e = StarEntailment(RDFS, timeout=9)
    assert roundtrip(e) == e
    p = StarPrefixSet({"ex": "http://e/"})
    assert roundtrip(p) == p


def test_a_processor_round_trips_with_its_options_and_validates_the_same_data_the_same_way():
    shapes = graph(SHAPES)
    data = graph(DATA)
    processor = StarShacl(shapes, abort_on_first=True, entailment=RDFS, follow_imports=False, imports_loader=StarLoader(timeout=4), include_targets=False,
                          implemented=None, max_triples=None, per="shape")
    again = roundtrip(processor)
    assert again is not processor
    assert again.abort_on_first is True and again.include_targets is False and again.per == "shape" and again.follow_imports is False
    assert again.max_triples is None and again.implemented is None and again.entailment.regimes == processor.entailment.regimes
    assert again.imports_loader.to_dict() == processor.imports_loader.to_dict()
    assert len(again.shacl_graph) == len(shapes)
    assert again.validate(data).conforms is processor.validate(data).conforms is False
    assert again.validate(data).to_json() == processor.validate(data).to_json()


def test_a_processor_keeps_the_unset_and_every_widget_markers():
    from starlayer.shacl.ui.widget_selection import EVERY_WIDGET

    again = roundtrip(StarShacl(graph(SHAPES)))
    assert again.implemented is EVERY_WIDGET
    assert again._options["max_triples"] is StarShacl(graph(SHAPES))._options["max_triples"]


def test_a_processor_without_shapes_round_trips():
    assert roundtrip(StarShacl()).shacl_graph is None


def test_a_processor_that_holds_a_lambda_is_unpicklable():
    p = StarShacl(graph(SHAPES), imports_loader=FakeLoader(lambda iri: None))
    with pytest.raises((pickle.PicklingError, AttributeError, TypeError)):
        pickle.dumps(p)
