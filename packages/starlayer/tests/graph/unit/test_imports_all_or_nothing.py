"""One imports contract (entailment and imports unification, stage 3): one ``imports_loader`` that is called with a ``NamedNode`` and, when it
declares ``kind``, told ``"graph"`` or ``"rules"``; every kind of import of a call is gathered and resolved before any reasoning, and
the call raises once, naming every unresolved IRI; ``ignore_imports=True`` skips every kind."""

from __future__ import annotations

import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import ENTAILMENT, StarEntailment, StarLayerGraph
from starlayer.graph.imports import ImportProblems, graph_imports
from starlayer.shacl import StarShaclProcessor, validate
from starlayer.sparql import srl
from starlayer.sparql.srl import StarRuleSet
from starlayer.sparql.star_query import StarQuery

EX = "http://example.org/"
OWL = "http://www.w3.org/2002/07/owl#"
RDF_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
RDFS_SUBCLASS = ox.NamedNode("http://www.w3.org/2000/01/rdf-schema#subClassOf")
IMPORTS = ox.NamedNode(OWL + "imports")
ONTOLOGY = ox.NamedNode(OWL + "Ontology")


def n(local: str) -> ox.NamedNode:
    return ox.NamedNode(EX + local)


def importing(root: str, *iris: ox.NamedNode, **kw) -> StarLayerGraph:
    g = StarLayerGraph(**kw)
    g.add((n(root), RDF_TYPE, ONTOLOGY))
    for iri in iris:
        g.add((n(root), IMPORTS, iri))
    return g


def ontology(iri: ox.NamedNode, *more: tuple) -> StarLayerGraph:
    g = StarLayerGraph()
    g.add((iri, RDF_TYPE, ONTOLOGY))
    for t in more:
        g.add(t)
    return g


class Loader:
    """Takes only the IRI, as every loader did before ``kind``."""

    def __init__(self, graphs: dict | None = None) -> None:
        self.graphs = graphs or {}
        self.calls: list = []

    def __call__(self, iri):
        self.calls.append(iri)
        return self.graphs.get(iri)


# ---- all or nothing -------------------------------------------------------------------------------------------------------

def test_one_call_with_three_kinds_unresolved_gives_one_error_listing_all():
    data = importing("data", n("data-import"))
    shapes = importing("shapes", n("shapes-import"))
    ont = importing("ont", n("ont-import"))
    with pytest.raises(ExecutionError) as caught:
        validate(data, shapes, entailment=StarEntailment(ont_graph=ont))
    assert caught.value.kind == "import"
    assert caught.value.unresolved == (n("data-import"), n("ont-import"), n("shapes-import"))


def test_a_loader_that_answers_only_some_leaves_the_rest_in_the_one_error():
    data = importing("data", n("data-import"))
    shapes = importing("shapes", n("shapes-import"))
    ont = importing("ont", n("ont-import"))
    loader = Loader({n("ont-import"): ontology(n("ont-import"))})
    with pytest.raises(ExecutionError) as caught:
        validate(data, shapes, entailment=StarEntailment(ont_graph=ont, imports_loader=loader))
    assert caught.value.unresolved == (n("data-import"), n("shapes-import"))


def test_a_graph_import_and_a_rules_import_are_gathered_into_one_error():
    problems = ImportProblems()
    graph_imports(importing("data", n("data-import")), None, None, collect=problems)
    ruleset = StarRuleSet(f"IMPORTS <{EX}rules-import>\nRULE {{ ?x <{EX}a> ?y }} WHERE {{ ?x <{EX}p> ?y }}")
    srl._resolve_imports(ruleset, None, location=None, check=True, collect=problems)
    with pytest.raises(ExecutionError) as caught:
        problems.raise_if_any()
    assert caught.value.kind == "import"
    assert caught.value.unresolved == (n("data-import"), n("rules-import"))


def test_infer_resolves_the_data_and_the_ontology_imports_together():
    data = importing("data", n("data-import"))
    ont = importing("ont", n("ont-import"))
    with pytest.raises(ExecutionError) as caught:
        data.infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont))
    assert caught.value.unresolved == (n("data-import"), n("ont-import"))


def test_resolution_happens_before_any_reasoning(monkeypatch):
    from starlayer.graph.entailment import cache as cache_module
    from starlayer.graph.entailment import infer as infer_module

    ran = {"delta": 0, "copies": 0}
    real_delta, real_build = infer_module._delta_for, cache_module.build_entailed_copy

    def delta(*a, **k):
        ran["delta"] += 1
        return real_delta(*a, **k)

    def build(*a, **k):
        ran["copies"] += 1
        return real_build(*a, **k)

    monkeypatch.setattr(infer_module, "_delta_for", delta)
    monkeypatch.setattr(cache_module, "build_entailed_copy", build)
    data = importing("data", n("data-import"))
    ont = importing("ont", n("ont-import"))
    with pytest.raises(ExecutionError):
        data.infer(entailment=StarEntailment(ENTAILMENT["OWL-RDF-Based"], ont_graph=ont))
    with pytest.raises(ExecutionError):
        data.query("ASK { ?s ?p ?o }", entailment=StarEntailment(ENTAILMENT["OWL-RDF-Based"], ont_graph=ont))
    with pytest.raises(ExecutionError):
        validate(data, importing("shapes", n("shapes-import")), entailment=StarEntailment(ENTAILMENT["OWL-RDF-Based"], ont_graph=ont))
    assert ran == {"delta": 0, "copies": 0}


