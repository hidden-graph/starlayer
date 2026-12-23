"""``StarRuleSet`` on the common entailment path (stage 3 of the star-entailment design): ``entailment=`` is the one ``StarEntailment`` (or the
shorthand for one) that holds the regimes and every other setting, bound and replaced as a whole per call, the regime applied through
``StarEntailment.view`` (the kept copy shared with ``query()`` and SHACL), every import gathered and raised once (each by its owner, with its own loader), and ``infer()`` agreeing with the rule set on what a regime entails."""

from __future__ import annotations

from tests.support.loaders import as_test_loader
import json

import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import ENTAILMENT, StarEntailment, StarGraph
from starlayer.graph.entailment import cache, star_entailment
from starlayer.graph.execution import union
from starlayer.sparql import StarRuleSet
from tests.support.entailment import entail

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


def _animals(imports: tuple[str, ...] = (), follow: bool = False) -> StarGraph:
    g = StarGraph(follow_imports=follow)
    g.add((n("Dog"), ox.NamedNode(RDFS_NS + "subClassOf"), n("Animal")))
    g.add((n("rex"), RDF_TYPE, n("Dog")))
    for name in imports:
        g.add((n("root"), RDF_TYPE, ONTOLOGY))
        g.add((n("root"), IMPORTS, n(name)))
    return g


