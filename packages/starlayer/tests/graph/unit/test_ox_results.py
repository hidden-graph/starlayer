"""Every library function that takes a graph and returns one gives an ``StarGraph`` (pyoxigraph terms), whatever class went in
(a plain rdflib graph input is converted; nothing returns an rdflib graph).

Covers every library function that takes a graph and returns one (or a result holding one): SHACL ``validate`` /
``apply_rules`` / ``evaluate`` / ``extract_subgraph`` / ``derive_conforms_to`` / ``infer_shacl_types`` / ``meta_validate``, the
SQE / SRL / Manchester tree and validate functions, and the ``starontology`` getters. The results carry the prefixes of the input and those their IRIs use, not the 29 default bindings of an rdflib graph.
"""

from __future__ import annotations

import pyoxigraph as ox
import pytest
from starlayer.graph import StarDataset, StarGraph
from tests.support.datasets import dataset_of
from tests.support.entailment import entail

SHAPES = """
@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property ex:NameProp .
ex:NameProp sh:path ex:name ; sh:minCount 1 .
"""
RULES = """
@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
ex:R a sh:NodeShape ; sh:targetClass ex:Person ;
    sh:rule [ a sh:TripleRule ; sh:subject sh:this ; sh:predicate ex:kind ; sh:object ex:Human ] .
"""
DATA = """@prefix ex: <http://example.org/> .
ex:alice a ex:Person ; ex:name "Alice" .
ex:bob a ex:Person .
"""


def _load(cls, text):
    g = cls()
    g.parse(data=text, format="turtle")
    return g


def _ox(text, cls=StarGraph):
    return _load(cls, text)




def assert_ox(graph, *, max_prefixes=8):
    assert isinstance(graph, StarGraph), type(graph)
    assert len(graph.prefixes) <= max_prefixes, sorted(graph.prefixes)
    for s, p, o in graph:
        assert isinstance(s, (ox.NamedNode, ox.BlankNode, ox.Triple))
        assert isinstance(p, ox.NamedNode)
        assert isinstance(o, (ox.NamedNode, ox.BlankNode, ox.Literal, ox.Triple))


# ---------------------------------------------------------------------------------------------------------------------
# SHACL


@pytest.mark.parametrize("cls", [StarGraph, StarDataset])
def test_validate_report_graph(cls):
    from starlayer.shacl import validate

    result = validate(data_graph=_ox(DATA, cls), shacl_graph=_ox(SHAPES))
    assert result.conforms is False
    assert_ox(result.report_graph)
    assert "sh" in result.report_graph.prefixes and "ex" in result.report_graph.prefixes
    assert ox.NamedNode("http://www.w3.org/ns/shacl#ValidationReport") in set(result.report_graph.objects())


def test_validate_with_a_bare_store():
    from starlayer.shacl import validate

    store = ox.Store()
    store.load(DATA.encode(), format=ox.RdfFormat.TURTLE)
    assert_ox(validate(data_graph=store, shacl_graph=_ox(SHAPES)).report_graph)


def test_validate_leaves_the_callers_graph_alone():
    from starlayer.shacl import validate

    data = _ox(DATA)
    before = set(data)
    result = validate(data_graph=data, shacl_graph=_ox(SHAPES))
    assert set(data) == before
    assert_ox(result.report_graph)


def test_schema_validate_and_validate_each():
    from starlayer.shacl import StarShacl

    schema = StarShacl(source=_ox(SHAPES))
    assert_ox(schema.validate(data_graph=_ox(DATA)).report_graph)
    assert all(isinstance(r.report_graph, StarGraph) for r in schema.validate_each(dataset_of([_ox(DATA)])).values())


@pytest.mark.parametrize("cls", [StarGraph, StarDataset])
def test_apply_rules_inferred_and_report_graphs(cls):
    from starlayer.shacl import StarShacl, apply_shacl_rules

    for result in (
        StarShacl(source=_ox(RULES)).apply_shacl_rules(data_graph=_ox(DATA, cls)),
        apply_shacl_rules(data_graph=_ox(DATA, cls), shacl_graph=_ox(RULES)),
    ):
        assert_ox(result)
        kind = ox.NamedNode("http://example.org/kind")
        assert {t[1] for t in result} >= {kind}
    from starlayer.shacl import validate

    assert_ox(validate(data_graph=_ox(DATA, cls), shacl_graph=_ox(RULES), rules=True).report_graph)  # the check of the result is validate()


