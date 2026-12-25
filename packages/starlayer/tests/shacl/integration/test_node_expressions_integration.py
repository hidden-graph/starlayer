import pyoxigraph as ox
from starlayer.graph import StarGraph
from starlayer.shacl import StarShaclProcessor
from tests.support.terms import Namespace

EX = Namespace("http://example.org/")

# SHACL 1.2 Node Expressions (shnex:pathValues, shnex:intersection, shnex:concat/distinct for a union, custom
# functions) evaluated through sh:TripleRule's sh:object. These tests confirm that RDF 1.2 triple-term values (and plain
# RDF 1.1 values) flow through the native engine's evaluators unchanged.

PATH_SHAPE = '''\
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> .
@prefix ex: <http://example.org/> .

ex:PathExprShape a sh:NodeShape ;
  sh:targetNode ex:alice ;
  sh:rule [
    a sh:TripleRule ;
    sh:subject [ shnex:var "focusNode" ] ;
    sh:predicate ex:derivedSays ;
    sh:object [ shnex:pathValues ex:says ] ;
  ] .
'''

UNION_SHAPE = '''\
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> .
@prefix ex: <http://example.org/> .

ex:UnionExprShape a sh:NodeShape ;
  sh:targetNode ex:alice ;
  sh:rule [
    a sh:TripleRule ;
    sh:subject [ shnex:var "focusNode" ] ;
    sh:predicate ex:derivedUnion ;
    sh:object [ shnex:distinct [ shnex:concat ( [ shnex:pathValues ex:says ] [ shnex:pathValues ex:notes ] ) ] ] ;
  ] .
'''

INTERSECTION_SHAPE = '''\
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> .
@prefix ex: <http://example.org/> .

ex:InterExprShape a sh:NodeShape ;
  sh:targetNode ex:alice ;
  sh:rule [
    a sh:TripleRule ;
    sh:subject [ shnex:var "focusNode" ] ;
    sh:predicate ex:derivedIntersection ;
    sh:object [ shnex:intersection ( [ shnex:pathValues ex:says ] [ shnex:pathValues ex:notes ] ) ] ;
  ] .
'''

FUNCTION_SHAPE = '''\
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> .
@prefix ex: <http://example.org/> .

ex:identity a sh:ListParameterExpressionFunction ;
  sh:parameter [ a sh:Parameter ; sh:path shnex:arg0 ] ;
  sh:bodyExpression [ shnex:arg 0 ] .

ex:FunctionExprShape a sh:NodeShape ;
  sh:targetNode ex:alice ;
  sh:rule [
    a sh:TripleRule ;
    sh:subject [ shnex:var "focusNode" ] ;
    sh:predicate ex:derivedFn ;
    sh:object [ ex:identity ( [ shnex:pathValues ex:says ] ) ] ;
  ] .
'''



def test_node_expression_path_carries_triple_term_value() -> None:
    data = StarGraph()
    data.add((EX.alice, EX.says, (EX.bob, EX.knows, EX.carol)))

    shapes = StarGraph()
    shapes.parse(data=PATH_SHAPE, format="turtle")

    validator = StarShaclProcessor(shacl_graph=shapes)
    validator.meta_shacl = False
    result = validator.apply_shacl_rules(data_graph=data)

    validator.rules = True
    assert validator.validate(data).conforms is True  # rules, then validation, over the same shapes
    derived = list(result.inferred_graph.triples((EX.alice, EX.derivedSays, None)))
    assert len(derived) == 1
    assert derived[0][2] == ox.Triple(EX.bob, EX.knows, EX.carol)


def test_node_expression_union_carries_mixed_values() -> None:
    data = StarGraph()
    data.add((EX.alice, EX.says, (EX.bob, EX.knows, EX.carol)))
    data.add((EX.alice, EX.notes, EX.plain_value))

    shapes = StarGraph()
    shapes.parse(data=UNION_SHAPE, format="turtle")

    validator = StarShaclProcessor(shacl_graph=shapes)
    validator.meta_shacl = False
    result = validator.apply_shacl_rules(data_graph=data)

    validator.rules = True
    assert validator.validate(data).conforms is True  # rules, then validation, over the same shapes
    derived = {o for _, _, o in result.inferred_graph.triples((EX.alice, EX.derivedUnion, None))}
    assert derived == {ox.Triple(EX.bob, EX.knows, EX.carol), EX.plain_value}


def test_node_expression_intersection_carries_triple_term_value() -> None:
    data = StarGraph()
    data.add((EX.alice, EX.says, (EX.bob, EX.knows, EX.carol)))
    data.add((EX.alice, EX.says, EX.plain_value))
    data.add((EX.alice, EX.notes, (EX.bob, EX.knows, EX.carol)))

    shapes = StarGraph()
    shapes.parse(data=INTERSECTION_SHAPE, format="turtle")

    validator = StarShaclProcessor(shacl_graph=shapes)
    validator.meta_shacl = False
    result = validator.apply_shacl_rules(data_graph=data)

    validator.rules = True
    assert validator.validate(data).conforms is True  # rules, then validation, over the same shapes
    derived = list(result.inferred_graph.triples((EX.alice, EX.derivedIntersection, None)))
    assert len(derived) == 1
    assert derived[0][2] == ox.Triple(EX.bob, EX.knows, EX.carol)

    # No list-scaffolding triples should leak into the returned data graph.
    from tests.support.terms import RDF

    assert not any(p in (RDF.first, RDF.rest) for _, p, _ in result.inferred_graph)


def test_node_expression_intersection_carries_plain_rdf11_value() -> None:
    data = StarGraph()
    data.add((EX.alice, EX.says, EX.commonval))
    data.add((EX.alice, EX.notes, EX.commonval))
    data.add((EX.alice, EX.notes, EX.otherval))

    shapes = StarGraph()
    shapes.parse(data=INTERSECTION_SHAPE, format="turtle")

    validator = StarShaclProcessor(shacl_graph=shapes)
    validator.meta_shacl = False
    result = validator.apply_shacl_rules(data_graph=data)

    validator.rules = True
    assert validator.validate(data).conforms is True  # rules, then validation, over the same shapes
    derived = {o for _, _, o in result.inferred_graph.triples((EX.alice, EX.derivedIntersection, None))}
    assert derived == {EX.commonval}


def test_node_expression_shacl_function_carries_triple_term_value() -> None:
    data = StarGraph()
    data.add((EX.alice, EX.says, (EX.bob, EX.knows, EX.carol)))

    shapes = StarGraph()
    shapes.parse(data=FUNCTION_SHAPE, format="turtle")

    validator = StarShaclProcessor(shacl_graph=shapes)
    validator.meta_shacl = False
    result = validator.apply_shacl_rules(data_graph=data)

    validator.rules = True
    assert validator.validate(data).conforms is True  # rules, then validation, over the same shapes
    derived = list(result.inferred_graph.triples((EX.alice, EX.derivedFn, None)))
    assert len(derived) == 1
    assert derived[0][2] == ox.Triple(EX.bob, EX.knows, EX.carol)
