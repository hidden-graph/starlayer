"""``StarEntailment``'s option checks, which ``query()``, ``infer()`` and the SHACL processor share, and their error texts;
and the behaviours of today that the entailment/imports unification design (docs/working, 2026-12-16) rests on, pinned before anything changes."""

from __future__ import annotations

import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import ENTAILMENT, StarEntailment, StarGraph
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
    g = StarGraph()
    if caller == "query":
        return _caught(lambda: g.query("ASK {}", entailment=StarEntailment(entailment, **kw)))
    if caller == "infer":
        return _caught(lambda: g.infer(StarEntailment(entailment, **kw)))
    return _caught(lambda: entailed_view(g, StarEntailment(entailment, **kw)))


def _normalised(entailment, **kw):
    """What building the object alone gives: the one source of every entry point's error."""
    return _caught(lambda: StarEntailment(entailment, **kw))


# ---- (a) every error text is the object's own, on every entry point ----------------------------------------------------

CASES = [
    ("rdfs", {}),  # not a registered regime name
    (ENTAILMENT.D, {}),  # recognised, not implemented
    (42, {}),  # neither text nor an IRI
    ([42], {}),
    (ENTAILMENT.RDFS, {"engine": "bogus"}),  # an unknown engine is refused whatever the regime
    (DIRECT, {"engine": "bogus"}),
]


@pytest.mark.parametrize("caller", ["query", "infer", "shacl"])
@pytest.mark.parametrize(("entailment", "kw"), CASES)
def test_bad_options_give_the_objects_error_on_every_entry_point(caller, entailment, kw):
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
        StarGraph().infer(entailment)


def test_infer_takes_timeout_none_as_unset_and_a_valid_set_is_accepted():
    """``None`` is unset, and the OWL-Direct default of 120 seconds is applied inside. A timeout given for a regime that has none is ignored."""
    assert StarEntailment([ENTAILMENT.RDFS, OWL_RL], timeout=None).regimes == frozenset({ENTAILMENT.RDFS.value, OWL_RL.value})
    assert StarEntailment(DIRECT, timeout=30).timeout == 30
    for ignored in (120.0, 5):
        assert StarGraph().infer(entailment=StarEntailment(ENTAILMENT.RDFS, timeout=ignored)) is not None
    assert _real("infer", ENTAILMENT.RDFS, cache="bogus") == (ValueError, "cache must be one of ['auto', 'drop', 'no-refresh'], got 'bogus'", None)
    assert StarGraph().infer(entailment=StarEntailment(ENTAILMENT.RDFS, cache="drop")) is not None  # accepted; infer() keeps no copy, so it has no effect


def test_shacl_accepts_a_combination_with_owl_direct_and_a_set_and_no_regime():
    assert StarEntailment([DIRECT, ENTAILMENT.RDFS]).regimes == frozenset({DIRECT.value, ENTAILMENT.RDFS.value})
    assert StarEntailment(None, engine="rustdl").regimes == frozenset()  # no regime: nothing to check, as entailed_view returns early
    assert _real("shacl", None, engine="rustdl") is None


def test_query_takes_a_set_of_regimes_through_the_object_and_the_shorthand():
    """``query()`` refused a set with a ``TypeError`` before it took a ``StarEntailment`` (the object takes one, as SHACL does)."""
    g = StarGraph()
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
        assert StarEntailment(OWL_RL, cache=good).cache == good


def test_defaults():
    options = StarEntailment()
    assert (options.regimes, options.engine, options.timeout, options.cache) == (frozenset(), "hermit", None, "auto")
    loader = lambda iri: None  # noqa: E731
    kept = StarEntailment(ENTAILMENT.RDFS, ont_graph=[], imports_loader=loader, ignore_imports=True)
    assert kept.imports_loader is loader and kept.ignore_imports is True and kept.ont_graph == []


# ---- (b) the "(check)" claims of the design document, as today's behaviour ----------------------------------------------

def _importing(imports_loader=None, follow_imports=False) -> StarGraph:
    g = StarGraph(imports_loader=imports_loader, follow_imports=follow_imports)
    g.add((n("root"), RDF_TYPE, ONTOLOGY))
    g.add((n("root"), IMPORTS, n("lib")))
    g.add((n("a"), n("parent"), n("b")))
    return g


