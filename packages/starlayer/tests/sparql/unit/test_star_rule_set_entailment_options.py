"""``StarRuleSet`` on the common entailment path (stage 4 of the entailment and imports unification): the seven standard options bound and
overridden, the regime applied through ``closed_view`` (the kept copy shared with ``query()`` and SHACL), every import gathered and raised once,
and ``infer()`` agreeing with the rule set on what a regime entails."""

from __future__ import annotations

import json

import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import ENTAILMENT, StarEntailment, StarLayerGraph
from starlayer.graph.entailment import cache
from starlayer.graph.execution import union
from starlayer.sparql import StarRuleSet

EX = "http://example.org/"
P = f"PREFIX ex: <{EX}>\n"
RDFS_NS = "http://www.w3.org/2000/01/rdf-schema#"
RDF_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
OWL = "http://www.w3.org/2002/07/owl#"
IMPORTS = ox.NamedNode(OWL + "imports")
ONTOLOGY = ox.NamedNode(OWL + "Ontology")
OWL_RL = ENTAILMENT["OWL-RDF-Based"]
DIRECT = ENTAILMENT["OWL-Direct"]
SEEN = P + "RULE { ?x ex:seen true } WHERE { ?x a ex:Animal }"
RULE_IMPORT = EX + "rules.srl"
WITH_IMPORT = f"IMPORTS <{RULE_IMPORT}>\n" + P + "RULE { ?x ex:known ?y } WHERE { ?x ex:seen ?y }"


def n(local: str) -> ox.NamedNode:
    return ox.NamedNode(EX + local)


def _animals(imports: tuple[str, ...] = ()) -> StarLayerGraph:
    g = StarLayerGraph()
    g.add((n("Dog"), ox.NamedNode(RDFS_NS + "subClassOf"), n("Animal")))
    g.add((n("rex"), RDF_TYPE, n("Dog")))
    for name in imports:
        g.add((n("root"), RDF_TYPE, ONTOLOGY))
        g.add((n("root"), IMPORTS, n(name)))
    return g


def _entries(g: StarLayerGraph) -> int:
    kept = union.version_of(g.store).entailed
    return len(kept.entries) if kept else 0


@pytest.fixture
def builds(monkeypatch):
    made: list = []
    real = cache.build_entailed_copy

    def counting(*args, **kw):
        made.append(1)
        return real(*args, **kw)

    monkeypatch.setattr(cache, "build_entailed_copy", counting)
    return made


