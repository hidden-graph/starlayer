"""``StarEntailment`` (stage 1 of the star-entailment design): the settings object that owns the entailed copies, beside the old store cache."""

from __future__ import annotations

from tests.support.loaders import as_test_loader
import copy as copy_module
import gc
import json
import shutil

import pyoxigraph as ox
import pytest
from starlayer.graph import ENTAILMENT, StarDataset, StarEntailment, StarGraph
from starlayer.graph.entailment import cache, star_entailment
from starlayer.graph.entailment.star_entailment import resolve
from tests.support.errors import raises_kind

EX = "http://example.org/"
RDFS = ENTAILMENT.RDFS
RDF = ENTAILMENT.RDF
RL = ENTAILMENT["OWL-RDF-Based"]
DIRECT = ENTAILMENT["OWL-Direct"]
TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
SUB = ox.NamedNode("http://www.w3.org/2000/01/rdf-schema#subClassOf")
OWL = "http://www.w3.org/2002/07/owl#"
IMPORTS = ox.NamedNode(OWL + "imports")
ONTOLOGY = ox.NamedNode(OWL + "Ontology")

try:
    import owlready2  # noqa: F401
    _OWLREADY2 = True
except ImportError:
    _OWLREADY2 = False
hermit = pytest.mark.skipif(not _OWLREADY2 or shutil.which("java") is None, reason="HermiT needs owlready2 and java")


def n(local: str) -> ox.NamedNode:
    return ox.NamedNode(EX + local)


def graph() -> StarGraph:
    g = StarGraph()
    g.add((n("Dog"), SUB, n("Animal")))
    g.add((n("rex"), TYPE, n("Dog")))
    return g


def has_animal(view) -> bool:
    return (n("rex"), TYPE, n("Animal")) in set(view.triples())


@pytest.fixture
def builds(monkeypatch) -> list:
    out: list = []
    real = cache.build_entailed_copy

    def counting(*a, **kw):
        out.append(1)
        return real(*a, **kw)

    monkeypatch.setattr(cache, "build_entailed_copy", counting)
    return out


# ---- construction and bad settings ------------------------------------------------------------------------------------------

