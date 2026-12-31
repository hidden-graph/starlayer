"""A literal sh:targetWhere is a ShapeError (GitHub issue #172); packaging graphs of any sh:Graph role (GitHub issue #169)."""

import pytest
from starlayer.graph import StarGraph
from starlayer.shacl import ShapeError, StarShacl, validate
from starlayer.shacl.engine.terms import NS
from starlayer.shacl.shapes_graphs import (
    graph_nodes,
    shapes_graph_members,
    shapes_graphs,
)
from tests.support.terms import Namespace

EX = Namespace("http://e/")
OX = NS("http://e/")  # engine terms: what the public API returns
PREFIXES = (
    "@prefix ex: <http://e/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix owl: <http://www.w3.org/2002/07/owl#> . "
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
)


def _graph(ttl: str) -> StarGraph:
    g = StarGraph()
    g.parse(data=PREFIXES + ttl, format="turtle")
    return g


LITERAL_WHERE = "ex:S a sh:NodeShape ; sh:targetWhere 'x' ."
DATA = "ex:r1 a ex:Record ."


def test_a_literal_target_where_raises_shape_error_with_the_function() -> None:
    with pytest.raises(ShapeError, match="targetWhere"):
        validate(data_graph=_graph(DATA), shacl_graph=_graph(LITERAL_WHERE), meta_shacl=False)


def test_a_literal_target_where_raises_shape_error_with_the_method() -> None:
    with pytest.raises(ShapeError, match="targetWhere"):
        StarShacl(source=_graph(LITERAL_WHERE), meta_shacl=False).validate(data_graph=_graph(DATA))


def test_a_shape_as_target_where_still_conforms() -> None:
    assert validate(data_graph=_graph(DATA), shacl_graph=_graph("ex:S a sh:NodeShape ; sh:targetWhere ex:T . ex:T a sh:NodeShape ."), meta_shacl=False).conforms


ROLES = """
ex:D a sh:DataGraph ; rdfs:member ex:ByMember .
ex:R a sh:RulesGraph ; owl:imports ex:D .
ex:G a sh:Graph ; rdfs:member ex:Plain .
ex:Mine rdfs:subClassOf sh:Graph .
ex:M a ex:Mine ; rdfs:member ex:ByMine .
ex:Deeper rdfs:subClassOf ex:Mine .
ex:N a ex:Deeper ; owl:imports ex:M .
ex:S a sh:ShapesGraph ; rdfs:member ex:ByShapes .
ex:Loose rdfs:isDefinedBy ex:Nowhere .
"""


@pytest.mark.parametrize(
    ("graph_node", "members"),
    [
        (EX.D, {EX.ByMember}),
        (EX.R, {EX.ByMember}),
        (EX.G, {EX.Plain}),
        (EX.M, {EX.ByMine}),
        (EX.N, {EX.ByMine}),
        (EX.S, {EX.ByShapes}),
    ],
)
def test_members_of_any_graph_role(graph_node, members) -> None:
    assert shapes_graph_members(graph_node, shacl_graph=_graph(ROLES)) == frozenset(OX[m.value.rsplit('/', 1)[-1]] for m in members)


def test_a_node_with_no_graph_type_still_has_no_members() -> None:
    assert shapes_graph_members(EX.Loose, shacl_graph=_graph(ROLES)) is None


def test_an_import_of_an_untyped_node_still_raises() -> None:
    with pytest.raises(ShapeError, match="not typed"):
        shapes_graph_members(EX.G, shacl_graph=_graph("ex:G a sh:DataGraph ; owl:imports ex:Untyped ."))


def test_graph_nodes_lists_every_role_and_shapes_graphs_stays_shapes_only() -> None:
    graph = _graph(ROLES)
    assert graph_nodes(graph) == [OX.D, OX.G, OX.M, OX.N, OX.R, OX.S]
    assert shapes_graphs(graph) == [OX.S]
