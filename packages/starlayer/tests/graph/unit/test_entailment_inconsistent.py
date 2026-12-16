"""An OWL regime that finds the data inconsistent raises in ``infer()`` and ``query()``; SHACL validation keeps its own behaviour."""

from __future__ import annotations

import shutil

import pytest
from starlayer.graph import StarEntailment, StarLayerDataset, StarLayerGraph
from starlayer.graph.entailment.infer import ENTAILMENT
from starlayer.sparql.star_query import StarQuery
from tests.support.errors import raises_kind

RL = ENTAILMENT["OWL-RDF-Based"]
DIRECT = ENTAILMENT["OWL-Direct"]

try:
    import owlready2  # noqa: F401
    _OWLREADY2 = True
except ImportError:
    _OWLREADY2 = False
try:
    import rustdl  # noqa: F401
    _RUSTDL = True
except ImportError:
    _RUSTDL = False

hermit = pytest.mark.skipif(not _OWLREADY2 or shutil.which("java") is None, reason="HermiT needs owlready2 and java")
rustdl_needed = pytest.mark.skipif(not _RUSTDL, reason="rustdl not importable")

_BAD = ("@prefix ex: <http://e/> . @prefix owl: <http://www.w3.org/2002/07/owl#> . "
        "ex:Dog owl:disjointWith ex:Cat . ex:fido a ex:Dog, ex:Cat .")
_GOOD = "@prefix ex: <http://e/> . ex:fido a ex:Dog ."
_Q = "SELECT ?s WHERE { ?s a <http://e/Dog> }"


def _g(data: str = _BAD) -> StarLayerGraph:
    g = StarLayerGraph()
    g.parse(data=data, format="turtle")
    return g


class TestNoPublicOption:
    def test_the_option_is_an_unknown_keyword(self):
        with pytest.raises(TypeError):
            _g(_GOOD).infer(entailment=RL, on_inconsistent="report")
        with pytest.raises(TypeError):
            _g(_GOOD).query(_Q, on_inconsistent="report")
        with pytest.raises(TypeError):
            StarQuery(_Q, on_inconsistent="report")


class TestRdfAndRdfsNeverRaise:
    @pytest.mark.parametrize("regime", [ENTAILMENT.RDF, ENTAILMENT.RDFS])
    def test_a_graph_owl_rl_rejects_is_fine(self, regime):
        g = _g()
        assert len(g.infer(entailment=regime)) >= len(g)
        assert list(g.query(_Q, entailment=regime)) is not None


class TestOwlRl:
    def test_infer_raises_with_the_message_text(self):
        with raises_kind("inconsistent") as info:
            _g().infer(entailment=RL)
        assert "OWL-RDF-Based" in str(info.value)
        assert "inconsistent" in str(info.value) and "http://e/" in str(info.value)

    def test_query_raises(self):
        with raises_kind("inconsistent"):
            list(_g().query(_Q, entailment=RL))

    def test_star_query_raises(self):
        with raises_kind("inconsistent"):
            list(StarQuery(_Q, entailment=RL).run(_g()))

    def test_in_place_infer_leaves_the_graph_unchanged(self):
        g = _g()
        before = len(g)
        with raises_kind("inconsistent"):
            g.infer(entailment=RL, mode="in-place")
        assert len(g) == before

    def test_a_consistent_graph_works(self):
        g = _g(_GOOD)
        assert len(g.infer(entailment=RL)) >= len(g)
        assert len(list(g.query(_Q, entailment=RL))) == 1

    def test_the_kept_copy_raises_again_without_a_new_build(self, monkeypatch):
        from starlayer.graph.entailment import cache

        g = _g()
        builds: list = []
        real = cache.build_entailed_copy

        def counting(*a, **kw):
            builds.append(1)
            return real(*a, **kw)

        monkeypatch.setattr(cache, "build_entailed_copy", counting)
        for _ in range(2):
            with raises_kind("inconsistent"):
                list(g.query(_Q, entailment=RL))
        assert len(builds) == 1

    def test_cache_drop_raises(self):
        with raises_kind("inconsistent"):
            list(_g().query(_Q, entailment=StarEntailment(RL, cache="drop")))

    def test_a_dataset_raises(self):
        d = StarLayerDataset()
        d.parse(data=_BAD, format="turtle")
        with raises_kind("inconsistent"):
            list(d.query(_Q, entailment=RL))

    def test_a_write_that_repairs_the_graph_clears_the_raise(self):
        g = _g()
        with raises_kind("inconsistent"):
            list(g.query(_Q, entailment=RL))
        g.remove((None, None, None))
        g.parse(data=_GOOD, format="turtle")
        assert len(list(g.query(_Q, entailment=RL))) == 1


@hermit
class TestOwlDirectHermit:
    engine = "hermit"

    def test_infer_and_query_raise(self):
        with raises_kind("inconsistent") as info:
            _g().infer(entailment=StarEntailment(DIRECT, engine=self.engine))
        assert "OWL-Direct" in str(info.value)
        with raises_kind("inconsistent"):
            list(_g().query(_Q, entailment=StarEntailment(DIRECT, engine=self.engine)))

    def test_the_kept_copy_raises_again(self):
        g = _g()
        for _ in range(2):
            with raises_kind("inconsistent"):
                list(g.query(_Q, entailment=StarEntailment(DIRECT, engine=self.engine)))

    def test_a_consistent_graph_works(self):
        assert len(list(_g(_GOOD).query(_Q, entailment=StarEntailment(DIRECT, engine=self.engine)))) == 1


@rustdl_needed
class TestOwlDirectRustdl(TestOwlDirectHermit):
    engine = "rustdl"


class TestShaclKeepsItsOldBehaviour:
    """OWL-RL alone: validation continues (the error triples are data); OWL-Direct raised and still does."""

    def _validate(self, data, regime):
        from starlayer.shacl import validate

        shapes = StarLayerGraph()
        shapes.parse(data="@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . "
                          "ex:S a sh:NodeShape ; sh:targetClass ex:Dog .", format="turtle")
        return validate(data, shapes, entailment=regime)

    def test_owl_rl_validates_and_a_later_query_still_raises_from_the_kept_copy(self):
        g = _g()
        assert self._validate(g, RL).conforms
        with raises_kind("inconsistent"):
            list(g.query(_Q, entailment=RL))
        assert self._validate(g, RL).conforms

    def test_a_query_first_does_not_stop_validation(self):
        g = _g()
        with raises_kind("inconsistent"):
            list(g.query(_Q, entailment=RL))
        assert self._validate(g, RL).conforms

    @hermit
    def test_owl_direct_raises(self):
        with raises_kind("inconsistent"):
            self._validate(_g(), DIRECT)