class TestConstruction:
    def test_defaults(self):
        e = StarEntailment(RDFS)
        assert e.regimes == frozenset({RDFS.value})
        assert (e.ont_graph, e.engine, e.timeout, e.cache, e.imports_loader, e.follow_imports) == (None, "hermit", None, "auto", None, True)

    def test_there_are_seven_settings(self):
        import copy
        import pickle

        from starlayer.graph.entailment.star_entailment import SETTINGS

        assert SETTINGS == ("regimes", "ont_graph", "engine", "timeout", "cache", "imports_loader", "follow_imports")
        e = StarEntailment(RDFS, follow_imports=False)
        assert list(e.to_dict()) == list(SETTINGS)  # to_dict and to_json: the seven, in order
        assert list(json.loads(e.to_json())) == list(SETTINGS)
        assert e == StarEntailment(RDFS, follow_imports=False) and e != StarEntailment(RDFS)
        assert e.copy() == e and copy.copy(e) == e and copy.deepcopy(e) == e and e.copy(follow_imports=True) == StarEntailment(RDFS)
        assert pickle.loads(pickle.dumps(e)) == e
        with pytest.raises(AttributeError, match="no setting"):
            e.imports_follow = True

    def test_no_regime_is_an_object_that_changes_nothing(self):
        e = StarEntailment()
        assert e.regimes == frozenset()
        g = graph()
        assert e.view(g) is g

    def test_a_regime_may_be_text_an_iri_or_an_iterable(self):
        assert StarEntailment(RDFS.value).regimes == StarEntailment(RDFS).regimes == StarEntailment([RDFS]).regimes
        assert StarEntailment([RDFS, RL]).regimes == frozenset({RDFS.value, RL.value})

    def test_the_first_setting_is_called_regimes_and_may_be_given_by_keyword(self):
        g = graph()
        by_keyword = StarEntailment(regimes=RDFS, ont_graph=g)
        assert by_keyword == StarEntailment(RDFS, ont_graph=g)
        assert by_keyword.regimes == frozenset({RDFS.value})
        d = by_keyword.to_dict()
        assert d["regimes"] == [RDFS.value] and "entailment" not in d
        assert by_keyword.copy(regimes=RL).regimes == frozenset({RL.value})
        by_keyword.regimes = [RDFS, RL]
        assert by_keyword.regimes == frozenset({RDFS.value, RL.value})
        with pytest.raises(TypeError):
            StarEntailment(entailment=RDFS)

    def test_bad_regime_raises_what_the_shorthand_raises(self):
        with pytest.raises(TypeError, match="named by text or an IRI"):
            StarEntailment(5)
        with raises_kind("unsupported", "did you mean") as info:
            StarEntailment("http://www.w3.org/ns/entailment/rdfs")
        with raises_kind("unsupported") as expected:
            star_entailment.resolve("http://www.w3.org/ns/entailment/rdfs")
        assert str(info.value) == str(expected.value)
        with raises_kind("unsupported", "not implemented"):
            StarEntailment(ENTAILMENT.D)

    def test_bad_cache_and_engine_have_the_documented_text(self):
        with pytest.raises(ValueError) as info:
            StarEntailment(RDFS, cache="sometimes")
        assert str(info.value) == star_entailment._cache_message("sometimes")
        with pytest.raises(ValueError, match="Unsupported engine 'x'"):
            StarEntailment(DIRECT, engine="x")

    def test_engine_and_timeout_are_ignored_without_owl_direct(self):
        e = StarEntailment(RDFS, engine="rustdl", timeout=5)
        assert (e.engine, e.timeout) == ("rustdl", 5)
        assert StarEntailment(RDFS, timeout=5) == StarEntailment(RDFS, timeout=5)
        with pytest.raises(ValueError, match="Unsupported engine 'x'"):
            StarEntailment(RDFS, engine="x")
        StarEntailment(DIRECT, engine="rustdl", timeout=5)

    def test_other_types_are_checked(self):
        with pytest.raises(TypeError, match="timeout"):
            StarEntailment(DIRECT, timeout="soon")
        with pytest.raises(TypeError, match="imports_loader"):
            StarEntailment(RDFS, imports_loader=as_test_loader("a path"))
        with pytest.raises(TypeError, match="follow_imports"):
            StarEntailment(RDFS, follow_imports="yes")

    def test_unknown_keyword_is_refused(self):
        with pytest.raises(TypeError):
            StarEntailment(RDFS, recompute=True)


# ---- assignment ----------------------------------------------------------------------------------------------------------------

class TestAssignment:
    def test_each_setting_is_checked_on_assignment(self):
        e = StarEntailment(RDFS)
        with pytest.raises(ValueError):
            e.cache = "never"
        with pytest.raises(ValueError, match="Unsupported engine"):
            e.engine = "pellet"
        with pytest.raises(TypeError):
            e.follow_imports = 1
        with raises_kind("unsupported"):
            e.regimes = "http://example.org/not-a-regime"
        with pytest.raises(AttributeError, match="no setting"):
            e.flavour = 1
        assert e.cache == "auto" and e.regimes == frozenset({RDFS.value})

    def test_regimes_accepts_one_an_iterable_or_none(self):
        e = StarEntailment(RDFS)
        e.regimes = RL
        assert e.regimes == frozenset({RL.value})
        e.regimes = [RDFS, RL]
        assert e.regimes == frozenset({RDFS.value, RL.value})
        e.regimes = None
        assert e.regimes == frozenset()

    def test_an_engine_for_a_set_without_owl_direct_is_ignored_in_any_order_of_assignment(self):
        g = graph()
        e = StarEntailment(RDFS)
        e.engine = "rustdl"
        assert e.view(g) is not g  # the RDFS closure is made; the engine plays no part
        e.regimes = DIRECT
        e.engine = "hermit"
        with pytest.raises(ValueError, match="Unsupported engine"):
            e.engine = "x"

    def test_switching_regimes_keeps_engine_and_timeout(self):
        my = StarEntailment(DIRECT, engine="rustdl", timeout=30)
        my.regimes = RDFS
        assert (my.engine, my.timeout) == ("rustdl", 30) and my.regimes == frozenset({RDFS.value})
        my.regimes = DIRECT
        assert (my.engine, my.timeout) == ("rustdl", 30) and my.regimes == frozenset({DIRECT.value})
        assert my.view(graph()) is not None

    @pytest.mark.parametrize("name,value", [("ont_graph", [(n("a"), TYPE, n("b"))]), ("cache", "no-refresh"), ("follow_imports", False), ("imports_loader", as_test_loader(lambda iri: None))])
    def test_changing_a_setting_clears_the_copies(self, builds, name, value):
        e, g = StarEntailment(RDFS), graph()
        e.view(g)
        e.view(g)
        assert len(builds) == 1
        setattr(e, name, value)
        e.view(g)
        assert len(builds) == 2

    def test_changing_regimes_or_engine_clears_the_copies(self, builds):
        e, g = StarEntailment(RDFS), graph()
        e.view(g)
        e.regimes = [RDFS, RDF]
        e.view(g)
        assert len(builds) == 2

    def test_the_timeout_does_not_clear(self):
        e, g = StarEntailment(RDFS), graph()
        e.view(g)
        e.timeout = 30
        assert e.timeout == 30 and len(e._kept) == 1


