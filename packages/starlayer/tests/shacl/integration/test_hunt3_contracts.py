"""Hunt 3 (GitHub issues #138 and #139): a bad ``role`` or an unknown ``node_shape`` of ``select_widgets`` is an error, and
``extract_subgraph`` refuses a ``str`` where it needs a term (it was a bare KeyError, or a silently empty result)."""

import pytest
from starlayer.graph import StarGraph
from starlayer.shacl import StarShacl, extract_subgraph
from tests.support.terms import NamedNode, Namespace

from ._widgets import without_value

EX = Namespace("http://example.org/")

SHAPES = """@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property ex:P . ex:P sh:path ex:name .
ex:a a ex:T ; ex:name "n" ."""


def _schema():
    graph = StarGraph()
    graph.parse(data=SHAPES, format="turtle")
    return graph, StarShacl(source=graph)


def test_select_widgets_rejects_an_invalid_role():
    _, schema = _schema()
    with pytest.raises(ValueError, match="role"):
        without_value(schema.select_widgets(node_shape=EX.S, role="bogus"))
    assert set(without_value(schema.select_widgets(node_shape=EX.S, role="viewer"))) == {EX.P}


def test_select_widgets_rejects_an_unknown_shape():
    _, schema = _schema()
    with pytest.raises(ValueError, match="node_shape"):
        without_value(schema.select_widgets(node_shape=EX.Nope, role="editor"))


def test_extract_subgraph_rejects_str_shape_and_focus_node():
    graph, _ = _schema()
    with pytest.raises(TypeError, match="shape"):
        extract_subgraph(data_graph=graph, shacl_graph=graph, shape="http://example.org/S")
    with pytest.raises(TypeError, match="focus_node"):
        extract_subgraph(data_graph=graph, shacl_graph=graph, focus_node="http://example.org/a")
    assert len(extract_subgraph(data_graph=graph, shacl_graph=graph, shape=NamedNode("http://example.org/S"), focus_node=EX.a)) > 0
