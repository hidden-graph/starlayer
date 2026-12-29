"""The graph arguments of the module-level SHACL functions are keyword-only: a graph passed by position is a ``TypeError`` that names the parameter,
and the keyword form works."""

from __future__ import annotations

import pyoxigraph as ox
import pytest

import starlayer.shacl as sh
from starlayer.graph import StarGraph

P = "@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . "
SHAPES = P + "ex:S a sh:NodeShape ; sh:targetClass ex:C ; sh:property [ sh:path ex:p ; sh:minCount 1 ] ."
DATA = P + "ex:a a ex:C ; ex:p 1 ."
RULES = P + "ex:R a sh:NodeShape ; sh:targetClass ex:C ; sh:rule [ a sh:TripleRule ; sh:subject [ <http://www.w3.org/ns/shacl-node-expr#var> 'focusNode' ] ; sh:predicate ex:m ; sh:object 1 ] ."
A = ox.NamedNode("http://e/a")
PS = ox.BlankNode("ps")


def g(text):
    return StarGraph().parse(data=text, format="turtle")


def shapes_with_property():
    s = g(P + "ex:S a sh:NodeShape ; sh:targetClass ex:C ; sh:property ex:PS . ex:PS sh:path ex:p ; sh:minCount 1 .")
    return s, ox.NamedNode("http://e/PS")


def test_group_one_functions_take_only_keywords():
    data, shapes = g(DATA), g(SHAPES)
    assert sh.validate(data_graph=data, shacl_graph=shapes).conforms
    assert sh.apply_shacl_rules(data_graph=data, shacl_graph=g(RULES)) is not None
    assert sh.evaluate(data_graph=data, shacl_graph=shapes) is not None
    assert sh.extract_subgraph(data_graph=data, shacl_graph=shapes) is not None
    assert sh.validate_each(dataset=_dataset(), shacl_graph=shapes)
    for call, name in [
        (lambda: sh.validate(data, shapes), "validate"),
        (lambda: sh.validate(data), "validate"),
        (lambda: sh.apply_shacl_rules(data, g(RULES)), "apply_shacl_rules"),
        (lambda: sh.evaluate(data, shapes), "evaluate"),
        (lambda: sh.extract_subgraph(data, shapes), "extract_subgraph"),
        (lambda: sh.validate_each(_dataset(), shapes), "validate_each"),
    ]:
        with pytest.raises(TypeError, match=name):
            call()


def _dataset():
    from starlayer.graph import StarDataset

    d = StarDataset()
    d.graph(ox.NamedNode("http://e/g")).parse(data=DATA, format="turtle")
    return d


def test_the_error_names_the_missing_parameter():
    with pytest.raises(TypeError, match="positional"):
        sh.validate(g(DATA), g(SHAPES))


def test_group_two_helpers_take_their_graphs_as_keywords():
    shapes, ps = shapes_with_property()
    data = g(DATA)
    assert sh.candidate_values(ps, shapes_graph=shapes, data_graph=data) is not None
    assert sh.check_value(ps, A, ox.Literal("1", datatype=ox.NamedNode("http://www.w3.org/2001/XMLSchema#integer")), shapes_graph=shapes, data_graph=data) is not None
    assert sh.node_label(A, shapes_graph=shapes, data_graph=data) is not None
    assert A in sh.node_labels([A], shapes_graph=shapes, data_graph=data)
    assert isinstance(sh.path_values(A, ox.NamedNode("http://e/p"), data_graph=data), frozenset)
    assert sh.evaluate_expression(ox.Literal("1"), A, shapes_graph=shapes, data_graph=data) is not None
    for call, name in [
        (lambda: sh.candidate_values(shapes, ps, data), "candidate_values"),
        (lambda: sh.check_value(shapes, ps, A, ox.Literal("1"), data), "check_value"),
        (lambda: sh.node_label(shapes, A, data), "node_label"),
        (lambda: sh.node_labels(shapes, [A], data), "node_labels"),
        (lambda: sh.path_values(data, A, ox.NamedNode("http://e/p")), "path_values"),
        (lambda: sh.evaluate_expression(shapes, data, ox.Literal("1")), "evaluate_expression"),
    ]:
        with pytest.raises(TypeError, match=name):
            call()


def test_the_processor_and_graph_first_forms_keep_one_positional_argument():
    p = sh.StarShacl(g(SHAPES))
    data = g(DATA)
    assert p.validate(data).conforms and data.validate(p).conforms


def test_target_nodes_and_target_shapes_have_always_been_keyword_only():
    data, shapes = g(DATA), g(SHAPES)
    s = ox.NamedNode("http://e/S")
    assert A in sh.target_nodes(data_graph=data, shacl_graph=shapes, shape=s)
    assert s in sh.target_shapes(data_graph=data, shacl_graph=shapes, node=A)
    with pytest.raises(TypeError, match="target_nodes"):
        sh.target_nodes(data, shapes, s)
    with pytest.raises(TypeError, match="target_shapes"):
        sh.target_shapes(data, shapes, A)
