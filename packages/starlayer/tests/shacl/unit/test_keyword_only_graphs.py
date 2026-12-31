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
    assert sh.candidate_values(ps, shacl_graph=shapes, data_graph=data) is not None
    assert sh.check_value(ps, A, ox.Literal("1", datatype=ox.NamedNode("http://www.w3.org/2001/XMLSchema#integer")), shacl_graph=shapes, data_graph=data) is not None
    assert sh.node_label(A, shacl_graph=shapes, data_graph=data) is not None
    assert A in sh.node_labels([A], shacl_graph=shapes, data_graph=data)
    assert isinstance(sh.path_values(A, ox.NamedNode("http://e/p"), data_graph=data), frozenset)
    assert sh.evaluate_expression(ox.Literal("1"), A, shacl_graph=shapes, data_graph=data) is not None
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


# ---------------------------------------------------------------------------------------------------------------------
# One name for the shapes graph argument: ``shacl_graph``. ``shapes_graph`` is not an alias of it, and the functions that took it
# by position take only the keyword.


def _calls_with(name):
    """Every module-level function that takes a shapes graph, as a call that passes it under ``name``."""
    shapes, ps = shapes_with_property()
    data = g(DATA)
    return {
        "validate": lambda: sh.validate(data_graph=data, **{name: shapes}),
        "validate_each": lambda: sh.validate_each(dataset=_dataset(), **{name: shapes}),
        "evaluate": lambda: sh.evaluate(data_graph=data, **{name: shapes}),
        "extract_subgraph": lambda: sh.extract_subgraph(data_graph=data, **{name: shapes}),
        "apply_shacl_rules": lambda: sh.apply_shacl_rules(data_graph=data, **{name: shapes}),
        "target_nodes": lambda: sh.target_nodes(data_graph=data, shape=ox.NamedNode("http://e/S"), **{name: shapes}),
        "target_shapes": lambda: sh.target_shapes(data_graph=data, node=A, **{name: shapes}),
        "candidate_values": lambda: sh.candidate_values(ps, data_graph=data, **{name: shapes}),
        "check_value": lambda: sh.check_value(ps, A, ox.Literal("1"), data_graph=data, **{name: shapes}),
        "build_form": lambda: sh.build_form(node_shape=ox.NamedNode("http://e/S"), **{name: shapes}),
        "evaluate_expression": lambda: sh.evaluate_expression(ox.Literal("1"), A, data_graph=data, **{name: shapes}),
        "node_label": lambda: sh.node_label(A, data_graph=data, **{name: shapes}),
        "node_labels": lambda: sh.node_labels([A], data_graph=data, **{name: shapes}),
        "path_values": lambda: sh.path_values(A, ox.NamedNode("http://e/p"), data_graph=data, **{name: shapes}),
        "select_widgets": lambda: sh.select_widgets(node_shape=ox.NamedNode("http://e/S"), role="editor", **{name: shapes}),
        "explain_widgets": lambda: sh.explain_widgets(property_shape=ps, role="editor", **{name: shapes}),
        "meta_validate": lambda: sh.meta_validate(**{name: shapes}),
        "meta_scope": lambda: sh.meta_scope(**{name: shapes}),
        "infer_shacl_types": lambda: sh.infer_shacl_types(**{name: shapes}),
        "explain_types": lambda: sh.explain_types(**{name: shapes}),
        "close_shape": lambda: sh.close_shape(ox.NamedNode("http://e/S"), **{name: shapes}),
        "extract_shapes_graph": lambda: sh.extract_shapes_graph(ox.NamedNode("http://e/M"), **{name: shapes}),
        "shapes_graph_members": lambda: sh.shapes_graph_members(ox.NamedNode("http://e/M"), **{name: shapes}),
        "referenced_shapes": lambda: sh.referenced_shapes([ox.NamedNode("http://e/S")], **{name: shapes}),
        "rule_dependencies": lambda: sh.rule_dependencies([ox.NamedNode("http://e/S")], **{name: shapes}),
        "value_form": lambda: sh.value_form(ps, **{name: shapes}),
    }


def test_every_function_takes_shacl_graph_and_refuses_the_old_shapes_graph_keyword():
    good, bad = _calls_with("shacl_graph"), _calls_with("shapes_graph")
    assert set(good) == set(bad)
    for fname in good:
        try:
            good[fname]()
        except TypeError as error:
            raise AssertionError(f"{fname}(shacl_graph=...) was refused: {error}") from error
        except Exception:  # noqa: BLE001 - another error (a module that is not there, a form with no such shape) is not the keyword being refused
            pass
        with pytest.raises(TypeError, match="shapes_graph|shacl_graph"):
            bad[fname]()


def test_the_functions_that_took_the_shapes_graph_by_position_refuse_it():
    shapes, ps = shapes_with_property()
    s = ox.NamedNode("http://e/S")
    for call, name in [
        (lambda: sh.close_shape(shapes, s), "close_shape"),
        (lambda: sh.extract_shapes_graph(shapes, ox.NamedNode("http://e/M")), "extract_shapes_graph"),
        (lambda: sh.shapes_graph_members(shapes, ox.NamedNode("http://e/M")), "shapes_graph_members"),
        (lambda: sh.referenced_shapes(shapes, [s]), "referenced_shapes"),
        (lambda: sh.rule_dependencies(shapes, [s]), "rule_dependencies"),
        (lambda: sh.meta_validate(shapes), "meta_validate"),
        (lambda: sh.meta_scope(shapes), "meta_scope"),
        (lambda: sh.infer_shacl_types(shapes), "infer_shacl_types"),
        (lambda: sh.explain_types(shapes), "explain_types"),
        (lambda: sh.value_form(shapes, ps), "value_form"),
    ]:
        with pytest.raises(TypeError, match=name):
            call()


def test_a_value_that_is_no_graph_gets_a_message_that_lists_the_accepted_types_once():
    message = "data_graph must be a StarGraph or a StarDataset (an rdflib graph is refused: convert it with StarGraph.from_rdflib). Got str."
    with pytest.raises(TypeError) as caught:
        sh.StarShacl(g(SHAPES)).validate("x")
    assert str(caught.value) == message
    assert str(caught.value).count("StarGraph") == 2 and "rdflib.Graph" not in str(caught.value)
    with pytest.raises(TypeError, match="Got None"):
        sh.validate(data_graph=None, shacl_graph=g(SHAPES))
