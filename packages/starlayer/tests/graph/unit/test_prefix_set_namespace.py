"""``StarPrefixSet.namespace(prefix)`` and ``StarGraph.namespace(prefix)`` give the ``Namespace`` a prefix stands for."""

from __future__ import annotations

import pytest
from starlayer.graph import DEFAULT_PREFIX_SET, NamedNode, StarGraph, StarPrefixSet

_EX = "http://example.org/"


@pytest.fixture
def defaults():
    earlier = dict(DEFAULT_PREFIX_SET)
    DEFAULT_PREFIX_SET.set_prefixes({"ex": _EX})
    yield
    DEFAULT_PREFIX_SET.set_prefixes(earlier)


def test_the_default_set_gives_a_namespace(defaults):
    assert DEFAULT_PREFIX_SET.namespace("ex").alice == NamedNode(_EX + "alice")


def test_a_set_wins_over_the_defaults(defaults):
    assert StarPrefixSet({"ex": "http://other.example/"}).namespace("ex").a == NamedNode("http://other.example/a")


def test_a_set_falls_back_on_the_defaults(defaults):
    assert StarPrefixSet().namespace("ex").a == NamedNode(_EX + "a")


def test_a_graph_gives_the_same(defaults):
    assert StarGraph().namespace("ex").a == NamedNode(_EX + "a")
    assert StarGraph(prefixes={"z": "http://z/"}).namespace("z").b == NamedNode("http://z/b")


def test_an_unbound_prefix_is_a_key_error():
    with pytest.raises(KeyError):
        StarPrefixSet().namespace("nope")