# ---- shorthand and interning ----------------------------------------------------------------------------------------------

class TestResolve:
    def test_an_object_is_returned_as_it_is(self):
        e = StarEntailment(RDFS)
        assert resolve(e) is e

    def test_the_same_regime_set_is_one_object(self):
        assert resolve(RDFS) is resolve(RDFS.value) is resolve([RDFS]) is resolve({RDFS})
        assert resolve([RDFS, RL]) is resolve([RL, RDFS])

    def test_different_sets_differ(self):
        assert resolve(RDFS) is not resolve(RL)
        assert resolve(RDFS) is not resolve([RDFS, RL])

    def test_none_is_the_object_with_no_regime(self):
        assert resolve(None).regimes == frozenset()
        assert resolve(None) is resolve(None)

    def test_an_interned_default_is_read_only(self):
        d = resolve(RDFS)
        with pytest.raises(TypeError, match="shared default for RDFS; make StarEntailment"):
            d.cache = "drop"
        with pytest.raises(TypeError, match="shared default"):
            d.regimes = RL
        assert d.cache == "auto"

    def test_a_default_equals_a_user_made_object_but_is_not_it(self):
        assert resolve(RDFS) == StarEntailment(RDFS)
        assert resolve(RDFS) is not StarEntailment(RDFS)

    def test_bad_values_raise_what_normalise_raises(self):
        with pytest.raises(TypeError, match="named by text or an IRI"):
            resolve(3)
        with pytest.raises(TypeError, match="named by text or an IRI"):
            resolve([RDFS, 3])
        with raises_kind("unsupported"):
            resolve("http://example.org/nope")

    def test_two_users_of_one_graph_share_one_copy(self, builds):
        g = graph()
        a = resolve(RDFS).view(g)
        b = resolve([RDFS]).view(g)
        assert a is b and len(builds) == 1

    def test_clear_in_a_graph_drops_interned_copies(self, builds):
        g = graph()
        resolve(RDFS).view(g)
        g.clear_entailment_cache()
        resolve(RDFS).view(g)
        assert len(builds) == 2


# ---- equality, copy, description ------------------------------------------------------------------------------------------