def _entries(g: StarGraph, settings) -> int:
    """How many copies of ``g``'s store the object ``settings`` keeps (the shorthand: the shared default object of that regime)."""
    kept = star_entailment.resolve(settings)._kept.get(union.version_of(g.store))
    return len(kept) if kept else 0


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
    def test_the_entailment_object_is_bound_and_shown_nested(self):
        loader = lambda iri, **_: None  # noqa: E731
        ont = _animals()
        settings = StarEntailment(OWL_RL, ont_graph=ont, engine="hermit", timeout=None, cache="no-refresh", imports_loader=as_test_loader(loader), follow_imports=False)
        rules = StarRuleSet(SEEN, entailment=settings)
        shown = rules.to_dict()
        assert rules.entailment is settings
        assert shown["entailment"] == {
            "regimes": [OWL_RL.value], "ont_graph": {"type": "StarGraph", "triples": 2}, "engine": "hermit", "timeout": None,
            "cache": "no-refresh", "imports_loader": as_test_loader(shown["entailment"]["imports_loader"]),
            "follow_imports": False,
        }
        assert shown["entailment"]["imports_loader"] == "FakeLoader"
        assert not {"ont_graph", "engine", "timeout", "cache"} & set(shown)  # no flat keys any more (``imports_loader`` and ``follow_imports`` are the rule set's own)
        assert shown["follow_imports"] is True and shown["imports_loader"] is None
        assert json.loads(rules.to_json()) == shown

    def test_a_bare_regime_shows_the_same_nested_shape_and_is_the_shared_default(self):
        rules = StarRuleSet(SEEN, entailment=ENTAILMENT.RDFS)
        assert rules.to_dict()["entailment"] == StarEntailment(ENTAILMENT.RDFS).to_dict()
        assert rules.entailment is star_entailment.resolve(ENTAILMENT.RDFS)
        assert set(rules.to_dict()["entailment"]) == set(StarEntailment().to_dict())

    def test_unset_options_are_the_default_object_with_no_regime(self):
        rules = StarRuleSet(SEEN)
        assert rules.entailment is star_entailment.resolve(None)
        settings = rules.entailment
        assert (settings.regimes, settings.ont_graph, settings.timeout, settings.follow_imports) == (frozenset(), None, None, True)
        assert (settings.engine, settings.cache, settings.imports_loader) == ("hermit", "auto", None)
        assert rules.to_dict()["entailment"] == StarEntailment().to_dict()
        assert not any(hasattr(rules, name) for name in ("ont_graph", "engine", "timeout", "cache"))
        assert (rules.imports_loader, rules.follow_imports) == (None, True)  # the rule set's own, for its IMPORTS

    def test_the_entailment_attribute_can_be_assigned_a_shorthand_or_an_object(self):
        rules = StarRuleSet(SEEN)
        rules.entailment = ENTAILMENT.RDFS
        assert rules.entailment is star_entailment.resolve(ENTAILMENT.RDFS)
        mine = StarEntailment(ENTAILMENT.RDFS, cache="drop")
        rules.entailment = mine
        assert rules.entailment is mine

    def test_an_ont_graph_of_the_object_gives_the_reasoner_the_ontology(self):
        data = StarGraph()
        data.add((n("rex"), RDF_TYPE, n("Dog")))
        ont = _animals()
        bound = StarRuleSet(SEEN, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont))
        assert len(bound.apply_rules(data)) == 1  # rex is an ex:Animal only through the ontology
        assert len(bound.copy(entailment=StarEntailment(ENTAILMENT.RDFS)).apply_rules(data)) == 0  # another object replaces the bound one as a whole: no ontology
        assert len(StarRuleSet(SEEN, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)).apply_rules(data)) == 1
        assert len(bound.query("ex:rex ex:seen ?v", data)) == 1
        assert bound.materialize(data).query("ex:rex ex:seen ?v")

    def test_an_assigned_object_replaces_the_bound_one_as_a_whole_and_a_call_cannot(self):
        mine = StarEntailment(ENTAILMENT.RDFS, cache="drop")
        rules = StarRuleSet(SEEN, entailment=mine)
        g = _animals()
        rules.apply_rules(g)
        assert _entries(g, mine) == 0
        other = StarEntailment(ENTAILMENT.RDFS, cache="auto")
        with pytest.raises(TypeError, match="entailment"):
            rules.apply_rules(g, entailment=other)
        assert _entries(g, other) == 0
        assert rules.copy(entailment=other).apply_rules(g) is not None
        assert _entries(g, other) == 1 and _entries(g, mine) == 0 and rules.entailment is mine
        rules.entailment = None
        assert len(rules.apply_rules(g)) == 0  # None: no regime, and none of the bound object's settings

    def test_a_bad_setting_is_refused_when_the_object_is_made(self):
        with pytest.raises(ValueError, match="Unsupported engine 'bogus'"):
            StarEntailment(ENTAILMENT.RDFS, engine="bogus")
        StarEntailment(ENTAILMENT.RDFS, engine="rustdl", timeout=5)  # ignored without OWL-Direct, not an error
        with pytest.raises(ValueError, match="cache must be one of"):
            StarEntailment(cache="bogus")
        for name in ("ont_graph", "engine", "timeout", "cache"):
            with pytest.raises(TypeError, match=name):
                StarRuleSet(SEEN, **{name: None})
        with pytest.raises(TypeError, match="imports_loader"):
            StarRuleSet(SEEN, imports_loader=as_test_loader("a path"))
        with pytest.raises(TypeError, match="follow_imports"):
            StarRuleSet(SEEN, follow_imports="yes")
        with pytest.raises(TypeError, match="follow_imports"):
            StarRuleSet(SEEN, follow_imports=None)
        rules = StarRuleSet(SEEN)
        with pytest.raises(TypeError, match="follow_imports"):
            rules.follow_imports = 1
        with pytest.raises(TypeError, match="follow_imports"):
            rules.follow_imports = "no"
            rules.apply_rules(_animals())

    def test_engine_and_timeout_are_accepted_with_owl_direct(self):
        pytest.importorskip("starlayer_reasoning")
        rules = StarRuleSet(SEEN, entailment=StarEntailment(DIRECT, engine="hermit", timeout=60))
        assert rules.to_dict()["entailment"]["timeout"] == 60
        with pytest.raises(ValueError, match="Unsupported engine"):
            StarEntailment(DIRECT, engine="bogus")