def test_evaluate_and_close_shape():
    from starlayer.shacl import StarShacl, evaluate

    shapes = _ox(SHAPES)
    assert_ox(evaluate(data_graph=_ox(DATA), shacl_graph=shapes))
    schema = StarShacl(source=shapes)
    assert_ox(schema.evaluate(_ox(DATA)))
    assert_ox(schema.close_shape(ox.NamedNode("http://example.org/PersonShape")))
    assert_ox(evaluate(data_graph=_ox(DATA), shacl_graph=_ox(SHAPES)), max_prefixes=40)


def test_extract_subgraph():
    from starlayer.shacl import extract_subgraph

    got = extract_subgraph(data_graph=_ox(DATA), shacl_graph=_ox(SHAPES))
    assert_ox(got)
    assert len(got) > 0
    assert_ox(extract_subgraph(data_graph=_ox(DATA), shacl_graph=_ox(SHAPES)), max_prefixes=40)


def test_derive_conforms_to():
    from starlayer.shacl import validate
    from starlayer.shacl.profiling.profiles import derive_conforms_to

    report = validate(data_graph=_ox(DATA.replace("ex:bob a ex:Person", "ex:bob a ex:Thing")), shacl_graph=_ox(SHAPES)).report_graph
    got = derive_conforms_to(report, data_graph="http://example.org/d", shacl_graph="http://example.org/s")
    assert_ox(got)
    old = validate(data_graph=_ox(DATA.replace("ex:bob a ex:Person", "ex:bob a ex:Thing")), shacl_graph=_ox(SHAPES)).report_graph
    assert_ox(derive_conforms_to(old, data_graph="http://example.org/d", shacl_graph="http://example.org/s"), max_prefixes=40)


def test_infer_types_and_meta_validate():
    from starlayer.shacl.meta_shapes import meta_validate
    from starlayer.shacl.shape_types import infer_shacl_types

    assert_ox(infer_shacl_types(shacl_graph=_ox(SHAPES)).graph)
    assert_ox(infer_shacl_types(shacl_graph=_ox(SHAPES)).graph, max_prefixes=40)
    outcome = meta_validate(shacl_graph=_ox(SHAPES))
    conforms = outcome.conforms
    report = outcome.report_graph
    assert isinstance(conforms, bool)
    assert_ox(report, max_prefixes=15)  # the meta shapes graph's own prefixes come along


# ---------------------------------------------------------------------------------------------------------------------
# starontology getters (no graph input: a keyword picks the class)


def test_starontology_getters_return_oxgraphs():
    from starlayer import starontology

    graph = starontology.get_ontology_graph("shacl_shacl")
    assert_ox(graph, max_prefixes=15)
    assert len(graph) > 0
    assert_ox(starontology.get_conformance_profiles(), max_prefixes=15)


def test_declared_conformance_profile_and_expr_validation_getters():
    from starlayer.shacl.profiling.profiles import declared_conformance_profile
    from starlayer.sparql import expr_validation

    assert_ox(declared_conformance_profile(), max_prefixes=15)
    assert_ox(expr_validation.shacl_graph(), max_prefixes=15)
    assert_ox(expr_validation.ontology_graph(), max_prefixes=15)


def test_ontology_graph_validates_as_data():
    """An ontology got as a StarGraph is an ordinary StarGraph: it can be the data or the shapes of a validation."""
    from starlayer import starontology
    from starlayer.shacl import validate

    shapes = starontology.get_ontology_graph("shacl_shacl")
    result = validate(data_graph=_ox(SHAPES), shacl_graph=shapes, follow_imports=False)
    assert_ox(result.report_graph, max_prefixes=20)  # the shapes graph's own prefixes come along


# ---------------------------------------------------------------------------------------------------------------------
# SQE / SRL / Manchester