class TestValue:
    def test_equal_by_value_and_unhashable(self):
        assert StarEntailment(RDFS) == StarEntailment([RDFS.value])
        assert StarEntailment(RDFS) != StarEntailment(RL)
        assert StarEntailment(RDFS) != StarEntailment(RDFS, cache="drop")
        assert StarEntailment(RDFS) != "x"
        with pytest.raises(TypeError, match="unhashable"):
            hash(StarEntailment(RDFS))
        with pytest.raises(TypeError):
            {StarEntailment(RDFS)}

    def test_a_graph_and_a_loader_are_compared_by_identity(self):
        a, b = graph(), graph()
        assert StarEntailment(RDFS, ont_graph=a) == StarEntailment(RDFS, ont_graph=a)
        assert StarEntailment(RDFS, ont_graph=a) != StarEntailment(RDFS, ont_graph=b)

        def loader(iri):
            return None

        assert StarEntailment(RDFS, imports_loader=as_test_loader(loader)) == StarEntailment(RDFS, imports_loader=as_test_loader(loader))
        assert StarEntailment(RDFS, imports_loader=as_test_loader(loader)) != StarEntailment(RDFS, imports_loader=as_test_loader(lambda i: None))

    def test_equality_ignores_the_copies(self):
        a, b = StarEntailment(RDFS), StarEntailment(RDFS)
        a.view(graph())
        assert a == b

    def test_copy_changes_settings_and_shares_no_copies(self, builds):
        e, g = StarEntailment(RDFS), graph()
        first = e.view(g)
        c = e.copy(cache="no-refresh")
        assert c.cache == "no-refresh" and e.cache == "auto" and c.regimes == e.regimes
        assert c.view(g) is not first and len(builds) == 2
        assert copy_module.copy(e) == e and copy_module.deepcopy(e) == e
        assert copy_module.copy(e).view(g) is not first
        with pytest.raises(TypeError, match="no setting 'speed'"):
            e.copy(speed=1)

    def test_copy_of_a_default_is_writable(self):
        c = resolve(RDFS).copy()
        c.cache = "drop"
        assert c.cache == "drop"

    def test_to_dict_and_to_json_list_regimes_sorted_in_every_case(self):
        def loader(iri):
            return None

        e = StarEntailment([RL, RDFS], ont_graph=graph(), imports_loader=as_test_loader(loader), follow_imports=True)
        expected = {
            "regimes": sorted([RL.value, RDFS.value]),
            "ont_graph": {"type": "StarGraph", "triples": 2},
            "engine": "hermit",
            "timeout": None,
            "cache": "auto",
            "imports_loader": as_test_loader("FakeLoader"),
            "follow_imports": True,
        }
        assert e.to_dict() == expected
        assert json.loads(e.to_json()) == expected
        assert StarEntailment(RDFS).to_dict()["regimes"] == [RDFS.value]
        assert StarEntailment().to_dict()["regimes"] == []
        assert StarEntailment(RDFS).to_dict()["ont_graph"] is None

    def test_repr_names_what_differs_from_the_defaults(self):
        assert repr(StarEntailment(RDFS)) == f"StarEntailment(regimes=[{RDFS.value!r}])"
        assert "cache='drop'" in repr(StarEntailment(RDFS, cache="drop"))


# ---- the object-owned cache -----------------------------------------------------------------------------------------------

