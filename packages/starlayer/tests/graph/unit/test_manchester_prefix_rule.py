"""Manchester Syntax reads and exchanges prefixes by the rule of ``graph/CLAUDE.md`` ("Prefixes (2026-12-18)"), as Turtle does: the document's
``Prefix:`` lines, then the graph's set, then ``DEFAULT_PREFIX_SET``; a successful parse adds the document's declared prefixes to an internal set."""

from __future__ import annotations

import pytest
import pyoxigraph as ox
from starlayer.errors import FormatError
from starlayer.graph import DEFAULT_PREFIX_SET, StarDataset, StarGraph, StarPrefixSet
from starlayer.graph.manchester.parser import parse_manchester

EX = "http://example.org/"
OWL_CLASS = (ox.NamedNode(EX + "Cat"), ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"), ox.NamedNode("http://www.w3.org/2002/07/owl#Class"))


@pytest.fixture
def defaults():
    saved = dict(DEFAULT_PREFIX_SET)
    try:
        yield DEFAULT_PREFIX_SET
    finally:
        DEFAULT_PREFIX_SET.set_prefixes(saved)


class TestReading:
    @pytest.mark.parametrize("make", [StarGraph, StarDataset])
    def test_the_default_prefix_comes_from_the_graph(self, make):
        g = make(prefixes={"": EX}).parse(data="Class: Cat\n", format="manchester")
        assert OWL_CLASS in set(g)

    def test_a_prefix_comes_from_the_default_set(self, defaults):
        defaults.set_prefixes({"": EX})
        g = StarGraph().parse(data="Class: Cat\n", format="manchester")
        assert OWL_CLASS in set(g)
        assert "" not in g.prefixes  # a default is looked up, never bound

    def test_the_order_is_document_then_graph_then_defaults(self, defaults):
        defaults.set_prefixes({"z": "http://default/"})
        g = StarGraph(prefixes={"z": "http://graph/"})
        g.parse(data="Class: z:A\n", format="manchester")
        assert (ox.NamedNode("http://graph/A"), OWL_CLASS[1], OWL_CLASS[2]) in set(g)
        g = StarGraph(prefixes={"z": "http://graph/"})
        g.parse(data="Prefix: z: <http://doc/>\nClass: z:A\n", format="manchester")
        assert (ox.NamedNode("http://doc/A"), OWL_CLASS[1], OWL_CLASS[2]) in set(g)
        g = StarGraph()
        g.parse(data="Class: z:A\n", format="manchester")
        assert (ox.NamedNode("http://default/A"), OWL_CLASS[1], OWL_CLASS[2]) in set(g)

    def test_the_spec_prefixes_stand_and_the_document_wins_over_them(self):
        g = StarGraph().parse(data="Class: owl:Thing2\n", format="manchester")
        assert (ox.NamedNode("http://www.w3.org/2002/07/owl#Thing2"), OWL_CLASS[1], OWL_CLASS[2]) in set(g)
        g = StarGraph().parse(data="Prefix: owl: <http://mine/>\nClass: owl:A\n", format="manchester")
        assert (ox.NamedNode("http://mine/A"), OWL_CLASS[1], OWL_CLASS[2]) in set(g)

    def test_the_clash_document_wins_for_reading_and_the_graphs_binding_is_kept(self):
        g = StarGraph(prefixes={"z": "http://graph/"})
        g.parse(data="Prefix: z: <http://doc/>\nClass: z:A\n", format="manchester")
        assert g.prefixes["z"] == "http://graph/"

    def test_an_unknown_prefix_is_a_format_error_naming_the_ways_to_declare_it(self):
        with pytest.raises(FormatError) as info:
            StarGraph().parse(data="Class: nope:A\n", format="manchester")
        assert info.value.kind == "manchester"
        text = str(info.value)
        assert "Prefix:" in text and "graph" in text and "DEFAULT_PREFIX_SET" in text

    def test_a_missing_default_prefix_is_still_an_error(self):
        with pytest.raises(FormatError, match="unknown prefix ''"):
            StarGraph().parse(data="Class: Cat\n", format="manchester")

    def test_parse_manchester_takes_prefixes(self):
        assert OWL_CLASS in set(parse_manchester("Class: Cat\n", prefixes={"": EX}))
        assert OWL_CLASS in set(parse_manchester("Class: Cat\n", prefixes=StarPrefixSet({"": EX})))
        with pytest.raises(TypeError):
            parse_manchester("Class: Cat\n", prefixes=5)


class TestExchange:
    DOC = f"Prefix: : <{EX}>\nPrefix: z: <http://z/>\nClass: Cat\n"

    @pytest.mark.parametrize("make", [StarGraph, StarDataset])
    def test_declared_prefixes_are_added_to_an_internal_set(self, make):
        g = make().parse(data=self.DOC, format="manchester")
        assert dict(g.prefixes) == {"": EX, "z": "http://z/"}

    @pytest.mark.parametrize("make", [StarGraph, StarDataset])
    def test_a_shared_set_is_not_written(self, make):
        shared = StarPrefixSet({"k": "http://k/"})
        g = make(prefixes=shared).parse(data=self.DOC, format="manchester")
        assert dict(shared) == {"k": "http://k/"}
        assert OWL_CLASS in set(g)

    def test_a_contradicting_binding_is_kept(self):
        g = StarGraph(prefixes={"z": "http://mine/"}).parse(data=self.DOC, format="manchester")
        assert g.prefixes["z"] == "http://mine/" and g.prefixes[""] == EX

    def test_nothing_is_added_when_the_parse_fails(self):
        g = StarGraph()
        with pytest.raises(FormatError):
            g.parse(data="Prefix: z: <http://z/>\nClass: nope:A\n", format="manchester")
        assert dict(g.prefixes) == {} and len(g) == 0

    def test_the_default_set_is_never_written(self, defaults):
        defaults.set_prefixes({"d": "http://d/"})
        g = StarGraph().parse(data="Class: d:A\n", format="manchester")
        assert "d" not in g.prefixes


class TestWriting:
    def test_the_writer_uses_the_graph_then_the_defaults_and_declares_only_used(self, defaults):
        defaults.set_prefixes({"d": "http://d/", "unused": "http://unused/"})
        g = StarGraph(prefixes={"ex": EX, "idle": "http://idle/"})
        g.parse(data=f"Prefix: d: <http://d/>\nClass: ex:A\n    SubClassOf: d:B\n", format="manchester")
        h = StarGraph(prefixes={"ex": EX})
        h.extend(list(g))
        out = h.serialize(format="manchester")
        assert "Prefix: ex: <http://example.org/>" in out and "Prefix: d: <http://d/>" in out
        assert "idle" not in out and "unused" not in out
        assert "ex:A" in out and "d:B" in out
        assert "d" not in h.prefixes  # written, never bound
        assert set(StarGraph().parse(data=out, format="manchester")) == set(h)

    def test_a_graph_binding_wins_over_a_default_for_one_namespace(self, defaults):
        defaults.set_prefixes({"d": "http://d/"})
        g = StarGraph(prefixes={"mine": "http://d/"})
        g.add((ox.NamedNode("http://d/A"), OWL_CLASS[1], OWL_CLASS[2]))
        out = g.serialize(format="manchester")
        assert "mine:A" in out and "Prefix: d:" not in out


class TestTree:
    def test_manchester_to_tree_reads_prefixes_and_records_the_ones_it_took(self, defaults):
        from starlayer.starontology.manchester import manchester_to_tree, tree_to_manchester

        defaults.set_prefixes({"d": "http://d/"})
        tree = manchester_to_tree("Class: Cat\n    SubClassOf: d:Animal\n", prefixes={"": EX})
        text = tree_to_manchester(tree)
        assert "Prefix: : <http://example.org/>" in text and "Prefix: d: <http://d/>" in text
        direct = StarGraph(prefixes={"": EX}).parse(data="Class: Cat\n    SubClassOf: d:Animal\n", format="manchester")
        assert set(StarGraph().parse(data=text, format="manchester")) == set(direct)  # the tree's text parses alone

    def test_manchester_to_tree_without_a_prefix_is_a_format_error(self):
        from starlayer.starontology.manchester import manchester_to_tree

        with pytest.raises(FormatError):
            manchester_to_tree("Class: Cat\n")