def test_sqe_tree_and_validate():
    from starlayer.sparql import sparql_to_tree, validate_sparql_tree

    graph, root = sparql_to_tree("SELECT * WHERE { ?s ?p ?o }", StarGraph())
    assert_ox(graph)
    assert isinstance(root, ox.BlankNode)
    outcome = validate_sparql_tree(graph)
    ok = outcome.conforms
    report = outcome.report_graph
    assert ok is True
    assert_ox(report)
    graph, root = sparql_to_tree("SELECT * WHERE { ?s ?p ?o }", tree_graph=StarGraph())
    assert_ox(graph)
    assert isinstance(root, ox.BlankNode)
    default_graph, _ = sparql_to_tree("SELECT * WHERE { ?s ?p ?o }")
    assert isinstance(default_graph, StarGraph)  # the tree builders default to a StarGraph


def test_srl_tree_and_validate():
    from starlayer.sparql import sparql_to_tree, validate_sparql_tree

    text = "RULE { ?x <http://e/q> ?y } WHERE { ?x <http://e/p> ?y }"
    graph, root = sparql_to_tree(text, tree_graph=StarGraph())
    assert_ox(graph)
    assert isinstance(root, ox.BlankNode)
    outcome = validate_sparql_tree(graph)
    ok = outcome.conforms
    report = outcome.report_graph
    assert_ox(report)
    default_graph, _ = sparql_to_tree(text)
    assert isinstance(default_graph, StarGraph)  # the default is a StarGraph (pyoxigraph terms)
    assert_ox(validate_sparql_tree(default_graph).report_graph, max_prefixes=40)


def test_srl_infer_with_schema_returns_ox_parts():
    from starlayer.shacl.results import CheckedInferenceResult
    from starlayer.sparql.srl import StarRules

    rules = StarRules("PREFIX ex: <http://example.org/>\nRULE { ?x ex:kind ex:Human } WHERE { ?x a ex:Person }")
    inferred = rules.apply_srl_rules(_ox(DATA))
    assert_ox(inferred)
    result = rules.apply_srl_rules(_ox(DATA), shapes=_ox(SHAPES))
    assert isinstance(result, CheckedInferenceResult)
    assert_ox(result.inferred_graph)
    assert_ox(result.validation.report_graph)


MANCHESTER = "Class: <http://e/A> SubClassOf: <http://e/B>"


def test_manchester_tree_functions():
    from starlayer.starontology import manchester

    tree = manchester.manchester_to_tree(MANCHESTER, tree_graph=StarGraph())
    assert_ox(tree)
    assert "manch" in tree.prefixes
    owl = manchester.tree_to_owl(tree)
    assert_ox(owl)
    assert ox.NamedNode("http://e/A") in set(owl.subjects())
    outcome = manchester.validate_manchester_tree(tree)
    ok = outcome.conforms
    report = outcome.report_graph
    assert ok is True
    assert_ox(report, max_prefixes=10)  # the report names the shared tree: shapes too, which adds the prefix tree
    default_tree = manchester.manchester_to_tree(MANCHESTER)
    assert isinstance(default_tree, StarGraph)  # the default is a StarGraph
    assert manchester.tree_to_manchester(tree) == manchester.tree_to_manchester(default_tree)


def test_skos_validate():
    from tests.support import skos

    data = _ox("@prefix skos: <http://www.w3.org/2004/02/skos/core#> . <http://e/c> a skos:Concept ; skos:prefLabel 'c'@en .")
    ok, report, _text = skos.skos_validate(data)
    assert_ox(report, max_prefixes=10)  # a report of graphs that have names holds an activity, which adds the prefixes prov and starlayer


# ---------------------------------------------------------------------------------------------------------------------
# already StarGraph: the graph/ helpers (guard against regressions)


def test_graph_helpers_return_ox():
    from starlayer.graph import ENTAILMENT

    g = _ox(DATA)
    assert_ox(entail(g, ENTAILMENT.RDFS).infer())
    assert_ox(g.cbd(ox.NamedNode("http://example.org/alice")))