class TestCache:
    def test_the_view_has_the_entailed_triples_and_is_kept(self, builds):
        e, g = StarEntailment(RDFS), graph()
        v = e.view(g)
        assert has_animal(v) and not has_animal(g)
        assert e.view(g) is v and len(builds) == 1

    def test_two_graphs_one_object(self, builds):
        e, a, b = StarEntailment(RDFS), graph(), graph()
        va, vb = e.view(a), e.view(b)
        assert va is not vb and len(builds) == 2
        assert e.view(a) is va and e.view(b) is vb and len(builds) == 2

    def test_auto_rebuilds_after_a_write_and_no_refresh_does_not(self, builds):
        auto, frozen, g = StarEntailment(RDFS), StarEntailment(RDFS, cache="no-refresh"), graph()
        a1, f1 = auto.view(g), frozen.view(g)
        g.add((n("tom"), TYPE, n("Dog")))
        a2, f2 = auto.view(g), frozen.view(g)
        assert a2 is not a1 and (n("tom"), TYPE, n("Animal")) in set(a2.triples())
        assert f2 is f1 and (n("tom"), TYPE, n("Animal")) not in set(f2.triples())
        assert len(builds) == 3

    def test_no_refresh_builds_when_none_is_kept_and_clear_refreshes(self, builds):
        e, g = StarEntailment(RDFS, cache="no-refresh"), graph()
        e.view(g)
        e.clear()
        e.view(g)
        assert len(builds) == 2

    def test_drop_keeps_nothing(self, builds):
        e, g = StarEntailment(RDFS, cache="drop"), graph()
        a, b = e.view(g), e.view(g)
        assert a is not b and len(builds) == 2 and has_animal(a)
        assert not e._kept.get(star_entailment.union.version_of(g.store))

    def test_a_graph_that_goes_away_frees_its_copy(self):
        e = StarEntailment(RDFS)
        g = graph()
        view = e.view(g)
        assert len(e._kept) == 1
        del g, view
        gc.collect()
        assert len(e._kept) == 0

    def test_clear_for_one_graph_leaves_the_others(self, builds):
        e, a, b = StarEntailment(RDFS), graph(), graph()
        va, vb = e.view(a), e.view(b)
        e.clear(a)
        assert e.view(b) is vb and e.view(a) is not va

    def test_a_write_to_one_graph_leaves_the_copy_of_another(self, builds):
        e, a, b = StarEntailment(RDFS), graph(), graph()
        va, vb = e.view(a), e.view(b)
        a.add((n("tom"), TYPE, n("Dog")))
        assert e.view(b) is vb and len(builds) == 2  # b was not touched
        va2 = e.view(a)
        assert va2 is not va and len(builds) == 3  # a is made again, once
        assert (n("tom"), TYPE, n("Animal")) in set(va2.triples())
        assert e.view(a) is va2 and e.view(b) is vb and len(builds) == 3

    def test_a_rule_set_given_the_object_reuses_the_copy_of_each_graph(self, builds):
        from starlayer.sparql import StarRuleSet

        e, a, b = StarEntailment(RDFS), graph(), graph()
        e.view(a), e.view(b)
        rules = StarRuleSet(f"RULE {{ ?x <{EX}pet> true }} WHERE {{ ?x a <{EX}Animal> }}")
        for g in (a, b):
            rules.entailment = e
            assert (n("rex"), n("pet"), ox.Literal("true", datatype=ox.NamedNode("http://www.w3.org/2001/XMLSchema#boolean"))) in set(rules.apply_rules(data_graph=g).triples())
        assert len(builds) == 2  # the rule set found both copies the object already held

    def test_at_most_max_entries_per_store_least_recently_used_first(self, builds, monkeypatch):
        monkeypatch.setattr(cache, "MAX_ENTRIES", 2)
        ds = StarDataset()
        names = [n("g1"), n("g2"), n("g3")]
        for name in names:
            ds.add((n("Dog"), SUB, n("Animal"), name))
        e = StarEntailment(RDFS)
        views = [e.view(ds.graph(name)) for name in names]
        assert len(e._kept[star_entailment.union.version_of(ds.store)]) == 2
        assert e.view(ds.graph(names[2])) is views[2]  # the newest is kept
        assert e.view(ds.graph(names[0])) is not views[0]  # the oldest went

    def test_two_regime_sets_are_two_copies_side_by_side(self, builds):
        e, g = StarEntailment(RDFS), graph()
        v1 = e.view(g)
        v2 = e.with_extra_regimes(RDF).view(g)
        assert v1 is not v2 and len(builds) == 2
        assert e.view(g) is v1 and e.with_extra_regimes(RDF).view(g) is v2 and len(builds) == 2

    def test_a_view_of_a_dataset_and_of_a_graph_on_one_store_are_separate_keys_of_one_object(self, builds):
        ds = StarDataset()
        ds.add((n("Dog"), SUB, n("Animal"), ox.DefaultGraph()))
        ds.add((n("rex"), TYPE, n("Dog"), ox.DefaultGraph()))
        e = StarEntailment(RDFS)
        a, b = e.view(ds), e.view(ds.default_graph)
        assert a is e.view(ds) and b is e.view(ds.default_graph)
        assert has_animal(a) and has_animal(b)

    def test_a_graph_and_a_dataset_on_one_store_share_the_store_entry_map(self, builds):
        g = graph()
        ds = StarDataset(store=g.store)
        e = StarEntailment(RDFS)
        e.view(g)
        e.view(ds)
        assert len(e._kept) == 1  # one store, one entry map; the wrappers differ only in their key
        assert len(builds) == 2
        assert e.view(g) is e.view(g) and e.view(ds) is e.view(ds) and len(builds) == 2

    def test_a_weak_default_is_found_through_the_graph_clear_method(self, builds):
        e, g = StarEntailment(RDFS), graph()
        v = e.view(g)
        g.clear_entailment_cache()
        assert e.view(g) is not v


OWLRL_BAD = StarGraph()
OWLRL_BAD.parse(data="@prefix ex: <http://e/> . @prefix owl: <http://www.w3.org/2002/07/owl#> . ex:Dog owl:disjointWith ex:Cat . ex:fido a ex:Dog, ex:Cat .", format="turtle")