def test_a_rule_sets_imports_are_resolved_before_the_regime_runs(monkeypatch):
    calls = []
    real = StarLayerGraph.infer

    def spy(self, *a, **k):
        calls.append(1)
        return real(self, *a, **k)

    monkeypatch.setattr(StarLayerGraph, "infer", spy)
    ruleset = StarRuleSet(f"IMPORTS <{EX}rules-import>\nRULE {{ ?x <{EX}a> ?y }} WHERE {{ ?x <{EX}p> ?y }}")
    with pytest.raises(ExecutionError):
        ruleset.infer(StarLayerGraph(), entailment=ENTAILMENT.RDFS)
    assert calls == []


# ---- ignore_imports skips every kind --------------------------------------------------------------------------------------

def test_ignore_imports_skips_every_kind():
    loader = Loader()
    data = importing("data", n("data-import"))
    shapes = importing("shapes", n("shapes-import"))
    ont = importing("ont", n("ont-import"))
    assert validate(data, shapes, entailment=StarEntailment(ont_graph=ont, ignore_imports=True, imports_loader=loader)).conforms
    assert StarShaclProcessor(shacl_graph=shapes, entailment=StarEntailment(ont_graph=ont, ignore_imports=True, imports_loader=loader)).validate(data).conforms
    data.infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, ignore_imports=True, imports_loader=loader))
    data.query("ASK { ?s ?p ?o }", entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, ignore_imports=True, imports_loader=loader))
    ruleset = StarRuleSet(f"IMPORTS <{EX}rules-import>\nRULE {{ ?x <{EX}a> ?y }} WHERE {{ ?x <{EX}p> ?y }}")
    ruleset.infer(StarLayerGraph(), entailment=StarEntailment(ignore_imports=True, imports_loader=loader))
    assert loader.calls == []


# ---- the one loader ---------------------------------------------------------------------------------------------------------

def test_a_one_argument_loader_works_and_receives_only_the_iri():
    seen = []

    def loader(iri):
        seen.append(iri)
        return ontology(iri)

    importing("root", n("a")).infer(entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=loader))
    assert seen == [n("a")]
    assert isinstance(seen[0], ox.NamedNode)


def test_a_loader_that_declares_kind_receives_graph_for_owl_imports():
    seen = []

    def loader(iri, *, kind):
        seen.append((iri, kind))
        return ontology(iri)

    importing("root", n("a")).infer(entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=loader))
    validate(importing("d", n("b")), importing("s", n("c")), entailment=StarEntailment(imports_loader=loader))
    assert sorted(seen, key=lambda t: t[0].value) == [(n("a"), "graph"), (n("b"), "graph"), (n("c"), "graph")]


def test_a_loader_with_var_keyword_receives_kind():
    seen = []

    def loader(iri, **kw):
        seen.append(kw)
        return ontology(iri)

    importing("root", n("a")).infer(entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=loader))
    assert seen == [{"kind": "graph"}]


def test_one_loader_serves_both_kinds_by_the_kind_it_is_told():
    docs = f"PREFIX ex: <{EX}>\nRULE {{ ?x ex:b ?y }} WHERE {{ ?x ex:p ?y }}"

    def loader(iri, *, kind):
        return docs if kind == "rules" else ontology(iri)

    importing("root", n("a")).infer(entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=loader))
    resolved = srl.resolve_imports(StarRuleSet(f"IMPORTS <{EX}r>\n"), loader)
    assert len(resolved.rules) == 1


def test_a_loader_that_returns_the_wrong_kind_gets_the_named_error():
    def returns_text(iri):
        return "RULE { ?x ?p ?y } WHERE { ?x ?p ?y }"

    with pytest.raises(ExecutionError) as caught:
        importing("root", n("a")).infer(entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=returns_text))
    assert caught.value.kind == "import"
    assert "expected a graph or None for a graph import" in str(caught.value)

    def returns_graph(iri):
        return StarLayerGraph()

    with pytest.raises(ExecutionError) as caught:
        srl.resolve_imports(StarRuleSet(f"IMPORTS <{EX}r>\n"), returns_graph)
    assert "expected rule-set text or a StarRuleSet (or None) for a rules import" in str(caught.value)