class TestTheKeptCopy:
    def test_a_second_run_on_an_unchanged_graph_does_not_build_again(self, builds):
        pytest.importorskip("owlrl")
        rules = StarRuleSet(SEEN, entailment=OWL_RL)
        g = _animals()
        first = rules.apply_rules(g)
        assert len(builds) == 1 and _entries(g, OWL_RL) == 1
        second = rules.apply_rules(g)
        rows = rules.query("ex:rex ex:seen ?v", g)
        kept = rules.materialize(g)
        assert len(builds) == 1 and _entries(g, OWL_RL) == 1
        assert set(first.triples()) == set(second.triples()) and len(rows) == 1 and kept.query("ex:rex ex:seen ?v")
        g.add((n("tom"), RDF_TYPE, n("Dog")))  # cache="auto": a write builds again
        assert len(rules.apply_rules(g)) == 2 and len(builds) == 2

    def test_the_copy_is_the_one_query_makes(self, builds):
        # the shorthand is the shared default object of the regime, so query() and every rule set that names it keep one copy
        pytest.importorskip("owlrl")
        g = _animals()
        entail(g, OWL_RL).query(f"ASK {{ <{EX}rex> a <{EX}Animal> }}")
        assert len(builds) == 1
        assert len(StarRuleSet(SEEN, entailment=OWL_RL).apply_rules(g)) == 1
        assert len(builds) == 1  # the rule set found the copy query() made
        assert len(StarRuleSet(SEEN, entailment=[OWL_RL]).apply_rules(g)) == 1
        assert len(builds) == 1

    def test_two_rule_sets_given_one_object_share_its_copy_and_another_object_keeps_its_own(self, builds):
        shared = StarEntailment(ENTAILMENT.RDFS)
        g = _animals()
        assert len(StarRuleSet(SEEN, entailment=shared).apply_rules(g)) == 1
        assert len(StarRuleSet(SEEN + " ", entailment=shared).apply_rules(g)) == 1
        assert len(builds) == 1 and _entries(g, shared) == 1
        assert len(StarRuleSet(SEEN, entailment=StarEntailment(ENTAILMENT.RDFS)).apply_rules(g)) == 1
        assert len(builds) == 2  # an equal but distinct object keeps its own copy

    def test_drop_keeps_no_copy_and_no_refresh_keeps_the_old_closure_after_a_write(self, builds):
        g = _animals()
        rules = StarRuleSet(SEEN, entailment=ENTAILMENT.RDFS)
        dropping, keeping = StarEntailment(ENTAILMENT.RDFS, cache="drop"), StarEntailment(ENTAILMENT.RDFS, cache="no-refresh")
        rules.entailment = dropping
        rules.apply_rules(g)
        rules.apply_rules(g)
        assert len(builds) == 2 and _entries(g, dropping) == 0
        rules.entailment = keeping
        assert len(rules.apply_rules(g)) == 1 and len(builds) == 3 and _entries(g, keeping) == 1
        g.add((n("tom"), RDF_TYPE, n("Dog")))
        assert len(rules.apply_rules(g)) == 1  # the kept closure: tom is not in it
        assert len(builds) == 3
        rules.entailment = ENTAILMENT.RDFS
        assert len(rules.apply_rules(g)) == 2 and len(builds) == 4  # "auto" sees the write

    def test_a_materialization_refreshes_on_the_same_view_and_is_stale_after_an_ontology_write(self, builds):
        data = StarGraph()
        data.add((n("rex"), RDF_TYPE, n("Dog")))
        ont = StarGraph()
        rules = StarRuleSet(SEEN, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont))
        kept = rules.materialize(data)
        assert not kept.stale and not len(kept.inferred) and len(builds) == 1
        ont.add((n("Dog"), ox.NamedNode(RDFS_NS + "subClassOf"), n("Animal")))
        assert kept.stale
        kept.refresh()
        assert not kept.stale and len(kept.inferred) == 1 and len(builds) == 2
        assert len(rules.apply_rules(data)) == 1 and len(builds) == 2  # apply_rules() read the copy the refresh made