class TestInconsistent:
    def test_the_error_is_kept_with_the_entry_and_raised_again(self, builds):
        e = StarEntailment(RL)
        with raises_kind("inconsistent") as first:
            e.view(OWLRL_BAD)
        assert len(builds) == 1
        with raises_kind("inconsistent") as second:
            e.view(OWLRL_BAD)
        assert len(builds) == 1  # the kept entry, not a new run
        assert str(first.value) == str(second.value)

    def test_the_private_switch_returns_the_copy_with_its_error_node(self):
        e = StarEntailment(RL)
        view = e.view(OWLRL_BAD, _report_inconsistent=True)
        assert len(view) > len(OWLRL_BAD)
        with raises_kind("inconsistent"):
            e.view(OWLRL_BAD)

    @hermit
    def test_owl_direct_builds_and_keeps_a_copy(self, builds):
        e, g = StarEntailment(DIRECT, timeout=120), graph()
        v = e.view(g)
        assert has_animal(v) and e.view(g) is v and len(builds) == 1


# ---- sharing ---------------------------------------------------------------------------------------------------------------

class TestSharing:
    def test_a_graph_and_a_dataset_hold_one_copy_for_one_view_key(self, builds):
        ds = StarDataset()
        ds.add((n("Dog"), SUB, n("Animal"), ox.DefaultGraph()))
        ds.add((n("rex"), TYPE, n("Dog"), ox.DefaultGraph()))
        again = StarDataset(store=ds.store)  # a second wrapper of one store
        e = StarEntailment(RDFS)
        assert e.view(ds) is e.view(again) and len(builds) == 1

    def test_the_prefixes_of_the_last_caller_win(self):
        e, g = StarEntailment(RDFS), graph()
        g.prefixes["ex"] = EX
        assert e.view(g).prefixes["ex"] == EX


# ---- with_extra_regimes ---------------------------------------------------------------------------------------------------

class TestWithExtraRegimes:
    def test_the_original_is_unchanged_and_the_derived_differs(self):
        e = StarEntailment(RDFS, cache="no-refresh")
        d = e.with_extra_regimes([RL])
        assert e.regimes == frozenset({RDFS.value})
        assert d.regimes == frozenset({RDFS.value, RL.value})
        assert d != e and d.cache == "no-refresh"

    def test_the_derived_is_read_only_and_a_snapshot(self):
        e = StarEntailment(RDFS)
        d = e.with_extra_regimes(RDF)
        with pytest.raises(TypeError, match="with_extra_regimes"):
            d.cache = "drop"
        e.cache = "drop"
        assert d.cache == "auto"

    def test_a_bad_extra_regime_raises_what_normalise_raises(self):
        with raises_kind("unsupported"):
            StarEntailment(RDFS).with_extra_regimes("http://example.org/nope")
        with pytest.raises(TypeError, match="named by text or an IRI"):
            StarEntailment(RDFS).with_extra_regimes(4)

    def test_the_copy_is_kept_in_the_originals_cache_under_its_own_key(self, builds):
        e, g = StarEntailment(RDFS), graph()
        v = e.with_extra_regimes(RDF).view(g)
        assert e.with_extra_regimes(RDF).view(g) is v and len(builds) == 1
        assert len(e._kept[star_entailment.union.version_of(g.store)]) == 1
        assert e.view(g) is not v and len(builds) == 2

    def test_clearing_the_original_frees_the_derived_copy(self, builds):
        e, g = StarEntailment(RDFS), graph()
        v = e.with_extra_regimes(RDF).view(g)
        e.clear()
        assert e.with_extra_regimes(RDF).view(g) is not v

    def test_the_derived_of_an_interned_default_leaves_it_untouched(self):
        d = resolve(RDFS).with_extra_regimes(RDF)
        assert resolve(RDFS).regimes == frozenset({RDFS.value}) and d.regimes != resolve(RDFS).regimes


# ---- imports through the object's loader ------------------------------------------------------------------------------------

def importing(root: str, *iris: ox.NamedNode, **kw) -> StarGraph:
    g = StarGraph(**kw)
    g.add((n(root), TYPE, ONTOLOGY))
    for iri in iris:
        g.add((n(root), IMPORTS, iri))
    return g


