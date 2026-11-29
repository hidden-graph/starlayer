"""A list expression as the value of ``sh:targetNode``: ``sh:targetNode ( ex:alice ex:bob )`` targets its members (Node Expressions 4.1.3).

It used to raise ``TypeError: expected an IRI, got BlankNode`` from ``target_nodes()``, because only a blank node with an operator was read as a node
expression."""

from starlayer.graph import Namespace, StarLayerGraph
from starlayer.shacl import StarShaclProcessor

EX = Namespace("http://example.org/")
DATA = "@prefix ex: <http://example.org/> . ex:alice a ex:Person . ex:bob a ex:Person . ex:acme a ex:Company ."
PREFIXES = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "


def _targets(target: str) -> list[str]:
    data = StarLayerGraph()
    data.parse(data=DATA, format="turtle")
    shapes = StarLayerGraph()
    shapes.parse(data=PREFIXES + f"ex:S a sh:NodeShape ; sh:targetNode {target} .", format="turtle")
    return sorted(data.qname(n) for n in StarShaclProcessor(shacl_graph=shapes).target_nodes(data_graph=data, shape_node=EX.S))


def test_a_list_expression_targets_its_members() -> None:
    assert _targets("( ex:alice ex:bob )") == ["ex:alice", "ex:bob"]


def test_a_one_member_list_targets_that_member() -> None:
    assert _targets("( ex:alice )") == ["ex:alice"]


def test_a_constant_still_targets_itself() -> None:
    assert _targets("ex:alice") == ["ex:alice"]


def test_validate_checks_the_members_of_a_list_expression() -> None:
    data = StarLayerGraph()
    data.parse(data=DATA, format="turtle")
    shapes = StarLayerGraph()
    shapes.parse(data=PREFIXES + "ex:S a sh:NodeShape ; sh:targetNode ( ex:alice ex:bob ) ; sh:class ex:Company .", format="turtle")
    report = StarShaclProcessor(shacl_graph=shapes).validate(data_graph=data)
    assert not report.conforms and sorted(data.qname(r.focus) for r in report.results) == ["ex:alice", "ex:bob"]
