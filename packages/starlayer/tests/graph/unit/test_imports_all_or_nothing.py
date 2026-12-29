"""One imports contract (entailment and imports unification, stage 3; the data graph's part changed in #226: its imports are read only when its
own ``follow_imports`` is true, with its own loader, and ``StarEntailment`` loads the ontology's): one ``imports_loader`` that is called with a ``NamedNode`` and, when it
declares ``kind``, told ``"graph"`` or ``"rules"``; every kind of import of a call is gathered and resolved before any reasoning, and
the call raises once, naming every unresolved IRI; an owner with ``follow_imports=False`` skips its kind (#226: the data graph, the ontology, the
shapes graph and a rule set's ``IMPORTS`` each have their own switch and their own loader)."""

from __future__ import annotations

from tests.support.loaders import as_test_loader
import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import ENTAILMENT, StarEntailment, StarGraph
from starlayer.graph.imports import ImportProblems, graph_imports
from starlayer.shacl import StarShacl, validate
from starlayer.sparql import srl
from starlayer.sparql.srl import StarRules
from starlayer.sparql.star_query import StarQuery
from tests.support.entailment import entail

EX = "http://example.org/"
OWL = "http://www.w3.org/2002/07/owl#"
RDF_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
RDFS_SUBCLASS = ox.NamedNode("http://www.w3.org/2000/01/rdf-schema#subClassOf")
IMPORTS = ox.NamedNode(OWL + "imports")
ONTOLOGY = ox.NamedNode(OWL + "Ontology")


def n(local: str) -> ox.NamedNode:
    return ox.NamedNode(EX + local)


def importing(root: str, *iris: ox.NamedNode, **kw) -> StarGraph:
    g = StarGraph(**kw)
    g.add((n(root), RDF_TYPE, ONTOLOGY))
    for iri in iris:
        g.add((n(root), IMPORTS, iri))
    return g


def ontology(iri: ox.NamedNode, *more: tuple) -> StarGraph:
    g = StarGraph()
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
    data = importing("data", n("data-import"), follow_imports=True)
    shapes = importing("shapes", n("shapes-import"))
    ont = importing("ont", n("ont-import"))
    with pytest.raises(ExecutionError) as caught:
        validate(data_graph=data, shacl_graph=shapes, entailment=StarEntailment(ont_graph=ont))
    assert caught.value.kind == "import"
    assert caught.value.unresolved == (n("data-import"), n("ont-import"), n("shapes-import"))


def test_a_loader_that_answers_only_some_leaves_the_rest_in_the_one_error():
    data = importing("data", n("data-import"), follow_imports=True)
    shapes = importing("shapes", n("shapes-import"))
    ont = importing("ont", n("ont-import"))
    loader = Loader({n("ont-import"): ontology(n("ont-import"))})
    with pytest.raises(ExecutionError) as caught:
        validate(data_graph=data, shacl_graph=shapes, entailment=StarEntailment(ont_graph=ont, imports_loader=as_test_loader(loader)))
    assert caught.value.unresolved == (n("data-import"), n("shapes-import"))


def test_a_graph_import_and_a_rules_import_are_gathered_into_one_error():
    problems = ImportProblems()
    graph_imports(importing("data", n("data-import")), None, collect=problems)
    ruleset = StarRules(f"IMPORTS <{EX}rules-import>\nRULE {{ ?x <{EX}a> ?y }} WHERE {{ ?x <{EX}p> ?y }}")
    srl._resolve_imports(ruleset, None, location=None, check=True, collect=problems)
    with pytest.raises(ExecutionError) as caught:
        problems.raise_if_any()
    assert caught.value.kind == "import"
    assert caught.value.unresolved == (n("data-import"), n("rules-import"))


def test_infer_resolves_the_data_and_the_ontology_imports_together():
    data = importing("data", n("data-import"), follow_imports=True)
    ont = importing("ont", n("ont-import"))
    with pytest.raises(ExecutionError) as caught:
        entail(data, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)).infer()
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
        entail(data, StarEntailment(ENTAILMENT["OWL-RDF-Based"], ont_graph=ont)).infer()
    with pytest.raises(ExecutionError):
        entail(data, StarEntailment(ENTAILMENT["OWL-RDF-Based"], ont_graph=ont)).query("ASK { ?s ?p ?o }")
    with pytest.raises(ExecutionError):
        validate(data_graph=data, shacl_graph=importing("shapes", n("shapes-import")), entailment=StarEntailment(ENTAILMENT["OWL-RDF-Based"], ont_graph=ont))
    assert ran == {"delta": 0, "copies": 0}