class TestImports:
    """#226: the object's ``follow_imports`` / ``imports_loader`` govern the ontology's imports; the data graph's imports are the graph's own."""

    def test_all_or_nothing_before_any_reasoning(self, builds):
        data = importing("data", n("a"), n("b"), follow_imports=True)
        e = StarEntailment(RDFS, imports_loader=as_test_loader(lambda iri: None))
        with raises_kind("import") as info:
            e.view(data)
        assert set(info.value.unresolved) == {n("a"), n("b")}
        assert builds == []

    def test_a_data_graph_that_does_not_follow_reads_no_import_whatever_the_object_says(self, builds):
        data = importing("data", n("a"))
        for e in (StarEntailment(RDFS), StarEntailment(RDFS, imports_loader=as_test_loader(lambda iri: None)), StarEntailment(RDFS, follow_imports=True)):
            assert e.view(data) is not None
        assert len(builds) == 3  # one copy per object, none of them read an import

    def test_a_loader_on_the_object_resolves_the_ontologys_imports_and_merges_them_into_the_copy(self, builds):
        ontology = StarGraph()
        ontology.add((n("imp"), TYPE, ONTOLOGY))
        ontology.add((n("Dog"), SUB, n("Animal")))
        data = StarGraph()
        data.add((n("rex"), TYPE, n("Dog")))
        ont = importing("ont", n("imp"))
        loader = lambda iri: ontology if iri == n("imp") else None  # noqa: E731
        v = StarEntailment(RDFS, ont_graph=ont, imports_loader=as_test_loader(loader)).view(data)
        assert has_animal(v) and (n("Dog"), SUB, n("Animal")) in set(v.triples())
        assert (n("Dog"), SUB, n("Animal")) not in set(data.triples())
        with raises_kind("import"):
            StarEntailment(RDFS, ont_graph=ont).view(data)  # no loader on the object: the ontology graph's own and the data graph's are not read
        skipped = StarEntailment(RDFS, ont_graph=ont, follow_imports=False).view(data)  # no import read, no loader needed
        assert (n("Dog"), SUB, n("Animal")) not in set(skipped.triples())

    def test_the_data_graphs_own_follow_merges_its_imports_into_the_base(self, builds):
        ontology = StarGraph()
        ontology.add((n("imp"), TYPE, ONTOLOGY))
        ontology.add((n("Dog"), SUB, n("Animal")))
        data = importing("data", n("imp"), follow_imports=True, imports_loader=as_test_loader(lambda iri: ontology))
        data.add((n("rex"), TYPE, n("Dog")))
        v = StarEntailment(RDFS).view(data)
        assert has_animal(v) and (n("Dog"), SUB, n("Animal")) in set(v.triples())
        assert (n("Dog"), SUB, n("Animal")) not in set(data.triples())

    def test_follow_imports_false_loads_and_checks_nothing_of_the_ontology(self, builds):
        ont = importing("ont", n("missing"))
        data = StarGraph()
        assert StarEntailment(RDFS, ont_graph=ont, follow_imports=False).view(data) is not None
        with raises_kind("import"):
            StarEntailment(RDFS, ont_graph=ont).view(data)

    def test_follow_imports_false_on_the_object_does_not_reach_the_data_graph(self, builds):
        data = importing("data", n("missing"), follow_imports=True)
        with raises_kind("import"):
            StarEntailment(RDFS, follow_imports=False).view(data)
        data.follow_imports = False  # the graph's own flag does
        assert StarEntailment(RDFS).view(data) is not None

    def test_the_object_exposes_the_import_settings(self):
        def loader(iri):
            return None

        e = StarEntailment(RDFS, imports_loader=as_test_loader(loader))
        assert e.imports_loader is as_test_loader(loader) and e.follow_imports is True
        with pytest.raises(TypeError):
            StarEntailment(RDFS, follow_imports=None)

    def test_a_changed_import_is_a_new_copy(self, builds):
        ontology = StarGraph()
        ontology.add((n("imp"), TYPE, ONTOLOGY))
        data = importing("data", n("imp"), follow_imports=True, imports_loader=as_test_loader(lambda iri: ontology))
        data.add((n("rex"), TYPE, n("Dog")))
        e = StarEntailment(RDFS)
        e.view(data)
        ontology.add((n("Dog"), SUB, n("Animal")))
        data.refresh_imports()  # the loader's answer changed: the kept document is dropped
        assert has_animal(e.view(data)) and len(builds) == 2

    def test_graphs_with_and_without_follow_do_not_share_a_copy(self, builds):
        ontology = StarGraph()
        ontology.add((n("imp"), TYPE, ONTOLOGY))
        ontology.add((n("Dog"), SUB, n("Animal")))
        plain = importing("data", n("imp"))
        plain.add((n("rex"), TYPE, n("Dog")))
        following = importing("data", n("imp"), follow_imports=True, imports_loader=as_test_loader(lambda iri: ontology))
        following.add((n("rex"), TYPE, n("Dog")))
        e = StarEntailment(RDFS)
        a, b = e.view(plain), e.view(following)
        assert a is not b and not has_animal(a) and has_animal(b)
        assert e.view(plain) is a and e.view(following) is b


