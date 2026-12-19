"""``parse()`` adds every prefix a document declares to the graph's INTERNAL set by the one rule of ``graph/CLAUDE.md`` ("Prefixes (2026-12-18)"): the
same binding changes nothing, a contradicting one changes nothing (the graph's binding is kept, not replaced), a new name is added; a shared set is not
changed."""

from __future__ import annotations

import pytest
from starlayer.graph import StarDataset, StarGraph, StarPrefixSet

EX = "http://example.org/"
OTHER = "http://other.example/"
DOC = f"@prefix ex: <{EX}> . @prefix ez: <{OTHER}> . @prefix unused: <http://unused.example/> . ex:a ex:p ex:b ."


@pytest.mark.parametrize("make", [StarGraph, StarDataset])
class TestParseDeclaredPrefixes:
    def test_the_same_binding_changes_nothing(self, make):
        g = make(prefixes={"ex": EX})
        g.parse(data=DOC, format="turtle")
        assert g.prefixes["ex"] == EX

    def test_a_contradicting_binding_is_kept_not_replaced(self, make):
        g = make(prefixes={"ex": "http://mine.example/"})
        g.parse(data=DOC, format="turtle")
        assert g.prefixes["ex"] == "http://mine.example/"
        assert len(g) == 1  # the document's own line still read its own triples

    def test_a_new_name_is_added_and_every_declared_name_counts_used_or_not(self, make):
        g = make(prefixes={"keep": OTHER})
        g.parse(data=DOC, format="turtle")
        assert g.prefixes == {"keep": OTHER, "ex": EX, "ez": OTHER, "unused": "http://unused.example/"}

    def test_a_shared_set_is_not_changed(self, make):
        shared = StarPrefixSet({"ex": "http://mine.example/"})
        g = make(prefixes=shared)
        g.parse(data=DOC, format="turtle")
        assert shared == {"ex": "http://mine.example/"}

    def test_the_default_set_is_never_bound(self, make):
        from starlayer.graph import DEFAULT_PREFIX_SET

        g = make(prefixes={})
        g.parse(data=DOC, format="turtle")
        assert dict(DEFAULT_PREFIX_SET) == {}
