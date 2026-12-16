"""``closure.normalise``: the option checks of the SHACL processor and (through ``StarEntailment``) ``query()`` and ``infer()`` in one place;
and the behaviours of today that the entailment/imports unification design (docs/working, 2026-12-16) rests on, pinned before anything changes."""

from __future__ import annotations

import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import ENTAILMENT, StarEntailment, StarLayerGraph
from starlayer.graph.entailment import cache
from starlayer.graph.entailment.closure import EntailmentOptions, normalise
from starlayer.shacl.engine.entailment import entailed_view
from starlayer.sparql import StarRuleSet

EX = "http://example.org/"
OWL = "http://www.w3.org/2002/07/owl#"
RDF_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
IMPORTS = ox.NamedNode(OWL + "imports")
ONTOLOGY = ox.NamedNode(OWL + "Ontology")
DIRECT = ENTAILMENT["OWL-Direct"]
OWL_RL = ENTAILMENT["OWL-RDF-Based"]


def n(local: str) -> ox.NamedNode:
    return ox.NamedNode(EX + local)


def _caught(call):
    try:
        call()
    except Exception as error:
        return type(error), str(error), getattr(error, "kind", None)
    return None


def _real(caller: str, entailment, **kw):
    """What the entry point gives for these options (``query()`` and ``infer()`` take them through a ``StarEntailment``)."""
    g = StarLayerGraph()
    if caller == "query":
        return _caught(lambda: g.query("ASK {}", entailment=StarEntailment(entailment, **kw)))
    if caller == "infer":
        return _caught(lambda: g.infer(StarEntailment(entailment, **kw)))
    return _caught(lambda: entailed_view(g, StarEntailment(entailment, **kw)))


def _normalised(entailment, **kw):
    return _caught(lambda: normalise(entailment, **kw))


# ---- (a) every error text is given by normalise, for every entry point ----------------------------------------------------

CASES = [
    ("rdfs", {}),  # not a registered regime name
    (ENTAILMENT.D, {}),  # recognised, not implemented
    (42, {}),  # neither text nor an IRI
    ([42], {}),
    (ENTAILMENT.RDFS, {"engine": "rustdl"}),
    (ENTAILMENT.RDFS, {"timeout": 5}),
    (OWL_RL, {"engine": "rustdl"}),
    (DIRECT, {"engine": "bogus"}),
]


@pytest.mark.parametrize("caller", ["query", "infer", "shacl"])
@pytest.mark.parametrize(("entailment", "kw"), CASES)
def test_bad_options_give_the_one_error_of_normalise_on_every_entry_point(caller, entailment, kw):
    real = _real(caller, entailment, **kw)
    assert real is not None, "the case must be an error"
    assert _normalised(entailment, **kw) == real


@pytest.mark.parametrize(
    ("entailment", "message"),
    [
        ([], "at least one entailment regime"),
        ([DIRECT, ENTAILMENT.RDFS], "OWL-Direct cannot be combined"),
    ],
)
def test_infer_only_errors(entailment, message):
    """``infer()`` returns one graph from one closure, so it still refuses what the object accepts (the SHACL engine combines them)."""
    with pytest.raises(ValueError, match=message):
        StarLayerGraph().infer(entailment)


def test_infer_takes_timeout_none_as_unset_and_a_valid_set_is_accepted():
    """``None`` is unset, and the OWL-Direct default of 120 seconds is applied inside. A timeout given for a regime that has none is an error, 120.0 included."""
    options = normalise([ENTAILMENT.RDFS, OWL_RL], timeout=None)
    assert options.entailment == frozenset({ENTAILMENT.RDFS.value, OWL_RL.value})
    assert normalise(DIRECT, timeout=30).timeout == 30
    for bad in (120.0, 5):
        with pytest.raises(ValueError, match="timeout=.* is only meaningful for the OWL-Direct"):
            StarLayerGraph().infer(entailment=StarEntailment(ENTAILMENT.RDFS, timeout=bad))
    assert _real("infer", ENTAILMENT.RDFS, cache="bogus") == (ValueError, "cache must be one of ['auto', 'drop', 'no-refresh'], got 'bogus'", None)
    assert StarLayerGraph().infer(entailment=StarEntailment(ENTAILMENT.RDFS, cache="drop")) is not None  # accepted; infer() keeps no copy, so it has no effect