class TestPickling:
    def test_an_object_pickles_by_its_settings_without_its_copies(self, builds):
        import pickle

        e, g = StarEntailment(RL, cache="no-refresh"), graph()
        e.view(g)
        loaded = pickle.loads(pickle.dumps(e))
        assert loaded == e and loaded is not e and not loaded._kept

    def test_a_shared_default_loads_as_the_default_and_a_snapshot_stays_read_only(self):
        import pickle

        default = star_entailment.resolve(RDFS)
        assert pickle.loads(pickle.dumps(default)) is default
        snapshot = StarEntailment(RDFS).with_extra_regimes(RL)
        loaded = pickle.loads(pickle.dumps(snapshot))
        assert loaded == snapshot
        with pytest.raises(TypeError):
            loaded.cache = "drop"


# ---- the regime setting is `regimes` (2026-12-20); `entailment` names a whole StarEntailment everywhere else ----------------------

class TestRegimesSetting:
    def test_keyword_and_positional_give_equal_objects(self):
        assert StarEntailment(regimes=RDFS) == StarEntailment(RDFS)
        assert StarEntailment(regimes=[RDFS, RL], timeout=None).regimes == frozenset({RDFS.value, RL.value})
        assert StarEntailment(regimes=None).regimes == frozenset()

    def test_the_old_keyword_is_an_unknown_keyword(self):
        with pytest.raises(TypeError):
            StarEntailment(entailment=RDFS)
        with pytest.raises(TypeError):
            StarEntailment(RDFS).copy(entailment=RL)

    def test_regimes_reads_and_assigns_and_entailment_does_not_exist(self):
        e = StarEntailment(RDFS)
        e.regimes = RL
        assert e.regimes == frozenset({RL.value})
        with pytest.raises(AttributeError):
            _ = e.entailment
        with pytest.raises(AttributeError):
            e.entailment = RDFS
        assert "entailment" not in star_entailment.SETTINGS and star_entailment.SETTINGS[0] == "regimes"

    def test_assignment_discards_the_kept_copies_and_a_bad_regime_still_raises(self):
        g = graph()
        e = StarEntailment(RDFS)
        e.view(g)
        assert e._kept.get(star_entailment.union.version_of(g.store))
        e.regimes = RL
        assert not e._kept.get(star_entailment.union.version_of(g.store))
        with raises_kind("unsupported"):
            e.regimes = "http://example.org/not-a-regime"
        assert e.regimes == frozenset({RL.value})

    def test_to_dict_and_to_json_use_regimes(self):
        e = StarEntailment([RL, RDFS])
        d = e.to_dict()
        assert d["regimes"] == sorted([RL.value, RDFS.value]) and "entailment" not in d
        loaded = json.loads(e.to_json())
        assert loaded["regimes"] == d["regimes"] and "entailment" not in loaded
        assert list(d)[0] == "regimes"

    def test_a_graph_holds_the_object_and_reads_its_regimes_end_to_end(self):
        mine = StarEntailment(regimes=RDFS)
        g = StarGraph(entailment=mine)
        assert g.entailment is mine
        assert g.entailment.regimes == frozenset({RDFS.value})
        assert StarGraph(entailment=RDFS).entailment.regimes == frozenset({RDFS.value})

    def test_regimes_can_be_switched_on_an_object_made_for_owl_direct(self):
        my = StarEntailment(DIRECT, engine="rustdl", timeout=30)
        my.regimes = ENTAILMENT.RDFS
        assert my.regimes == frozenset({RDFS.value}) and (my.engine, my.timeout) == ("rustdl", 30)
        g = graph()
        assert my.view(g) is not g  # the RDFS closure, the engine plays no part
        my.regimes = DIRECT
        assert my.regimes == frozenset({DIRECT.value}) and (my.engine, my.timeout) == ("rustdl", 30)
