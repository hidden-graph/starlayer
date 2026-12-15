"""``on_inconsistent=`` of ``infer()``, ``query()`` and ``StarQuery``: ``"raise"`` (default) or ``"report"`` for the OWL regimes."""

from __future__ import annotations

import shutil

import pytest
from starlayer.graph import StarLayerDataset, StarLayerGraph
from starlayer.graph.entailment import cache
from starlayer.graph.entailment.infer import ENTAILMENT
from starlayer.sparql.star_query import StarQuery
from tests.support.errors import raises_kind

ERR = "http://www.daml.org/2002/03/agents/agent-ont#"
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
_ERRQ = f"SELECT ?m WHERE {{ ?n a <{ERR}ErrorMessage> ; <{ERR}error> ?m }}"


def _g(data: str = _BAD) -> StarLayerGraph:
    g = StarLayerGraph()
    g.parse(data=data, format="turtle")
    return g


def _err_texts(g) -> list[str]:
    return [str(row[0].value) for row in g.query(_ERRQ)]


def _count_builds(monkeypatch) -> list:
    builds: list = []
    real = cache.build_entailed_copy

    def counting(*a, **kw):
        builds.append(1)
        return real(*a, **kw)

    monkeypatch.setattr(cache, "build_entailed_copy", counting)
    return builds


class TestValue:
    @pytest.mark.parametrize("bad", ["warn", "", None, "Raise"])
    def test_a_bad_value_is_a_value_error_for_infer_and_query(self, bad):
        with pytest.raises(ValueError, match=r"on_inconsistent must be one of \['raise', 'report'\]"):
            _g(_GOOD).infer(entailment=RL, on_inconsistent=bad)
        with pytest.raises(ValueError, match=r"on_inconsistent must be one of \['raise', 'report'\]"):
            _g(_GOOD).query(_Q, on_inconsistent=bad)

    @pytest.mark.parametrize("regime", [ENTAILMENT.RDF, ENTAILMENT.RDFS])
    @pytest.mark.parametrize("value", ["raise", "report"])
    def test_rdf_and_rdfs_accept_and_ignore_it(self, regime, value):
        g = _g()
        assert len(g.infer(entailment=regime, on_inconsistent=value)) >= len(g)
        assert list(g.query(_Q, entailment=regime, on_inconsistent=value)) is not None


class TestOwlRl:
    def test_raise_is_the_default_and_carries_the_message(self):
        with raises_kind("inconsistent") as info:
            _g().infer(entailment=RL)
        assert "OWL-RDF-Based" in str(info.value)
        assert "inconsistent" in str(info.value) and "http://e/" in str(info.value)

    def test_query_raises_by_default(self):
        with raises_kind("inconsistent"):
            list(_g().query(_Q, entailment=RL))

    def test_raise_leaves_an_in_place_graph_unchanged(self):
        g = _g()
        before = len(g)
        with raises_kind("inconsistent"):
            g.infer(entailment=RL, mode="in-place")
        assert len(g) == before

    def test_report_returns_the_err_triples(self):
        g = _g()
        assert len(_err_texts(g.infer(entailment=RL, on_inconsistent="report"))) == 1
        assert len(_err_texts(g.infer(entailment=RL, mode="delta", on_inconsistent="report"))) == 1

    def test_report_query_sees_the_error_node(self):
        assert len(list(_g().query(_ERRQ, entailment=RL, on_inconsistent="report"))) == 1

    def test_a_consistent_graph_does_not_raise(self):
        g = _g(_GOOD)
        assert len(g.infer(entailment=RL)) >= len(g)
        assert len(list(g.query(_Q, entailment=RL))) == 1

    @pytest.mark.parametrize("first, second", [("report", "raise"), ("raise", "report")])
    def test_the_kept_copy_serves_both_values(self, monkeypatch, first, second):
        g = _g()
        builds = _count_builds(monkeypatch)

        def run(value):
            if value == "raise":
                with raises_kind("inconsistent"):
                    list(g.query(_Q, entailment=RL, on_inconsistent=value))
            else:
                assert len(list(g.query(_ERRQ, entailment=RL, on_inconsistent=value))) == 1

        run(first)
        run(second)
        run(first)
        assert len(builds) == 1

    def test_recompute_always_still_checks(self):
        g = _g()
        assert len(list(g.query(_ERRQ, entailment=RL, recompute="always", on_inconsistent="report"))) == 1
        with raises_kind("inconsistent"):
            list(g.query(_Q, entailment=RL, recompute="always"))

    def test_a_dataset_raises_and_reports_too(self):
        d = StarLayerDataset()
        d.parse(data=_BAD, format="turtle")
        with raises_kind("inconsistent"):
            list(d.query(_Q, entailment=RL))
        assert len(list(d.query(_ERRQ, entailment=RL, on_inconsistent="report"))) == 1

    def test_a_write_that_repairs_the_graph_stops_the_raise(self):
        g = _g()
        with raises_kind("inconsistent"):
            list(g.query(_Q, entailment=RL))
        g.remove((None, None, None))
        g.parse(data=_GOOD, format="turtle")
        assert len(list(g.query(_Q, entailment=RL))) == 1