def test_shacl_accepts_a_combination_with_owl_direct_and_a_set_and_no_regime():
    assert normalise([DIRECT, ENTAILMENT.RDFS], caller="shacl").entailment == frozenset({DIRECT.value, ENTAILMENT.RDFS.value})
    assert normalise(None, caller="shacl", engine="rustdl").entailment == frozenset()  # no regime: nothing to check, as entailed_view returns early
    assert _real("shacl", None, engine="rustdl") is None


def test_query_takes_a_set_of_regimes_through_the_object_and_the_shorthand():
    """``query()`` refused a set with a ``TypeError`` before it took a ``StarEntailment`` (the object takes one, as SHACL does)."""
    g = StarLayerGraph()
    g.add((n("rex"), RDF_TYPE, n("Dog")))
    both = [ENTAILMENT.RDFS, OWL_RL]
    assert _real("query", both) is None
    assert list(g.query("ASK {}", entailment=both)) == list(g.query("ASK {}", entailment=StarEntailment(both)))


@pytest.mark.parametrize("caller", ["query", "shacl", "infer"])
def test_cache_value_check_is_the_one_every_entry_point_gives(caller):
    real = _real(caller, OWL_RL, cache="bogus")
    mine = _normalised(OWL_RL, cache="bogus")
    assert mine == (ValueError, "cache must be one of ['auto', 'drop', 'no-refresh'], got 'bogus'", None)
    assert real == mine
    for good in ("auto", "no-refresh", "drop"):
        assert normalise(OWL_RL, cache=good).cache == good


def test_defaults_and_the_frozen_bundle():
    options = normalise()
    assert options == EntailmentOptions()
    assert (options.entailment, options.engine, options.timeout, options.cache) == (frozenset(), "hermit", None, "auto")
    with pytest.raises(AttributeError):
        options.cache = "drop"  # type: ignore[misc]
    loader = lambda iri: None  # noqa: E731
    kept = normalise(ENTAILMENT.RDFS, ont_graph=[], imports_loader=loader, ignore_imports=True)
    assert kept.imports_loader is loader and kept.ignore_imports is True and kept.ont_graph == []


def test_an_unknown_caller_is_refused():
    for gone in ("x", "query", "infer"):  # the last two went with the keywords of query() and infer()
        with pytest.raises(ValueError, match="caller must be one of"):
            normalise(caller=gone)


# ---- (b) the "(check)" claims of the design document, as today's behaviour ----------------------------------------------

def _importing(imports_loader=None) -> StarLayerGraph:
    g = StarLayerGraph(imports_loader=imports_loader)
    g.add((n("root"), RDF_TYPE, ONTOLOGY))
    g.add((n("root"), IMPORTS, n("lib")))
    g.add((n("a"), n("parent"), n("b")))
    return g


RULES = f"PREFIX ex: <{EX}>\nRULE {{ ?x ex:anc ?y }} WHERE {{ ?x ex:parent ?y }}"


def test_srl_without_a_regime_reads_the_data_graphs_owl_imports_with_the_graphs_loader():
    """Stage 1 pinned that a rule set with no regime ignored the data graph's imports. Since stage 4 it always reads them (all or nothing),
    with the graph's own loader when the call and the rule set have none."""
    calls = []

    def graph_loader(iri):
        calls.append(iri)

    with pytest.raises(ExecutionError) as caught:
        StarRuleSet(RULES).infer(_importing(graph_loader), entailment=None)
    assert caught.value.kind == "import" and caught.value.unresolved == (n("lib"),)
    assert calls == [n("lib")]
    inferred = StarRuleSet(RULES).infer(_importing(graph_loader), entailment=StarEntailment(None, ignore_imports=True))
    assert (n("a"), n("anc"), n("b")) in set(inferred.triples())
    assert calls == [n("lib")]  # ignore_imports=True asked nobody