class TestOptionsBoundAndOverridden:
    def test_the_seven_options_are_bound_and_shown(self):
        loader = lambda iri, **_: None  # noqa: E731
        ont = _animals()
        rules = StarRuleSet(SEEN, entailment=OWL_RL, ont_graph=ont, engine="hermit", timeout=None, cache="no-refresh", imports_loader=loader, ignore_imports=True)
        shown = rules.to_dict()
        assert shown["entailment"] == OWL_RL.value and shown["ont_graph"] == {"type": "StarLayerGraph", "triples": 2}
        assert (shown["engine"], shown["timeout"], shown["cache"], shown["ignore_imports"]) == ("hermit", None, "no-refresh", True)
        assert shown["imports_loader"].endswith("<lambda>")
        assert json.loads(rules.to_json()) == shown

    def test_unset_options_are_null_and_the_defaults_match_star_query(self):
        rules = StarRuleSet(SEEN)
        assert (rules.ont_graph, rules.timeout, rules.ignore_imports) == (None, None, None)
        assert (rules.engine, rules.cache) == ("hermit", "auto")

    def test_an_ont_graph_bound_or_given_gives_the_reasoner_the_ontology(self):
        data = StarLayerGraph()
        data.add((n("rex"), RDF_TYPE, n("Dog")))
        ont = _animals()
        bound = StarRuleSet(SEEN, entailment=ENTAILMENT.RDFS, ont_graph=ont)
        assert len(bound.infer(data)) == 1  # rex is an ex:Animal only through the ontology
        assert len(bound.infer(data, ont_graph=None)) == 0  # None switches the bound ontology off for one call
        assert len(StarRuleSet(SEEN, entailment=ENTAILMENT.RDFS).infer(data, ont_graph=ont)) == 1
        assert len(bound.query("ex:rex ex:seen ?v", data)) == 1
        assert bound.materialize(data).query("ex:rex ex:seen ?v")

    def test_a_call_overrides_the_bound_cache_engine_and_timeout_for_one_call(self):
        rules = StarRuleSet(SEEN, entailment=ENTAILMENT.RDFS, cache="drop")
        g = _animals()
        rules.infer(g)
        assert _entries(g) == 0
        rules.infer(g, cache="auto")
        assert _entries(g) == 1 and rules.cache == "drop"
        with pytest.raises(ValueError, match="engine='rustdl' is only meaningful for the OWL-Direct"):
            rules.infer(g, engine="rustdl")
        with pytest.raises(ValueError, match="timeout=5 is only meaningful for the OWL-Direct"):
            rules.query("?x ex:seen ?v", g, timeout=5)
        with pytest.raises(ValueError, match="cache must be one of"):
            rules.materialize(g, cache="bogus")
        with pytest.raises(ValueError, match="cache must be one of"):
            StarRuleSet(SEEN, cache="bogus").infer(g)  # the bound value is checked at the run, with or without a regime

    def test_engine_and_timeout_are_accepted_with_owl_direct(self):
        pytest.importorskip("starlayer_reasoning")
        rules = StarRuleSet(SEEN, entailment=DIRECT, engine="hermit", timeout=60)
        assert rules.to_dict()["timeout"] == 60
        with pytest.raises(ValueError, match="Unsupported engine"):
            rules.infer(_animals(), engine="bogus")


class TestTheKeptCopy:
    def test_a_second_run_on_an_unchanged_graph_does_not_build_again(self, builds):
        pytest.importorskip("owlrl")
        rules = StarRuleSet(SEEN, entailment=OWL_RL)
        g = _animals()
        first = rules.infer(g)
        assert len(builds) == 1 and _entries(g) == 1
        second = rules.infer(g)
        rows = rules.query("ex:rex ex:seen ?v", g)
        kept = rules.materialize(g)
        assert len(builds) == 1 and _entries(g) == 1
        assert set(first.triples()) == set(second.triples()) and len(rows) == 1 and kept.query("ex:rex ex:seen ?v")
        g.add((n("tom"), RDF_TYPE, n("Dog")))  # cache="auto": a write builds again
        assert len(rules.infer(g)) == 2 and len(builds) == 2

    def test_the_rule_set_keeps_its_own_copy_apart_from_the_one_query_keeps(self, builds):
        # Until stage 4 of the star-entailment design the rule set keeps its copy in the store-level cache, and query() in its StarEntailment object,
        # so the two no longer share one; a second run of either finds its own.
        pytest.importorskip("owlrl")
        g = _animals()
        g.query(f"ASK {{ <{EX}rex> a <{EX}Animal> }}", entailment=OWL_RL)
        assert len(builds) == 1
        assert len(StarRuleSet(SEEN, entailment=OWL_RL).infer(g)) == 1
        assert len(builds) == 2
        assert len(StarRuleSet(SEEN, entailment=OWL_RL).infer(g)) == 1
        assert len(builds) == 2  # the rule set found the copy it kept

    def test_drop_keeps_no_copy_and_no_refresh_keeps_the_old_closure_after_a_write(self, builds):
        g = _animals()
        rules = StarRuleSet(SEEN, entailment=ENTAILMENT.RDFS)
        rules.infer(g, cache="drop")
        rules.infer(g, cache="drop")
        assert len(builds) == 2 and _entries(g) == 0
        assert len(rules.infer(g, cache="no-refresh")) == 1 and len(builds) == 3 and _entries(g) == 1
        g.add((n("tom"), RDF_TYPE, n("Dog")))
        assert len(rules.infer(g, cache="no-refresh")) == 1  # the kept closure: tom is not in it
        assert len(builds) == 3
        assert len(rules.infer(g)) == 2 and len(builds) == 4  # "auto" sees the write

    def test_a_materialization_refreshes_on_the_same_view_and_is_stale_after_an_ontology_write(self, builds):
        data = StarLayerGraph()
        data.add((n("rex"), RDF_TYPE, n("Dog")))
        ont = StarLayerGraph()
        rules = StarRuleSet(SEEN, entailment=ENTAILMENT.RDFS, ont_graph=ont)
        kept = rules.materialize(data)
        assert not kept.stale and not len(kept.inferred) and len(builds) == 1
        ont.add((n("Dog"), ox.NamedNode(RDFS_NS + "subClassOf"), n("Animal")))
        assert kept.stale
        kept.refresh()
        assert not kept.stale and len(kept.inferred) == 1 and len(builds) == 2
        assert len(rules.infer(data)) == 1 and len(builds) == 2  # infer() read the copy the refresh made