def test_a_rule_sets_imports_are_resolved_before_the_regime_runs(monkeypatch):
    calls = []
    real = StarGraph.infer

    def spy(self, *a, **k):
        calls.append(1)
        return real(self, *a, **k)

    monkeypatch.setattr(StarGraph, "infer", spy)
    ruleset = StarRules(f"IMPORTS <{EX}rules-import>\nRULE {{ ?x <{EX}a> ?y }} WHERE {{ ?x <{EX}p> ?y }}")
    with pytest.raises(ExecutionError):
        ruleset.entailment = ENTAILMENT.RDFS
        ruleset.apply_srl_rules(StarGraph())
    assert calls == []


# ---- follow_imports=False skips each owner's kind --------------------------------------------------------------------------

def test_follow_imports_false_skips_every_kind_each_by_its_owner():
    loader = Loader()
    data = importing("data", n("data-import"), imports_loader=as_test_loader(loader))  # follow_imports is False by default
    shapes = importing("shapes", n("shapes-import"))
    ont = importing("ont", n("ont-import"))
    skip_ontology = StarEntailment(ont_graph=ont, follow_imports=False, imports_loader=as_test_loader(loader))
    assert validate(data_graph=data, shacl_graph=shapes, follow_imports=False, entailment=skip_ontology, imports_loader=as_test_loader(loader)).conforms
    assert StarShacl(source=shapes, follow_imports=False, entailment=skip_ontology, imports_loader=as_test_loader(loader)).validate(data).conforms
    entail(data, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, follow_imports=False, imports_loader=as_test_loader(loader))).infer()
    entail(data, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, follow_imports=False, imports_loader=as_test_loader(loader))).query("ASK { ?s ?p ?o }")
    ruleset = StarRules(f"IMPORTS <{EX}rules-import>\nRULE {{ ?x <{EX}a> ?y }} WHERE {{ ?x <{EX}p> ?y }}", follow_imports=False, imports_loader=as_test_loader(loader))
    ruleset.apply_srl_rules(StarGraph())
    assert loader.calls == []


# ---- the one loader ---------------------------------------------------------------------------------------------------------

def test_a_one_argument_loader_works_and_receives_only_the_iri():
    seen = []

    def loader(iri):
        seen.append(iri)
        return ontology(iri)

    entail(StarGraph(), StarEntailment(ENTAILMENT.RDFS, ont_graph=importing("root", n("a")), imports_loader=as_test_loader(loader))).infer()
    assert seen == [n("a")]
    assert isinstance(seen[0], ox.NamedNode)


def test_a_loader_that_declares_kind_receives_graph_for_owl_imports():
    seen = []

    def loader(iri, *, kind):
        seen.append((iri, kind))
        return ontology(iri)

    entail(StarGraph(), StarEntailment(ENTAILMENT.RDFS, ont_graph=importing("root", n("a")), imports_loader=as_test_loader(loader))).infer()
    validate(data_graph=importing("d", n("b"), follow_imports=True, imports_loader=as_test_loader(loader)), shacl_graph=importing("s", n("c")), imports_loader=as_test_loader(loader))
    assert sorted(seen, key=lambda t: t[0].value) == [(n("a"), "graph"), (n("b"), "graph"), (n("c"), "graph")]


def test_a_loader_with_var_keyword_receives_kind():
    seen = []

    def loader(iri, **kw):
        seen.append(kw)
        return ontology(iri)

    entail(StarGraph(), StarEntailment(ENTAILMENT.RDFS, ont_graph=importing("root", n("a")), imports_loader=as_test_loader(loader))).infer()
    assert seen == [{"kind": "graph"}]


def test_one_loader_serves_both_kinds_by_the_kind_it_is_told():
    docs = f"PREFIX ex: <{EX}>\nRULE {{ ?x ex:b ?y }} WHERE {{ ?x ex:p ?y }}"

    def loader(iri, *, kind):
        return docs if kind == "rules" else ontology(iri)

    entail(StarGraph(), StarEntailment(ENTAILMENT.RDFS, ont_graph=importing("root", n("a")), imports_loader=as_test_loader(loader))).infer()
    resolved = srl.resolve_imports(StarRules(f"IMPORTS <{EX}r>\n"), as_test_loader(loader))
    assert len(resolved.rules) == 1


def test_an_ont_graphs_unresolved_import_is_an_error_for_infer_and_query():
    data = StarGraph()
    ont = importing("ont", n("schema"))
    for call in (lambda: entail(data, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)).infer(), lambda: entail(data, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)).query("ASK { ?s ?p ?o }")):
        with pytest.raises(ExecutionError) as caught:
            call()
        assert caught.value.unresolved == (n("schema"),)


def test_an_ont_graph_given_as_triples_has_its_imports_resolved_too():
    triples = [(n("ont"), IMPORTS, n("schema"))]
    with pytest.raises(ExecutionError) as caught:
        entail(StarGraph(), StarEntailment(ENTAILMENT.RDFS, ont_graph=triples)).infer()
    assert caught.value.unresolved == (n("schema"),)