@hermit
class TestOwlDirectHermit:
    engine = "hermit"

    def test_raise_by_default(self):
        with raises_kind("inconsistent"):
            _g().infer(entailment=DIRECT, engine=self.engine)
        with raises_kind("inconsistent"):
            list(_g().query(_Q, entailment=DIRECT, engine=self.engine))

    def test_report_gives_the_asserted_triples_and_one_error_node(self):
        g = _g()
        full = g.infer(entailment=DIRECT, engine=self.engine, on_inconsistent="report")
        delta = g.infer(entailment=DIRECT, engine=self.engine, mode="delta", on_inconsistent="report")
        assert len(delta) == 2 and len(full) == len(g) + 2
        assert _err_texts(delta) == ["The graph is inconsistent under OWL 2 DL semantics."]

    def test_report_query_and_then_raise_on_the_same_graph(self):
        g = _g()
        assert len(list(g.query(_ERRQ, entailment=DIRECT, engine=self.engine, on_inconsistent="report"))) == 1
        with raises_kind("inconsistent"):
            list(g.query(_Q, entailment=DIRECT, engine=self.engine))
        assert len(list(g.query(_ERRQ, entailment=DIRECT, engine=self.engine, on_inconsistent="report"))) == 1

    def test_a_consistent_graph_is_unaffected(self):
        assert len(list(_g(_GOOD).query(_Q, entailment=DIRECT, engine=self.engine))) == 1


@rustdl_needed
class TestOwlDirectRustdl(TestOwlDirectHermit):
    engine = "rustdl"


class TestStarQuery:
    def test_bound_once_and_overridable(self):
        g = _g()
        q = StarQuery(_ERRQ, entailment=RL, on_inconsistent="report")
        assert q.on_inconsistent == "report"
        assert len(list(q.run(g))) == 1
        with raises_kind("inconsistent"):
            list(q.run(g, on_inconsistent="raise"))
        assert len(list(q.run(g))) == 1  # an override does not change the bound value

    def test_the_default_raises(self):
        q = StarQuery(_Q, entailment=RL)
        assert q.on_inconsistent == "raise"
        with raises_kind("inconsistent"):
            list(q.run(_g()))

    def test_a_bad_value_is_a_value_error(self):
        with pytest.raises(ValueError, match="on_inconsistent"):
            list(StarQuery(_Q, on_inconsistent="x").run(_g(_GOOD)))


class TestShaclKeepsItsOldBehaviour:
    """Validation with ``inference=`` has no ``on_inconsistent``: OWL-RL never raised (the error triples are data), OWL-Direct raised."""

    def _validate(self, data, regime):
        from starlayer.shacl import validate

        shapes = StarLayerGraph()
        shapes.parse(data="@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . "
                          "ex:S a sh:NodeShape ; sh:targetClass ex:Dog .", format="turtle")
        return validate(data, shapes, inference=regime)

    def test_owl_rl_does_not_raise_and_the_kept_copy_still_raises_for_query(self):
        g = _g()
        assert self._validate(g, RL).conforms
        with raises_kind("inconsistent"):
            list(g.query(_Q, entailment=RL))
        assert self._validate(g, RL).conforms

    @hermit
    def test_owl_direct_still_raises(self):
        with raises_kind("inconsistent"):
            self._validate(_g(), DIRECT)
