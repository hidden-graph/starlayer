"""``rule_dependencies``: what a shape's rules need to run, beyond the shapes they refer to."""

import pyoxigraph as ox
import pytest
from starlayer.graph import StarGraph
from starlayer.shacl import referenced_shapes, rule_dependencies
from starlayer.shacl.engine.terms import NS

EX = NS("http://example.org/")
TTL = """
@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:Person a sh:NodeShape ; sh:property ex:NameShape ; sh:rule ex:Adult, ex:FromTemplate .
ex:NameShape sh:path ex:name ; sh:minCount 1 .

ex:Adult a sh:SPARQLRule ; sh:condition ( ex:OldEnough ex:Registered ) ; sh:prefixes ex:Prefixes ;
  sh:construct "CONSTRUCT { $this ex:adult true } WHERE { $this ex:age ?a }" .
ex:OldEnough a sh:NodeShape ; sh:property [ sh:path ex:age ; sh:minInclusive 18 ] .
ex:Registered a sh:NodeShape ; sh:property ex:RegShape .
ex:RegShape sh:path ex:registered ; sh:minCount 1 .
ex:Prefixes owl:imports ex:MorePrefixes ; sh:declare [ sh:prefix "ex" ; sh:namespace "http://example.org/" ] .
ex:MorePrefixes sh:declare [ sh:prefix "more" ; sh:namespace "http://more.example/" ] .

ex:FromTemplate a ex:AgeTemplate ; ex:years 18 .
ex:AgeTemplate a sh:SPARQLRuleTemplate ; rdfs:subClassOf ex:BaseTemplate .
ex:BaseTemplate rdfs:label "base" .
ex:Unrelated a sh:NodeShape .
"""


def _graph():
    g = StarGraph()
    g.parse(data=TTL, format="turtle")
    return g


def test_the_conditions_in_a_list_the_prefix_sets_and_the_template_are_found():
    found = rule_dependencies([EX.Person], shacl_graph=_graph())
    assert {EX.OldEnough, EX.Registered, EX.RegShape} <= found  # the condition list, and the shape it refers to
    assert {EX.Prefixes, EX.MorePrefixes} <= found  # prefixes, and what they import
    assert {EX.AgeTemplate, EX.BaseTemplate} <= found  # the template of a rule, and the class it specialises
    assert {EX.NameShape, EX.Adult, EX.FromTemplate} <= found  # what referenced_shapes already gives
    assert EX.Person not in found and EX.Unrelated not in found


def test_it_is_a_superset_of_referenced_shapes():
    g = _graph()
    assert referenced_shapes([EX.Person], shacl_graph=g) <= rule_dependencies([EX.Person], shacl_graph=g)


def test_a_shape_without_rules_has_the_shapes_it_refers_to_only():
    g = _graph()
    assert rule_dependencies([EX.Registered], shacl_graph=g) == {EX.RegShape}
    assert rule_dependencies([EX.Unrelated], shacl_graph=g) == set()


def test_starting_points_are_not_part_of_the_result_and_a_cycle_ends():
    g = _graph()
    g.add((EX.RegShape, EX.also, EX.Registered))
    g.parse(data="@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . ex:RegShape sh:node ex:Registered .", format="turtle")
    found = rule_dependencies([EX.Registered, EX.RegShape], shacl_graph=g)
    assert EX.Registered not in found and EX.RegShape not in found


INLINE = """
@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
ex:G a sh:ShapesGraph ; sh:declare ex:P .
ex:P a sh:PrefixDeclaration ; sh:prefix "ex" ; sh:namespace "http://example.org/"^^xsd:anyURI .
ex:S a sh:NodeShape ; sh:targetClass ex:C ;
  sh:rule [ a sh:SPARQLRule ; sh:prefixes ex:G ; sh:condition ( ex:Cond ) ; sh:construct "CONSTRUCT { $this ex:seen true } WHERE { $this a ex:C }" ] .
ex:Cond a sh:NodeShape ; sh:property ex:CondProp .
ex:CondProp sh:path ex:x ; sh:minCount 1 .
ex:S2 a sh:NodeShape ; sh:targetClass ex:C ; sh:rule ex:R .
ex:R a sh:SPARQLRule ; sh:prefixes ex:G ; sh:condition ( ex:Cond ) ; sh:construct "CONSTRUCT { $this ex:seen true } WHERE { $this a ex:C }" .
"""


def test_a_blank_node_rule_is_followed_like_a_named_one():
    g = StarGraph()
    g.parse(data=INLINE, format="turtle")
    wanted = {EX.G, EX.P, EX.Cond, EX.CondProp}
    assert wanted <= rule_dependencies([EX.S], shacl_graph=g)
    assert wanted | {EX.R} == rule_dependencies([EX.S2], shacl_graph=g)


# One shape or an iterable of shapes: a single term is a collection of one.
_BOTH = pytest.mark.parametrize("function", [referenced_shapes, rule_dependencies])


@_BOTH
def test_a_single_shape_means_a_collection_of_one(function):
    g = _graph()
    assert function(EX.Person, shacl_graph=g) == function([EX.Person], shacl_graph=g) != set()
    assert function(EX.Person, shacl_graph=g) == function({EX.Person}, shacl_graph=g)


@_BOTH
def test_a_blank_node_is_a_single_shape_too(function):
    g = StarGraph()
    g.parse(data=TTL + "ex:Holder sh:property [ sh:path ex:p ; sh:node ex:NameShape ] .", format="turtle")
    (blank,) = [o for o in g.objects(EX.Holder, NS("http://www.w3.org/ns/shacl#").property)]
    assert function(blank, shacl_graph=g) == function([blank], shacl_graph=g)
    assert EX.NameShape in function(blank, shacl_graph=g)


@_BOTH
def test_several_shapes_and_a_generator_give_what_is_reached_from_each_once(function):
    g = _graph()
    both = function([EX.Person, EX.Registered], shacl_graph=g)
    assert both == function(iter([EX.Person, EX.Registered]), shacl_graph=g)
    assert both == function((s for s in (EX.Person, EX.Registered)), shacl_graph=g)
    assert EX.RegShape in both and EX.Person not in both


@_BOTH
def test_a_string_or_other_non_shape_is_a_type_error_that_names_the_rule(function):
    g = _graph()
    for bad in ("http://example.org/Person", None, 3, EX.Person.value.encode(), ox.Literal("x")):
        with pytest.raises(TypeError, match="a shape or an iterable of shapes"):
            function(bad, shacl_graph=g)
    with pytest.raises(TypeError, match="pyoxigraph term"):
        function(["http://example.org/Person"], shacl_graph=g)  # inside an iterable, the library's usual refusal of a str


@_BOTH
def test_the_shapes_graph_is_still_required(function):
    with pytest.raises(TypeError, match="shacl_graph"):
        function(EX.Person)
