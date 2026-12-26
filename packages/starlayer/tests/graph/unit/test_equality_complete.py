"""Equality is complete: StarLoader is equal by value and StarShacl by its shapes graph (the same object) and its settings; both are unhashable."""

from __future__ import annotations

import copy
import pickle

import pytest

from starlayer.graph import StarEntailment, StarGraph, StarLoader
from starlayer.shacl import StarShacl
from starlayer.starontology import local_loader
from tests.support.loaders import FakeLoader

SHAPES = """@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> .
ex:S a sh:NodeShape ; sh:targetClass ex:C ; sh:property [ sh:path ex:p ; sh:minCount 1 ] ."""


def shapes():
    return StarGraph().parse(data=SHAPES, format="turtle")


def test_loaders_are_equal_by_value():
    assert StarLoader() == StarLoader()
    assert StarLoader(timeout=5, allow=["http://x/"]) == StarLoader(timeout=5, allow=["http://x/"])
    for change in ({"timeout": 6}, {"max_bytes": 5}, {"max_depth": 2}, {"allow": ["http://y/"]}, {"base": {"http://x/": "/data"}}, {"formats": {"ttl": "turtle"}}):
        assert StarLoader() != StarLoader(**change)
    assert StarLoader() != 3 and StarLoader().copy() == StarLoader()


def test_loaders_of_different_classes_or_added_settings_differ():
    assert StarLoader() != local_loader
    f = lambda iri: None  # noqa: E731
    assert FakeLoader(f) == FakeLoader(f)
    assert FakeLoader(f) != FakeLoader(lambda iri: None)
    assert FakeLoader(f) != StarLoader()
    assert pickle.loads(pickle.dumps(local_loader)) == local_loader


def test_a_loader_is_unhashable():
    with pytest.raises(TypeError):
        hash(StarLoader())


def test_an_entailment_with_equal_loaders_is_equal():
    assert StarEntailment(imports_loader=StarLoader(timeout=2)) == StarEntailment(imports_loader=StarLoader(timeout=2))
    assert StarEntailment(imports_loader=StarLoader(timeout=2)) != StarEntailment(imports_loader=StarLoader(timeout=3))


def test_processors_on_the_same_shapes_graph_and_settings_are_equal():
    s = shapes()
    assert StarShacl(s) == StarShacl(s)
    assert StarShacl(s, abort_on_first=True, entailment="http://www.w3.org/ns/entailment/RDFS") == StarShacl(
        s, abort_on_first=True, entailment="http://www.w3.org/ns/entailment/RDFS")
    assert StarShacl() == StarShacl()


def test_each_setting_makes_processors_differ():
    s = shapes()
    base = StarShacl(s)
    assert base != StarShacl(s, abort_on_first=True)
    assert base != StarShacl(s, entailment="http://www.w3.org/ns/entailment/RDFS")
    assert base != StarShacl(s, imports_loader=StarLoader())
    assert base != StarShacl(s, follow_imports=False)
    assert base != StarShacl(s, implemented=None)
    assert base != StarShacl(s, scoring_graph=shapes())
    assert StarShacl(s, imports_loader=StarLoader(timeout=2)) == StarShacl(s, imports_loader=StarLoader(timeout=2))
    assert base != 3


def test_processors_on_separate_copies_of_the_shapes_graph_are_not_equal():
    s = shapes()
    assert StarShacl(s) != StarShacl(s.copy())


def test_a_copy_of_a_processor_is_equal_and_a_pickled_one_is_not():
    p = StarShacl(shapes(), abort_on_first=True)
    assert p.copy() == p and copy.copy(p) == p
    assert p.copy(abort_on_first=False) != p
    assert pickle.loads(pickle.dumps(p)) != p


def test_a_processor_is_unhashable():
    with pytest.raises(TypeError):
        hash(StarShacl(shapes()))