RULES = f"PREFIX ex: <{EX}>\nRULE {{ ?x ex:anc ?y }} WHERE {{ ?x ex:parent ?y }}"


def test_srl_without_a_regime_reads_the_data_graphs_owl_imports_only_when_the_graph_follows_them():
    """#226: the data graph's imports are the graph's own (``follow_imports``, its loader); the object's settings do not reach them."""
    calls = []

    def graph_loader(iri):
        calls.append(iri)

    inferred = StarRuleSet(RULES).apply_rules(_importing(graph_loader), entailment=None)
    assert (n("a"), n("anc"), n("b")) in set(inferred.triples()) and calls == []  # the graph does not follow: nothing is read
    with pytest.raises(ExecutionError) as caught:
        StarRuleSet(RULES).apply_rules(_importing(graph_loader, follow_imports=True), entailment=None)
    assert caught.value.kind == "import" and caught.value.unresolved == (n("lib"),)
    assert calls == [n("lib")]
    with pytest.raises(ExecutionError):  # the object's ignore_imports does not skip the data graph's imports
        StarRuleSet(RULES).apply_rules(_importing(graph_loader, follow_imports=True), entailment=StarEntailment(None, ignore_imports=True))
    with pytest.raises(ExecutionError):  # nor does its follow_imports=False
        StarRuleSet(RULES).apply_rules(_importing(graph_loader, follow_imports=True), entailment=StarEntailment(None, follow_imports=False))


def test_srl_reads_the_data_imports_with_the_graphs_loader_not_the_rule_sets():
    """#226: the loader of the object serves the rule text's ``IMPORTS`` and the ontology's imports; the data graph's imports use the graph's own."""
    graph_calls: list = []
    rule_set_calls: list = []

    def graph_loader(iri):
        graph_calls.append(iri)
        lib = StarGraph()
        lib.add((iri, RDF_TYPE, ONTOLOGY))
        return lib

    def rule_set_loader(iri):
        rule_set_calls.append(iri)
        lib = StarGraph()
        lib.add((iri, RDF_TYPE, ONTOLOGY))
        return lib

    rules = StarRuleSet(RULES, entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=rule_set_loader))
    rules.apply_rules(_importing(graph_loader, follow_imports=True))
    assert graph_calls == [n("lib")] and rule_set_calls == []
    with pytest.raises(ExecutionError) as caught:  # a loader on neither the graph nor ... the graph has none: the object's is not its fallback
        rules.apply_rules(_importing(follow_imports=True))
    assert caught.value.kind == "import" and caught.value.unresolved == (n("lib"),)
    StarRuleSet(RULES, entailment=ENTAILMENT.RDFS).apply_rules(_importing())  # a graph that does not follow needs no loader


def _ont_with_unresolvable_import() -> StarGraph:
    ont = StarGraph()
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

    g = StarGraph()
    g.add((n("rex"), RDF_TYPE, n("Dog")))
    ont = _ont_with_unresolvable_import()
    with pytest.raises(ExecutionError) as caught:
        g.infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, imports_loader=loader))
    assert caught.value.kind == "import" and caught.value.unresolved == (n("missing"),)
    for regime in (ENTAILMENT.RDFS, OWL_RL):
        with pytest.raises(ExecutionError):
            g.query("SELECT ?c WHERE { <%srex> a ?c }" % EX, entailment=StarEntailment(regime, ont_graph=ont, imports_loader=loader))
    assert set(calls) == {n("missing")}
    inferred = g.infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, ignore_imports=True))
    assert (n("rex"), RDF_TYPE, n("Animal")) in set(inferred.triples())


def test_clear_entailment_cache_discards_the_copies_of_every_object_for_this_store_only():
    g, other = StarGraph(), StarGraph()
    for graph in (g, other):
        graph.add((n("rex"), RDF_TYPE, n("Dog")))
    mine, rdfs = StarEntailment(OWL_RL), StarEntailment(ENTAILMENT.RDFS)
    views = [mine.view(g), mine.view(other), rdfs.view(g), rdfs.view(other)]
    g.clear_entailment_cache()
    assert mine.view(other) is views[1] and rdfs.view(other) is views[3]  # the other store's copies stay
    assert mine.view(g) is not views[0] and rdfs.view(g) is not views[2]
