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
    assert set(sh.infer_shacl_types().reasons) == set(shacl.infer_shacl_types(shacl_graph=graph).reasons)


def test_meta_methods_match_the_functions():
    graph, sh = processor()
    assert sh.meta_validate().conforms is shacl.meta_validate(shacl_graph=graph).conforms is True
    assert sh.meta_validate().scope == shacl.meta_validate(shacl_graph=graph).scope


def test_label_and_expression_methods_match_the_functions():
    graph, sh = processor()
    assert sh.node_labels([ADA]) == shacl.node_labels([ADA], shacl_graph=graph)
    assert sh.evaluate_expression(ox.Literal("x"), data_graph=graph) == shacl.evaluate_expression(ox.Literal("x"), shacl_graph=graph, data_graph=graph)


def test_path_values_method_reads_the_data_under_the_processor_entailment():
    from starlayer.graph.entailment import ENTAILMENT

    data = StarGraph().parse(data="@prefix ex: <http://e/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . ex:a ex:knows ex:b . ex:knows rdfs:subPropertyOf ex:linked .", format="turtle")
    shapes = StarGraph().parse(data="@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . ex:S a sh:NodeShape ; sh:property [ sh:path ex:linked ] .", format="turtle")
    a, linked, b = ox.NamedNode("http://e/a"), ox.NamedNode("http://e/linked"), ox.NamedNode("http://e/b")
    assert StarShacl(shapes).path_values(a, linked, data_graph=data) == frozenset()
    assert StarShacl(shapes, entailment=ENTAILMENT.RDFS).path_values(a, linked, data_graph=data) == frozenset({b})
    assert shacl.path_values(a, linked, data_graph=data, entailment=ENTAILMENT.RDFS) == frozenset({b})


def test_evaluate_expression_method_reads_the_data_under_the_processor_entailment():
    from starlayer.graph.entailment import ENTAILMENT

    data = StarGraph().parse(data="@prefix ex: <http://e/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . ex:a ex:knows ex:b . ex:knows rdfs:subPropertyOf ex:linked .", format="turtle")
    shapes = StarGraph().parse(data="@prefix ex: <http://e/> . @prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> . ex:X ex:expr [ shnex:pathValues ex:linked ] .", format="turtle")
    expression = next(shapes.objects(ox.NamedNode("http://e/X"), ox.NamedNode("http://e/expr")))
    a, b = ox.NamedNode("http://e/a"), ox.NamedNode("http://e/b")
    assert StarShacl(shapes).evaluate_expression(expression, a, data_graph=data) == []
    assert StarShacl(shapes, entailment=ENTAILMENT.RDFS).evaluate_expression(expression, a, data_graph=data) == [b]
    assert shacl.evaluate_expression(expression, a, shacl_graph=shapes, data_graph=data, entailment=ENTAILMENT.RDFS) == [b]


def test_node_labels_method_reads_the_data_under_the_processor_entailment():
    from starlayer.graph.entailment import ENTAILMENT

    data = StarGraph().parse(data='@prefix ex: <http://e/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . ex:a ex:nm "Ada" . ex:nm rdfs:subPropertyOf rdfs:label .', format="turtle")
    shapes = StarGraph().parse(data="@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . ex:S a sh:NodeShape .", format="turtle")
    a = ox.NamedNode("http://e/a")
    assert str(StarShacl(shapes).node_labels([a], data_graph=data)[a].value) == "a"
    assert str(StarShacl(shapes, entailment=ENTAILMENT.RDFS).node_labels([a], data_graph=data)[a].value) == "Ada"
    assert str(shacl.node_labels([a], shacl_graph=shapes, data_graph=data, entailment=ENTAILMENT.RDFS)[a].value) == "Ada"


def test_node_labels_takes_one_node_or_an_iterable_of_nodes():
    graph, sh = processor()
    assert sh.node_labels(ADA) == sh.node_labels([ADA]) == {ADA: sh.node_labels([ADA])[ADA]}
    assert shacl.node_labels(ADA, shacl_graph=graph) == shacl.node_labels([ADA], shacl_graph=graph)
    assert list(sh.node_labels("http://e/ada")) == ["http://e/ada"]  # a node given as text is one node, keyed as given