def test_srl_reads_the_data_imports_with_the_rule_sets_loader_before_the_graphs():
    """Pinned at stage 1 as "with a regime, through ``graph.infer()`` with the graph's loader, the rule set's not consulted". Since stage 4 the
    loader is the object's (the call's, else the rule set's), else the graph's, for the data graph's ``owl:imports`` as for the rule text's ``IMPORTS``."""
    graph_calls: list = []
    rule_set_calls: list = []

    def graph_loader(iri):
        graph_calls.append(iri)
        lib = StarLayerGraph()
        lib.add((iri, RDF_TYPE, ONTOLOGY))
        return lib

    def rule_set_loader(iri):
        rule_set_calls.append(iri)
        lib = StarLayerGraph()
        lib.add((iri, RDF_TYPE, ONTOLOGY))
        return lib

    rules = StarRuleSet(RULES, entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=rule_set_loader))
    rules.infer(_importing(graph_loader))
    assert rule_set_calls == [n("lib")] and graph_calls == []
    StarRuleSet(RULES, entailment=ENTAILMENT.RDFS).infer(_importing(graph_loader))  # no loader on its object: the graph's
    assert graph_calls == [n("lib")]
    # with a loader on neither the import is unresolved
    with pytest.raises(ExecutionError) as caught:
        StarRuleSet(RULES, entailment=ENTAILMENT.RDFS).infer(_importing())
    assert caught.value.kind == "import" and caught.value.unresolved == (n("lib"),)


def _ont_with_unresolvable_import() -> StarLayerGraph:
    ont = StarLayerGraph()
    ont.add((n("ont"), RDF_TYPE, ONTOLOGY))
    ont.add((n("ont"), IMPORTS, n("missing")))
    ont.add((n("Dog"), ox.NamedNode("http://www.w3.org/2000/01/rdf-schema#subClassOf"), n("Animal")))
    return ont


def test_infer_and_query_resolve_the_owl_imports_of_ont_graph():
    """Stage 1 pinned that they were ignored; since stage 3 an ``ont_graph``'s imports are resolved (or the call raises) like every other kind."""
    calls: list = []

    def loader(iri):
        calls.append(iri)
        return None

    g = StarLayerGraph(imports_loader=loader)
    g.add((n("rex"), RDF_TYPE, n("Dog")))
    ont = _ont_with_unresolvable_import()
    with pytest.raises(ExecutionError) as caught:
        g.infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont))
    assert caught.value.kind == "import" and caught.value.unresolved == (n("missing"),)
    for regime in (ENTAILMENT.RDFS, OWL_RL):
        with pytest.raises(ExecutionError):
            g.query("SELECT ?c WHERE { <%srex> a ?c }" % EX, entailment=StarEntailment(regime, ont_graph=ont))
    assert set(calls) == {n("missing")}
    inferred = g.infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, ignore_imports=True))
    assert (n("rex"), RDF_TYPE, n("Animal")) in set(inferred.triples())


def test_cache_drop_removes_only_its_own_key_and_keeps_no_copy_for_it():
    g = StarLayerGraph()
    g.add((n("rex"), RDF_TYPE, n("Dog")))
    entries = cache.cache_of(g.store).entries
    cache.entailed_store_view(g, [ENTAILMENT.RDFS])
    cache.entailed_store_view(g, [OWL_RL])
    assert len(entries) == 2
    rdfs_key = next(k for k in entries if k[1] == frozenset({ENTAILMENT.RDFS.value}))
    rdfs_copy = entries[rdfs_key].copy
    cache.entailed_store_view(g, [OWL_RL], cache="drop")  # its own key: the kept current copy is used and goes, nothing is put back
    assert [k[1] for k in entries] == [frozenset({ENTAILMENT.RDFS.value})] and entries[rdfs_key].copy is rdfs_copy
    cache.entailed_store_view(g, [ENTAILMENT.RDF], cache="drop")  # a key never kept stays absent
    assert len(entries) == 1
    g.query("ASK {}", entailment=StarEntailment(OWL_RL, cache="drop"))
    assert len(entries) == 1
    g.clear_entailment_cache()
    assert len(entries) == 0