class TestImportsThroughTheRuleSetsLoader:
    def test_the_rule_texts_imports_use_the_rule_sets_loader_and_the_data_graphs_its_own(self):
        asked: list = []

        def rule_set_loader(iri, *, kind):
            asked.append((iri.value, kind))
            if kind == "rules":
                return SEEN
            return _lib(iri)

        graph_asked: list = []

        def graph_loader(iri, *, kind):
            graph_asked.append(iri.value)
            return _lib(iri)

        g = _animals(("lib",), follow=True)
        g.imports_loader = as_test_loader(graph_loader)
        rules = StarRuleSet(WITH_IMPORT, entailment=ENTAILMENT.RDFS, imports_loader=as_test_loader(rule_set_loader))
        assert len(rules.apply_rules(g)) == 2  # seen, known
        assert (RULE_IMPORT, "rules") in asked and (EX + "lib", "graph") not in asked  # #226: the data graph's import is the graph's own
        assert graph_asked == [EX + "lib"]
        mine = []
        rules.imports_loader = as_test_loader(lambda iri, **_: mine.append(iri) or (SEEN if iri.value == RULE_IMPORT else _lib(iri)))
        rules.apply_rules(g)
        assert all(m.value != EX + "lib" for m in mine)  # the call's loader never serves the data graph's import

    def test_an_import_of_the_data_graph_is_resolved_only_when_the_graph_follows_its_imports(self):
        rules = StarRuleSet(SEEN)
        assert len(rules.apply_rules(_animals(("lib",)))) == 0  # follow_imports false: nothing is read, no loader is needed
        g = _animals(("lib",), follow=True)
        with pytest.raises(ExecutionError) as caught:
            rules.apply_rules(g)
        assert caught.value.kind == "import" and caught.value.unresolved == (n("lib"),)
        with pytest.raises(ExecutionError):  # neither the object's follow_imports=False nor the rule set's skips the data graph's imports
            rules.follow_imports = False
            rules.entailment = StarEntailment(follow_imports=False)
            rules.apply_rules(g)
        g.follow_imports = False
        assert len(rules.apply_rules(g)) == 0

    def test_one_error_lists_the_data_ontology_and_rule_text_imports_together(self):
        ont = StarGraph()
        ont.add((n("ont"), RDF_TYPE, ONTOLOGY))
        ont.add((n("ont"), IMPORTS, n("ont-lib")))
        g = _animals(("lib",), follow=True)
        g.imports_loader = as_test_loader(lambda iri, **_: None)  # the data graph's own loader resolves nothing
        rules = StarRuleSet(WITH_IMPORT, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont))
        ontology_asked: list = []
        rules_asked: list = []
        with pytest.raises(ExecutionError) as caught:
            rules.imports_loader = as_test_loader(lambda iri, **_: rules_asked.append(iri.value))
            rules.entailment = StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, imports_loader=as_test_loader(lambda iri, **_: ontology_asked.append(iri.value)))
            rules.apply_rules(
                g,  # nor does this
            )
        error = caught.value
        assert error.kind == "import"
        assert {i.value for i in error.unresolved} == {EX + "lib", EX + "ont-lib", RULE_IMPORT}
        assert ontology_asked == [EX + "ont-lib"] and rules_asked == [RULE_IMPORT]  # each loader serves its own owner only, all asked before the error

    def test_nothing_runs_before_every_import_is_resolved(self, builds):
        g = _animals(("lib",), follow=True)
        with pytest.raises(ExecutionError):
            StarRuleSet(WITH_IMPORT, entailment=ENTAILMENT.RDFS).apply_rules(g)
        assert builds == []

    def test_a_loader_bound_on_the_graph_serves_the_graphs_imports_only_never_the_rule_text(self):
        asked: list = []

        def loader(iri, *, kind):
            asked.append(kind)
            if kind == "rules":
                return SEEN
            lib = StarGraph()
            lib.add((iri, RDF_TYPE, ONTOLOGY))
            return lib

        g = _animals(("lib",), follow=True)
        g.imports_loader = as_test_loader(loader)
        with pytest.raises(ExecutionError) as caught:
            StarRuleSet(WITH_IMPORT, entailment=ENTAILMENT.RDFS).apply_rules(g)
        assert caught.value.unresolved == (ox.NamedNode(RULE_IMPORT),) and "rules" not in asked  # no fallback to the graph's loader)
        assert len(StarRuleSet(WITH_IMPORT, entailment=ENTAILMENT.RDFS, imports_loader=as_test_loader(loader)).apply_rules(g)) == 2


def _lib(iri):
    lib = StarGraph()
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
        expected = self._tags(entail(g, regime).infer())
        derived = set(StarRuleSet(self.TAG, entailment=regime).apply_rules(g).triples())
        assert (n("rex"), n("in"), n("Animal")) in derived and derived == expected
        assert set(StarRuleSet(self.TAG).apply_rules(g).triples()) == {(n("rex"), n("in"), n("Dog"))}  # no regime: the graph as it is

    def test_the_same_with_an_ont_graph(self):
        data = StarGraph()
        data.add((n("rex"), RDF_TYPE, n("Dog")))
        ont = _animals()
        expected = self._tags(entail(data, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)).infer())
        derived = set(StarRuleSet(self.TAG, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)).apply_rules(data).triples())
        assert (n("rex"), n("in"), n("Animal")) in derived and derived == expected