# ---- ont_graph imports ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("regime", [ENTAILMENT.RDFS, ENTAILMENT["OWL-RDF-Based"]])
def test_an_ont_graphs_imports_are_resolved_for_infer_and_query(regime):
    schema = ontology(n("schema"), (n("Dog"), RDFS_SUBCLASS, n("Animal")))
    loader = Loader({n("schema"): schema})
    ont = importing("ont", n("schema"))
    data = StarLayerGraph()
    data.add((n("rex"), RDF_TYPE, n("Dog")))
    inferred = data.infer(entailment=StarEntailment(regime, ont_graph=ont, imports_loader=loader))
    assert (n("rex"), RDF_TYPE, n("Animal")) in inferred
    assert loader.calls == [n("schema")]
    answer = data.query(f"ASK {{ <{EX}rex> a <{EX}Animal> }}", entailment=StarEntailment(regime, ont_graph=ont, imports_loader=loader))
    assert answer.askAnswer is True


def test_an_ont_graphs_unresolved_import_is_an_error_for_infer_and_query():
    data = StarLayerGraph()
    ont = importing("ont", n("schema"))
    for call in (lambda: data.infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)), lambda: data.query("ASK { ?s ?p ?o }", entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont))):
        with pytest.raises(ExecutionError) as caught:
            call()
        assert caught.value.unresolved == (n("schema"),)


def test_an_ont_graph_given_as_triples_has_its_imports_resolved_too():
    triples = [(n("ont"), IMPORTS, n("schema"))]
    with pytest.raises(ExecutionError) as caught:
        StarLayerGraph().infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=triples))
    assert caught.value.unresolved == (n("schema"),)


def test_the_ont_graph_uses_its_own_loader_then_the_data_graphs():
    schema = ontology(n("schema"))
    own, data_loader = Loader({n("schema"): schema}), Loader({n("schema"): schema})
    data = StarLayerGraph(imports_loader=data_loader)
    data.infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=importing("ont", n("schema"), imports_loader=own)))
    assert own.calls == [n("schema")] and data_loader.calls == []
    data.infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=importing("ont", n("schema"))))
    assert data_loader.calls == [n("schema")]


# ---- precedence: the call's, the object's, the graph's ----------------------------------------------------------------------

def _loaders():
    schema = ontology(n("schema"))
    return [Loader({n("schema"): schema}) for _ in range(3)]


def test_the_call_beats_the_graph_for_a_graph_query():
    call, graph = _loaders()[:2]
    data = importing("root", n("schema"), imports_loader=graph)
    data.query("ASK { ?s ?p ?o }", entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=call))
    assert call.calls == [n("schema")] and graph.calls == []


def test_a_star_query_loader_beats_the_graph_and_a_call_beats_the_star_query():
    call, bound, graph = _loaders()
    data = importing("root", n("schema"), imports_loader=graph)
    query = StarQuery("ASK { ?s ?p ?o }", entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=bound))
    query.run(data)
    assert bound.calls == [n("schema")] and graph.calls == []
    data2 = importing("root", n("schema"), imports_loader=graph)
    query.run(data2, entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=call))
    assert call.calls == [n("schema")] and graph.calls == []


def test_a_processor_loader_beats_the_graph_and_a_call_beats_the_processor():
    call, bound, graph = _loaders()
    shapes = importing("shapes", n("schema"), imports_loader=graph)
    data = StarLayerGraph()
    StarShaclProcessor(shacl_graph=shapes, entailment=StarEntailment(imports_loader=bound)).validate(data)
    assert bound.calls == [n("schema")] and graph.calls == []
    shapes2 = importing("shapes", n("schema"), imports_loader=graph)
    StarShaclProcessor(shacl_graph=shapes2, entailment=StarEntailment(imports_loader=bound)).validate(data, entailment=StarEntailment(imports_loader=call))
    assert call.calls == [n("schema")] and graph.calls == []


def test_a_rule_sets_bound_loader_is_used_and_a_calls_beats_it():
    docs = f"PREFIX ex: <{EX}>\nRULE {{ ?x ex:b ?y }} WHERE {{ ?x ex:p ?y }}"
    seen = []
    ruleset = StarRuleSet(f"IMPORTS <{EX}r>\n", entailment=StarEntailment(imports_loader=lambda iri: seen.append("bound") or docs, ignore_imports=True))
    ruleset.infer(StarLayerGraph(), entailment=StarEntailment(ignore_imports=False, imports_loader=lambda iri: seen.append("call") or docs))
    assert seen == ["call"]  # a call's object replaces the bound one as a whole: the bound loader is not asked
    ruleset.infer(StarLayerGraph(), entailment=StarEntailment(ignore_imports=False, imports_loader=ruleset.entailment.imports_loader))
    assert seen == ["call", "bound"]