class TestImportsThroughTheRuleSetsLoader:
    def test_the_data_graphs_imports_are_resolved_with_the_rule_sets_loader_before_the_graphs(self):
        asked: list = []

        def rule_set_loader(iri, *, kind):
            asked.append((iri.value, kind))
            if kind == "rules":
                return SEEN
            lib = StarLayerGraph()
            lib.add((iri, RDF_TYPE, ONTOLOGY))
            return lib

        def graph_loader(iri, *, kind):
            raise AssertionError("the graph's loader must not be consulted when the rule set has one")

        g = _animals(("lib",))
        g.imports_loader = graph_loader
        rules = StarRuleSet(WITH_IMPORT, imports_loader=rule_set_loader, entailment=ENTAILMENT.RDFS)
        assert len(rules.infer(g)) == 2  # seen, known
        assert (RULE_IMPORT, "rules") in asked and (EX + "lib", "graph") in asked
        mine = []
        rules.infer(g, imports_loader=lambda iri, **_: mine.append(iri) or (SEEN if iri.value == RULE_IMPORT else _lib(iri)))
        assert n("lib") in mine  # the call's loader comes first

    def test_an_import_of_the_data_graph_is_read_with_no_regime_and_ignore_imports_skips_it(self):
        g = _animals(("lib",))
        rules = StarRuleSet(SEEN)
        with pytest.raises(ExecutionError) as caught:
            rules.infer(g)
        assert caught.value.kind == "import" and caught.value.unresolved == (n("lib"),)
        assert len(rules.infer(g, ignore_imports=True)) == 0
        assert len(StarRuleSet(SEEN, ignore_imports=True).infer(g)) == 0

    def test_one_error_lists_the_data_ontology_and_rule_text_imports_together(self):
        ont = StarLayerGraph()
        ont.add((n("ont"), RDF_TYPE, ONTOLOGY))
        ont.add((n("ont"), IMPORTS, n("ont-lib")))
        g = _animals(("lib",))
        rules = StarRuleSet(WITH_IMPORT, entailment=ENTAILMENT.RDFS, ont_graph=ont)
        seen: list = []
        with pytest.raises(ExecutionError) as caught:
            rules.infer(g, imports_loader=lambda iri, **_: seen.append(iri.value))  # resolves nothing
        error = caught.value
        assert error.kind == "import"
        assert {i.value for i in error.unresolved} == {EX + "lib", EX + "ont-lib", RULE_IMPORT}
        assert set(seen) == {EX + "lib", EX + "ont-lib", RULE_IMPORT}  # everything was asked before the error

    def test_nothing_runs_before_every_import_is_resolved(self, builds):
        g = _animals(("lib",))
        with pytest.raises(ExecutionError):
            StarRuleSet(WITH_IMPORT, entailment=ENTAILMENT.RDFS).infer(g)
        assert builds == []

    def test_a_loader_bound_on_the_graph_is_the_last_resort(self):
        def loader(iri, *, kind):
            if kind == "rules":
                return SEEN
            lib = StarLayerGraph()
            lib.add((iri, RDF_TYPE, ONTOLOGY))
            return lib

        g = _animals(("lib",))
        g.imports_loader = loader
        assert len(StarRuleSet(WITH_IMPORT, entailment=ENTAILMENT.RDFS).infer(g)) == 2