class TestInferTimeoutAndCache:
    def test_timeout_none_is_the_default_and_a_timeout_without_owl_direct_is_ignored(self):
        g = _animals()
        expected = entail(g, StarEntailment(ENTAILMENT.RDFS, timeout=None)).infer(mode="delta")
        assert len(expected) > 0
        for ignored in (5, 120.0):
            assert set(entail(g, StarEntailment(ENTAILMENT.RDFS, timeout=ignored)).infer(mode="delta")) == set(expected)

    def test_a_bad_timeout_for_owl_direct_is_passed_to_the_reasoner(self):
        pytest.importorskip("starlayer_reasoning")
        with pytest.raises((ValueError, TypeError, ExecutionError)):
            entail(_animals(), StarEntailment(DIRECT, timeout="soon")).infer()

    def test_cache_is_accepted_and_changes_nothing_for_infer(self, builds):
        g = _animals()
        for mode in ("auto", "no-refresh", "drop"):
            assert set(entail(g, StarEntailment(ENTAILMENT.RDFS, cache=mode)).infer().triples()) == set(entail(g, ENTAILMENT.RDFS).infer().triples())
        assert builds == [] and _entries(g, ENTAILMENT.RDFS) == 0  # infer() keeps no closed copy and does not make one
        with pytest.raises(ValueError, match="cache must be one of"):
            entail(g, StarEntailment(ENTAILMENT.RDFS, cache="sometimes")).infer()

    def test_a_set_of_regimes_is_accepted_but_not_owl_direct_with_another(self):
        g = _animals()
        assert len(entail(g, [ENTAILMENT.RDF, ENTAILMENT.RDFS]).infer(mode="delta")) > 0
        with pytest.raises(ValueError, match="OWL-Direct cannot be combined"):
            entail(g, [DIRECT, ENTAILMENT.RDFS]).infer()


class TestRulesReadTheOntologyGraph:
    """Issue #223: a rule set run with an ``ont_graph`` reads the data, the ontology and what the regime entails; ``inferred`` holds only what the rules derive."""

    DESCRIBE = P + "RULE { ?x ex:described ?d } WHERE { ?x a ?c . ?c ex:hasDescription ?d }"

    @staticmethod
    def _settings(**kw):
        onto = StarGraph()
        onto.add((n("Employee"), n("hasDescription"), ox.Literal("A person employed by the company")))
        onto.add((n("Dog"), ox.NamedNode(RDFS_NS + "subClassOf"), n("Employee")))
        return StarEntailment(ENTAILMENT.RDFS, ont_graph=onto, **kw), onto

    @staticmethod
    def _data():
        g = StarGraph()
        g.add((n("rex"), RDF_TYPE, n("Dog")))
        return g

    def test_a_rule_body_matches_a_triple_of_the_ontology_graph(self):
        settings, _ = self._settings()
        derived = StarRuleSet(self.DESCRIBE, entailment=settings).apply_rules(self._data())
        assert set(derived.triples()) == {(n("rex"), n("described"), ox.Literal("A person employed by the company"))}

    def test_without_an_ontology_graph_the_rule_does_not_match(self):
        assert len(StarRuleSet(self.DESCRIBE, entailment=ENTAILMENT.RDFS).apply_rules(self._data())) == 0

    def test_query_materialize_and_plan_read_the_ontology_graph(self):
        settings, _ = self._settings()
        rules = StarRuleSet(self.DESCRIBE, entailment=settings)
        data = self._data()
        assert len(rules.query("ex:rex ex:described ?d", data)) == 1
        assert len(rules.materialize(data).query("ex:Dog <" + RDFS_NS + "subClassOf> ex:Employee")) == 1
        assert rules.plan(data) is not None

    def test_a_materialization_sees_the_ontology_while_inferred_holds_only_what_the_rules_derived(self):
        settings, onto = self._settings()
        m = StarRuleSet(self.DESCRIBE, entailment=settings).materialize(self._data())
        assert len(m.query("ex:Employee ex:hasDescription ?d")) == 1  # the goal reads the ontology
        inferred = set(m.inferred.triples())
        assert inferred == {(n("rex"), n("described"), ox.Literal("A person employed by the company"))}  # neither ontology nor entailed triples
        assert not set(onto.triples()) & inferred

    def test_a_change_to_the_ontology_graph_reaches_the_next_run(self):
        settings, onto = self._settings()
        rules = StarRuleSet(self.DESCRIBE, entailment=settings)
        data = self._data()
        assert len(rules.apply_rules(data)) == 1
        onto.add((n("Employee"), n("hasDescription"), ox.Literal("second")))
        assert len(rules.apply_rules(data)) == 2
