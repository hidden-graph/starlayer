"""``closure.normalise``: the option checks of ``query()``, ``infer()`` and the SHACL processor in one place, with the error each gives today;
and the behaviours of today that the entailment/imports unification design (docs/working, 2026-12-16) rests on, pinned before anything changes."""

from __future__ import annotations

import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import ENTAILMENT, StarLayerGraph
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
    """What the existing entry point gives for these options."""
    g = StarLayerGraph()
    if caller == "query":
        return _caught(lambda: g.query("ASK {}", entailment=entailment, **kw))
    if caller == "infer":
        return _caught(lambda: g.infer(entailment, **kw))
    return _caught(lambda: entailed_view(g, entailment, **kw))


def _normalised(caller: str, entailment, **kw):
    return _caught(lambda: normalise(entailment, caller=caller, **kw))


# ---- (a) every error text of today is given by normalise ----------------------------------------------------------------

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
def test_bad_options_give_the_error_of_the_existing_entry_point(caller, entailment, kw):
    if caller == "infer" and "timeout" in kw:
        pytest.skip("infer's unset timeout is its default value, covered below")
    real = _real(caller, entailment, **kw)
    assert real is not None, "the case must be an error today"
    assert _normalised(caller, entailment, **kw) == real


@pytest.mark.parametrize(
    ("entailment", "kw"),
    [
        (ENTAILMENT.RDFS, {"timeout": 5.0}),
        (ENTAILMENT.RDFS, {"timeout": None}),
        ([], {}),
        (42, {}),
        ([DIRECT, ENTAILMENT.RDFS], {}),
        (DIRECT, {"engine": "bogus"}),
    ],
)
def test_infer_only_errors(entailment, kw):
    real = _real("infer", entailment, **kw)
    assert real is not None
    # infer's own default timeout is 120.0, the value it treats as unset; None is "set" there
    assert _normalised("infer", entailment, **({"timeout": 120.0} | kw)) == real


def test_infer_default_timeout_and_a_valid_set_are_accepted():
    options = normalise([ENTAILMENT.RDFS, OWL_RL], caller="infer", timeout=120.0)
    assert options.entailment == frozenset({ENTAILMENT.RDFS.value, OWL_RL.value})


def test_shacl_accepts_a_combination_with_owl_direct_and_a_set_and_no_regime():
    assert normalise([DIRECT, ENTAILMENT.RDFS], caller="shacl").entailment == frozenset({DIRECT.value, ENTAILMENT.RDFS.value})
    assert normalise(None, caller="shacl", engine="rustdl").entailment == frozenset()  # no regime: nothing to check, as entailed_view returns early
    assert _real("shacl", None, engine="rustdl") is None


def test_query_takes_one_regime_a_set_is_a_type_error():
    assert _real("query", [ENTAILMENT.RDFS, OWL_RL]) is not None
    assert _normalised("query", [ENTAILMENT.RDFS, OWL_RL]) == _real("query", [ENTAILMENT.RDFS, OWL_RL])


@pytest.mark.parametrize("caller", ["query", "shacl"])
def test_cache_value_check_is_the_one_every_entry_point_gives(caller):
    real = _real(caller, OWL_RL, cache="bogus")
    mine = _normalised(caller, OWL_RL, cache="bogus")
    assert mine == (ValueError, "cache must be one of ['auto', 'drop', 'no-refresh'], got 'bogus'", None)
    assert real == mine
    for good in ("auto", "no-refresh", "drop"):
        assert normalise(OWL_RL, caller=caller, cache=good).cache == good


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
    with pytest.raises(ValueError, match="caller must be one of"):
        normalise(caller="x")


# ---- (b) the "(check)" claims of the design document, as today's behaviour ----------------------------------------------

def _importing(imports_loader=None) -> StarLayerGraph:
    g = StarLayerGraph(imports_loader=imports_loader)
    g.add((n("root"), RDF_TYPE, ONTOLOGY))
    g.add((n("root"), IMPORTS, n("lib")))
    g.add((n("a"), n("parent"), n("b")))
    return g


RULES = f"PREFIX ex: <{EX}>\nRULE {{ ?x ex:anc ?y }} WHERE {{ ?x ex:parent ?y }}"


def test_srl_without_a_regime_ignores_the_data_graphs_owl_imports():
    calls = []

    def graph_loader(iri):
        calls.append(iri)

    inferred = StarRuleSet(RULES).infer(_importing(graph_loader), entailment=None)
    assert (n("a"), n("anc"), n("b")) in set(inferred.triples())
    assert calls == []  # an unresolvable import raised nothing and the loader was never asked


def test_srl_with_a_regime_reads_the_data_imports_through_infer_with_the_graphs_loader():
    graph_calls: list = []
    rule_set_calls: list = []

    def graph_loader(iri):
        graph_calls.append(iri)
        lib = StarLayerGraph()
        lib.add((iri, RDF_TYPE, ONTOLOGY))
        return lib

    def rule_set_loader(iri):
        rule_set_calls.append(iri)

    rules = StarRuleSet(RULES, imports_loader=rule_set_loader)
    rules.infer(_importing(graph_loader), entailment=ENTAILMENT.RDFS)
    assert graph_calls == [n("lib")] and rule_set_calls == []
    # with no loader on the graph the import is unresolved, and the rule set's own loader is not consulted for it
    with pytest.raises(ExecutionError) as caught:
        rules.infer(_importing(), entailment=ENTAILMENT.RDFS)
    assert caught.value.kind == "import" and caught.value.unresolved == (n("lib"),)
    assert rule_set_calls == []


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
        g.infer(ENTAILMENT.RDFS, ont_graph=ont)
    assert caught.value.kind == "import" and caught.value.unresolved == (n("missing"),)
    for regime in (ENTAILMENT.RDFS, OWL_RL):
        with pytest.raises(ExecutionError):
            g.query("SELECT ?c WHERE { <%srex> a ?c }" % EX, entailment=regime, ont_graph=ont)
    assert set(calls) == {n("missing")}
    inferred = g.infer(ENTAILMENT.RDFS, ont_graph=ont, ignore_imports=True)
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
    g.query("ASK {}", entailment=OWL_RL, cache="drop")
    assert len(entries) == 1
    g.clear_entailment_cache()
    assert len(entries) == 0
