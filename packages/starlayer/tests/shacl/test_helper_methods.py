"""The helper functions that read a shapes graph are also methods of StarShacl and give what the function gives on the bound graph."""

import pyoxigraph as ox

from starlayer import shacl
from starlayer.graph import StarGraph
from starlayer.shacl import StarShacl

TURTLE = """@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:A a sh:NodeShape ; sh:targetClass ex:P ; sh:property ex:B . ex:B sh:path ex:n ; sh:minCount 1 . ex:ada rdfs:label "Ada" ."""
A = ox.NamedNode("http://e/A")
ADA = ox.NamedNode("http://e/ada")


def processor():
    graph = StarGraph().parse(data=TURTLE, format="turtle")
    return graph, StarShacl(graph)


def test_shape_reading_methods_match_the_functions():
    graph, sh = processor()
    assert sh.referenced_shapes(A) == shacl.referenced_shapes(A, shacl_graph=graph)
    assert sh.rule_dependencies([A]) == shacl.rule_dependencies([A], shacl_graph=graph)
    assert sh.shapes_graph_members(ox.NamedNode("http://e/G")) == shacl.shapes_graph_members(ox.NamedNode("http://e/G"), shacl_graph=graph)
    assert len(sh.infer_types()) == len(shacl.infer_types(shacl_graph=graph))
    assert set(sh.explain_types().reasons) == set(shacl.explain_types(shacl_graph=graph).reasons)


def test_meta_methods_match_the_functions():
    graph, sh = processor()
    assert sh.meta_validate().conforms is shacl.meta_validate(shacl_graph=graph).conforms is True
    assert sh.meta_scope().full == shacl.meta_scope(shacl_graph=graph).full


def test_label_and_expression_methods_match_the_functions():
    graph, sh = processor()
    assert sh.node_label(ADA, data_graph=graph) == shacl.node_label(ADA, shacl_graph=graph, data_graph=graph)
    assert sh.node_labels([ADA]) == shacl.node_labels([ADA], shacl_graph=graph)
    assert sh.evaluate_expression(ox.Literal("x"), data_graph=graph) == shacl.evaluate_expression(ox.Literal("x"), shacl_graph=graph, data_graph=graph)
