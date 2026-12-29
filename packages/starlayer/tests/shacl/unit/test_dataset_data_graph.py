"""A StarDataset given to SHACL as the DATA graph is read as one graph the way the dataset says: by its own ``default_union`` (the union of all graphs when
true, the default graph only when false). The shapes and the ontology graph are unchanged; ``validate_each`` and ``d.graph()`` are explicit routes."""

from __future__ import annotations

import pyoxigraph as ox
import pytest

from starlayer.graph import StarDataset, StarEntailment, StarGraph
from starlayer.shacl import StarShacl, apply_shacl_rules, evaluate, validate

P = "@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> . "
SHAPES = P + "ex:S a sh:NodeShape ; sh:targetClass ex:C ; sh:property [ sh:path ex:p ; sh:minCount 1 ] ."
RULES = P + "ex:R a sh:NodeShape ; sh:targetClass ex:C ; sh:rule [ a sh:TripleRule ; sh:subject [ shnex:var 'focusNode' ] ; sh:predicate ex:made ; sh:object ex:yes ] ."
EVAL = P + "ex:E a sh:NodeShape ; sh:targetClass ex:C ; sh:property [ sh:path ex:v ; sh:values 7 ] ."
A, B = ox.NamedNode("http://e/a"), ox.NamedNode("http://e/b")
TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
C = ox.NamedNode("http://e/C")
NAMED = ox.NamedNode("http://e/g")


def shapes(text=SHAPES):
    return StarGraph().parse(data=text, format="turtle")


def dataset(union, where):
    d = StarDataset(default_union=union)
    target = d.graph(NAMED) if where == "named" else d
    target.add((A, TYPE, C))  # an instance of ex:C with no ex:p: the violation
    return d


# (default_union, where the instance is) -> whether the processor sees it
SEEN = [(True, "named", True), (True, "default", True), (False, "named", False), (False, "default", True)]


@pytest.mark.parametrize("union,where,seen", SEEN)
def test_validate_reads_the_dataset_as_it_says(union, where, seen):
    d = dataset(union, where)
    assert StarShacl(shapes()).validate(d).conforms is (not seen)
    assert validate(data_graph=d, shacl_graph=shapes()).conforms is (not seen)  # the module function


@pytest.mark.parametrize("union,where,seen", SEEN)
def test_apply_shacl_rules_reads_the_dataset_as_it_says(union, where, seen):
    d = dataset(union, where)
    inferred = StarShacl(shapes(RULES)).apply_shacl_rules(d).inferred_graph
    assert (len(list(inferred.triples((A, None, None)))) > 0) is seen
    assert (len(list(apply_shacl_rules(data_graph=d, shacl_graph=shapes(RULES)).inferred_graph.triples((A, None, None)))) > 0) is seen


@pytest.mark.parametrize("union,where,seen", SEEN)
def test_evaluate_reads_the_dataset_as_it_says(union, where, seen):
    d = dataset(union, where)
    found = StarShacl(shapes(EVAL)).evaluate(d)
    assert (len(list(found.triples((A, None, None)))) > 0) is seen
    assert (len(list(evaluate(data_graph=d, shacl_graph=shapes(EVAL)).triples((A, None, None)))) > 0) is seen


@pytest.mark.parametrize("union,where,seen", SEEN)
def test_the_graph_first_forms_follow_the_same_rule(union, where, seen):
    d = dataset(union, where)
    assert d.validate(StarShacl(shapes())).conforms is (not seen)
    assert (len(list(d.apply_shacl_rules(StarShacl(shapes(RULES))).inferred_graph.triples((A, None, None)))) > 0) is seen


def test_with_an_entailment_a_dataset_is_still_read_as_it_says():
    d = dataset(False, "named")
    assert StarShacl(shapes(), entailment="http://www.w3.org/ns/entailment/RDFS").validate(d).conforms is True
    d = dataset(True, "named")
    assert StarShacl(shapes(), entailment="http://www.w3.org/ns/entailment/RDFS").validate(d).conforms is False


@pytest.mark.parametrize("union", [True, False])
def test_validate_each_validates_every_graph_on_its_own_whatever_default_union_says(union):
    d = dataset(union, "named")
    d.add((B, TYPE, C))
    d.add((B, ox.NamedNode("http://e/p"), ox.Literal("x")))  # the default graph conforms
    reports = StarShacl(shapes()).validate_each(d)
    assert reports[NAMED].conforms is False and reports[None].conforms is True


@pytest.mark.parametrize("union", [True, False])
def test_the_explicit_routes_do_not_depend_on_default_union(union):
    d = dataset(union, "named")
    assert StarShacl(shapes()).validate(d.graph(NAMED)).conforms is False
    assert StarShacl(shapes()).validate(d.graph()).conforms is True


def test_a_dataset_given_as_the_shapes_graph_is_still_its_union():
    s = StarDataset(default_union=False)
    s.graph(NAMED).parse(data=SHAPES, format="turtle")
    data = StarGraph()
    data.add((A, TYPE, C))
    assert StarShacl(s).validate(data).conforms is False  # the shapes sit in a named graph and are read from the union


def test_a_dataset_given_as_the_ontology_graph_is_still_its_union():
    ont = StarDataset(default_union=False)
    ont.graph(NAMED).add((C, ox.NamedNode("http://www.w3.org/2000/01/rdf-schema#subClassOf"), ox.NamedNode("http://e/D")))
    data = StarGraph()
    data.add((A, TYPE, C))
    shape = shapes(P + "ex:S a sh:NodeShape ; sh:targetClass ex:D ; sh:property [ sh:path ex:p ; sh:minCount 1 ] .")
    report = StarShacl(shape, entailment=StarEntailment("http://www.w3.org/ns/entailment/RDFS", ont_graph=ont)).validate(data)
    assert report.conforms is False  # the subclass axiom in the named graph of the ontology counts