def test_the_ontologys_imports_use_the_entailments_loader_only():
    schema = ontology(n("schema"))
    own, data_loader, entailment_loader = (Loader({n("schema"): schema}) for _ in range(3))
    data = StarGraph(imports_loader=as_test_loader(data_loader))
    ont = importing("ont", n("schema"), imports_loader=as_test_loader(own))
    entail(data, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, imports_loader=as_test_loader(entailment_loader))).infer()
    assert entailment_loader.calls == [n("schema")] and own.calls == [] and data_loader.calls == []
    with pytest.raises(ExecutionError):  # no fallback to the ontology graph's or the data graph's loader
        entail(data, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)).infer()


# ---- precedence: the call's, the object's, the graph's ----------------------------------------------------------------------

def _loaders():
    schema = ontology(n("schema"))
    return [Loader({n("schema"): schema}) for _ in range(3)]


def test_the_data_graph_keeps_its_own_loader_whatever_the_entailment_gives():
    call, graph = _loaders()[:2]
    data = importing("root", n("schema"), imports_loader=as_test_loader(graph), follow_imports=True)
    ont = importing("ont", n("schema"))
    entail(data, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, imports_loader=as_test_loader(call))).query("ASK { ?s ?p ?o }")
    assert graph.calls == [n("schema")] and call.calls == [n("schema")]  # the data graph's import by the graph's, the ontology's by the object's


def test_a_star_query_loader_serves_the_ontology_and_a_call_beats_the_star_query():
    call, bound, graph = _loaders()
    data = importing("root", n("schema"), imports_loader=as_test_loader(graph), follow_imports=True)
    ont = importing("ont", n("schema"))
    query = StarQuery("ASK { ?s ?p ?o }", entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, imports_loader=as_test_loader(bound)))
    query.query(data)
    assert bound.calls == [n("schema")] and graph.calls == [n("schema")]
    query.entailment = StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, imports_loader=as_test_loader(call))
    query.query(data)
    assert call.calls == [n("schema")] and bound.calls == [n("schema")] and graph.calls == [n("schema")]  # the graph's document is kept


def test_a_processor_loader_serves_the_shapes_and_a_call_beats_the_processor_and_no_other_loader_stands_in():
    call, bound, graph = _loaders()
    entailment_loader = _loaders()[0]
    shapes = importing("shapes", n("schema"), imports_loader=as_test_loader(graph))  # the shapes graph's own loader is not read
    data = StarGraph()
    StarShacl(source=shapes, imports_loader=as_test_loader(bound), entailment=StarEntailment(imports_loader=as_test_loader(entailment_loader))).validate(data)
    assert bound.calls == [n("schema")] and graph.calls == [] and entailment_loader.calls == []
    shapes2 = importing("shapes", n("schema"), imports_loader=as_test_loader(graph))
    processor = StarShacl(source=shapes2, imports_loader=as_test_loader(bound))
    before = len(bound.calls)
    processor.imports_loader = as_test_loader(call)
    processor.validate(data)
    assert call.calls == [n("schema")] and graph.calls == [] and len(bound.calls) == before  # the call's loader, for that call only
    with pytest.raises(ExecutionError):  # neither the entailment's nor the data graph's loader serves the shapes graph
        StarShacl(source=importing("shapes", n("schema")), entailment=StarEntailment(imports_loader=as_test_loader(entailment_loader))).validate(StarGraph(imports_loader=as_test_loader(entailment_loader)))
    assert entailment_loader.calls == []


def test_a_rule_sets_own_loader_is_used_and_a_copy_can_have_another():
    docs = f"PREFIX ex: <{EX}>\nRULE {{ ?x ex:b ?y }} WHERE {{ ?x ex:p ?y }}"
    seen = []
    ruleset = StarRules(f"IMPORTS <{EX}r>\n", imports_loader=as_test_loader(lambda iri: seen.append("bound") or docs), follow_imports=False)
    ruleset.apply_srl_rules(StarGraph())  # follow_imports=False: the IMPORTS are ignored, nothing is asked
    assert seen == []
    ruleset.copy(imports_loader=as_test_loader(lambda iri: seen.append("copy") or docs), follow_imports=True).apply_srl_rules(StarGraph())
    assert seen == ["copy"]  # a copy with another loader: the loader is the rule set's own
    ruleset.follow_imports = True
    ruleset.apply_srl_rules(StarGraph())
    assert seen == ["copy", "bound"]  # the original kept its loader
    ruleset.follow_imports = True
    seen.clear()
    ruleset.entailment = StarEntailment(imports_loader=as_test_loader(lambda iri: seen.append("entailment") or docs))
    ruleset.apply_srl_rules(StarGraph())
    assert seen == []  # the rule set's own loader kept its document; the entailment object's loader never serves a rule set's IMPORTS