def _lib(iri):
    lib = StarLayerGraph()
    lib.add((iri, RDF_TYPE, ONTOLOGY))
    return lib


class TestAgreesWithGraphInfer:
    """A rule that tags every ``rdf:type`` of the closed graph derives exactly the tags of the types ``infer()`` of the same regime adds or
    finds: the rule set runs on the closure ``infer()`` makes."""

    TAG = P + "RULE { ?s ex:in ?o } WHERE { ?s a ?o }"

    @staticmethod
    def _tags(closed) -> set:
        return {(s, n("in"), o) for s, p, o in closed.triples() if p == RDF_TYPE}

    @pytest.mark.parametrize("regime", [ENTAILMENT.RDFS, OWL_RL])
    def test_the_rule_set_tags_what_infer_closes(self, regime):
        pytest.importorskip("owlrl")
        g = _animals()
        g.add((n("rex"), n("owns"), n("bone")))
        expected = self._tags(g.infer(regime))
        derived = set(StarRuleSet(self.TAG, entailment=regime).infer(g).triples())
        assert (n("rex"), n("in"), n("Animal")) in derived and derived == expected
        assert set(StarRuleSet(self.TAG).infer(g).triples()) == {(n("rex"), n("in"), n("Dog"))}  # no regime: the graph as it is

    def test_the_same_with_an_ont_graph(self):
        data = StarLayerGraph()
        data.add((n("rex"), RDF_TYPE, n("Dog")))
        ont = _animals()
        expected = self._tags(data.infer(StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)))
        derived = set(StarRuleSet(self.TAG, entailment=ENTAILMENT.RDFS, ont_graph=ont).infer(data).triples())
        assert (n("rex"), n("in"), n("Animal")) in derived and derived == expected


class TestInferTimeoutAndCache:
    def test_timeout_none_is_the_default_and_a_timeout_without_owl_direct_is_an_error(self):
        g = _animals()
        assert len(g.infer(StarEntailment(ENTAILMENT.RDFS, timeout=None), mode="delta")) > 0
        for bad in (5, 120.0):
            with pytest.raises(ValueError, match="timeout=.* is only meaningful for the OWL-Direct entailment regime"):
                g.infer(StarEntailment(ENTAILMENT.RDFS, timeout=bad))

    def test_a_bad_timeout_for_owl_direct_is_passed_to_the_reasoner(self):
        pytest.importorskip("starlayer_reasoning")
        with pytest.raises((ValueError, TypeError, ExecutionError)):
            _animals().infer(StarEntailment(DIRECT, timeout="soon"))

    def test_cache_is_accepted_and_changes_nothing_for_infer(self, builds):
        g = _animals()
        for mode in ("auto", "no-refresh", "drop"):
            assert set(g.infer(StarEntailment(ENTAILMENT.RDFS, cache=mode)).triples()) == set(g.infer(ENTAILMENT.RDFS).triples())
        assert builds == [] and _entries(g) == 0  # infer() keeps no closed copy and does not make one
        with pytest.raises(ValueError, match="cache must be one of"):
            g.infer(StarEntailment(ENTAILMENT.RDFS, cache="sometimes"))

    def test_a_set_of_regimes_is_accepted_but_not_owl_direct_with_another(self):
        g = _animals()
        assert len(g.infer([ENTAILMENT.RDF, ENTAILMENT.RDFS], mode="delta")) > 0
        with pytest.raises(ValueError, match="OWL-Direct cannot be combined"):
            g.infer([DIRECT, ENTAILMENT.RDFS])
