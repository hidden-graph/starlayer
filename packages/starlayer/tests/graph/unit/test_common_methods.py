"""The common methods of the parameter objects and graphs: ``StarLoader`` has ``copy()``, ``to_dict()`` and ``to_json()``; a graph or dataset
``to_dict()`` and ``to_json()`` DESCRIBE the object (never the triples); a ``StarQuery`` is equal by value and unhashable."""

from __future__ import annotations

import json

import pyoxigraph as ox
import pytest
from starlayer.graph import ENTAILMENT, StarDataset, StarGraph, StarLoader
from starlayer.sparql import StarQuery
from starlayer.starontology import local_loader


def test_a_loader_copies_with_changes_and_describes_itself():
    loader = StarLoader(allow=["https://example.org/"], timeout=5, base={"http://e/": "/data/lib"}, formats={".x": "turtle"}, max_depth=3)
    shown = loader.to_dict()
    assert shown == {"type": "StarLoader", "allow": ["https://example.org/"], "timeout": 5, "max_bytes": 50 * 1024 * 1024, "max_depth": 3,
                     "base": {"http://e/": "/data/lib"}, "formats": {".x": "turtle"}}
    assert json.loads(loader.to_json()) == shown
    copy = loader.copy(timeout=9, allow=None)
    assert (copy.timeout, copy.allow, loader.timeout, loader.allow) == (9, None, 5, ("https://example.org/",))
    assert copy.base == loader.base and copy.base is not loader.base
    with pytest.raises(TypeError, match="no setting"):
        loader.copy(speed=1)
    with pytest.raises(ValueError):
        loader.copy(timeout=-1)  # checked as the constructor checks it


def test_a_subclass_keeps_its_class_and_reports_it():
    assert local_loader.to_dict()["type"] == type(local_loader).__name__ != "StarLoader"
    assert type(local_loader.copy(timeout=7)) is type(local_loader) and local_loader.copy(timeout=7).timeout == 7


@pytest.mark.parametrize("make", [StarGraph, StarDataset])
def test_a_graph_describes_itself_and_never_its_triples(make):
    loader = StarLoader()
    g = make(entailment=ENTAILMENT.RDFS, follow_imports=False, imports_loader=loader)
    g.parse(data="<http://e/a> <http://e/p> <http://e/b> .", format="turtle")
    shown = g.to_dict()
    assert shown["type"] == make.__name__ and shown["imports_loader"] == "StarLoader" and shown["follow_imports"] is False
    assert shown["entailment"] == g.entailment.to_dict() and shown["prefixes"] == g.prefixes.to_dict()
    assert shown.get("triples", shown.get("quads")) == 1
    assert ("identifier" in shown) == (make is StarGraph) and ("default_union" in shown) == (make is StarDataset)
    assert "http://e/a" not in json.dumps(shown) and "http://e/a" not in g.to_json()
    assert json.loads(g.to_json()) is not None
    named = StarGraph(identifier=ox.NamedNode("http://e/g"))
    assert named.to_dict()["identifier"] == "http://e/g"


def test_a_query_is_equal_by_value_and_unhashable():
    text = "SELECT * WHERE { ?s ?p ?o }"
    a, b = StarQuery(text, prefixes={"ex": "http://e/"}), StarQuery(text, prefixes={"ex": "http://e/"})
    assert a == b and not (a != b) and a == a.copy()
    assert a != StarQuery(text) and a != StarQuery("ASK {}") and a != 5
    assert a != StarQuery(text, prefixes={"ex": "http://e/"}, initBindings={"s": ox.NamedNode("http://e/a")})
    assert a != StarQuery(text, prefixes={"ex": "http://e/"}, entailment=ENTAILMENT.RDFS) and a != StarQuery(text, prefixes={"ex": "http://e/"}, base="http://b/")
    with pytest.raises(TypeError, match="unhashable"):
        hash(a)
    with pytest.raises(TypeError):
        {a}


def test_a_processor_is_equal_by_its_shapes_graph_and_settings():
    from starlayer.shacl import StarShacl

    s = StarGraph()
    assert StarShacl(s) == StarShacl(s) and StarShacl.__hash__ is None
